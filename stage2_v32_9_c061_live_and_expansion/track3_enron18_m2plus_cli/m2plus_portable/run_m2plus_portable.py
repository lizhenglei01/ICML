"""Batch front end for the frozen v326 builder and optional v328 preprocessing."""

import argparse
import zipfile
import subprocess
import csv
import json
import re
import tempfile
import traceback
from pathlib import Path
from unittest.mock import patch
import locklo
import run_m2plus_v326 as frozen
import sanitizer_v328 as prep
from enron_slot_counter_v328 import count_slots

COUNTS = ("raw_inputs", "complete_sets", "valid_slots")
FIELDS = (
    "family_id",
    "status",
    "stage",
    "failure",
    "reason",
    "eligible",
    "attempts",
    "baseline_errors",
    "H_alarms",
    "U_hits",
    "scenarios",
    "max_error",
    "all_gates",
    *COUNTS,
)


def normalize(entry, root, mode, diag):
    mapping = entry.get("redactions", {})
    if not isinstance(mapping, dict) or not all(
        isinstance(k, str) and k and isinstance(v, str) for k, v in mapping.items()
    ):
        raise ValueError("invalid redactions")
    raw = (root / entry["path"]).read_bytes()
    if mode == "v328_prep":
        raw = prep.strip_links(raw, diag)
    with tempfile.TemporaryDirectory() as tmp, patch.object(
        frozen.san, "SRC", Path(tmp)
    ), patch.object(frozen.san, "clean", prep.cleaner(mapping)):
        (Path(tmp) / "source.xlsx").write_bytes(raw)
        if mode == "v328_prep":
            return prep.sanitize(frozen.san, diag)
        return frozen.san.sanitize("source")


def reason(exc):
    # Never serialize workbook content, filenames, LO arguments or raw traceback.
    if isinstance(exc, OSError):
        return f"OS errno {exc.errno}"
    if isinstance(exc, zipfile.BadZipFile):
        return "invalid OOXML ZIP package"
    if isinstance(exc, subprocess.TimeoutExpired):
        return f"LO timeout after {exc.timeout}s"
    if isinstance(exc, AssertionError) and not str(exc):
        frame = traceback.extract_tb(exc.__traceback__)[-1]
        return {
            "build": "unstable baseline recalculation",
            "sanitize": "normalization round-trip mismatch",
            "package": "slot target or fault mismatch",
        }.get(frame.name, f"{frame.name} line {frame.lineno}")
    message = str(exc)
    for prefix in (
        "external or active content",
        "unsafe/volatile",
        "unresolved downstream",
        "pair mismatch",
    ):
        if message.startswith(prefix):
            return prefix
    frame = traceback.extract_tb(exc.__traceback__)[-1]
    if Path(frame.filename).resolve().parent == Path(__file__).resolve().parent:
        if isinstance(exc, ValueError) and repr(message) in (frame.line or "").replace(
            '"', "'"
        ):
            return message
        if isinstance(exc, ValueError) and message in {
            "conversion",
            "error map mismatch or protected error",
            "package size/duplicate",
            "invalid redactions",
            "external target",
            "active part",
            "unsafe relationship",
        }:
            return message
    return f"{frame.name} line {frame.lineno}"


def run_one(entry, index, seen, args):
    diag = {}
    row = dict(
        family_id=f"_invalid_{index}",
        status="failed",
        stage="manifest",
        failure="",
        reason="",
        items=[],
        all_gates=False,
    )
    try:
        if (
            not isinstance(entry, dict)
            or not isinstance(entry.get("path"), str)
            or not entry["path"]
        ):
            raise ValueError("invalid manifest entry")
        fid = entry.get("family_id")
        if (
            not isinstance(fid, str)
            or not re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]{0,63}", fid)
            or fid in seen
        ):
            raise ValueError("invalid or duplicate family_id")
        seen.add(fid)
        row.update(family_id=fid, stage="normalize")
        blob = normalize(entry, args.manifest.parent, args.prep_mode, diag)
        row.update(stage="build", canonical_sha256=frozen.sc.digest(blob))
        items = frozen.build(args.out_dir, fid, blob, diag, 2)
        if items:
            score = diag["score"]
            errors = [x[2] for state in "HU" for x in score["checks"][state]]
            row.update(
                stage="verify",
                items=items,
                scenarios=len(errors),
                max_error=max(errors),
                U_hits=len(score["violations"]),
                astar_H_alarms=len(score["astar"]["preexisting"]),
                astar_U_hits=len(score["astar"]["violations"]),
            )
            row["all_gates"] = bool(
                score["joint"]
                and len(errors) == 10
                and max(errors) == 0
                and score["unique"]
                and score["astar"]["unique"]
                and not diag["H_alarms"]
            )
        else:
            attempts = diag.get("attempts", [])
            why = diag.get("unsupported")
            if attempts and attempts[-1].get("reject"):
                why += " / " + attempts[-1]["reject"].split("(")[0]
            if not diag.get("eligible"):
                why = "no eligible candidate"
            row.update(
                status="unsupported",
                failure="NoPassingCandidate",
                reason=why,
                failed_checks=[a.get("failed_checks", []) for a in attempts],
                rejections=[
                    a.get("reject", "unsupported dependency").split("(")[0]
                    for a in attempts
                ],
            )
    except Exception as exc:
        row.update(failure=type(exc).__name__, reason=reason(exc))
    for key in (
        "eligible",
        "strict_count",
        "terminal_fallback",
        "H_alarms",
        "stripped",
        "empty_strings",
    ):
        if key in diag:
            row[key] = diag[key]
    row.update(
        attempts=len(diag.get("attempts", [])),
        baseline_errors=(
            len(diag["baseline_error_cells"])
            if "baseline_error_cells" in diag
            else None
        ),
    )
    row.update(
        count_slots(
            row["items"],
            {row["family_id"]: row["all_gates"]},
            args.out_dir / "anonymous_inputs",
        )
    )
    if row["items"]:
        if row["complete_sets"] == 1:
            row.update(status="success", stage="complete")
        else:
            row.update(
                failure="SlotVerificationError",
                reason="incomplete or invalid slot evidence",
            )
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=731)
    parser.add_argument("--budget", type=int, default=8)
    parser.add_argument("--prep-mode", choices=["v326", "v328_prep"], default="v326")
    parser.add_argument("--soffice", default="soffice")
    parser.add_argument("--lo-lock", type=Path)
    args = parser.parse_args()
    entries = json.loads(args.manifest.read_text(encoding="utf-8"))
    if not isinstance(entries, list) or args.budget < 1:
        parser.error("expected a list and a positive budget")
    out = args.out_dir
    out.mkdir(parents=True, exist_ok=True)
    if any(
        (out / name).exists()
        for name in ("summary.json", "funnel.csv", "anonymous_inputs")
    ):
        parser.error("use a new output directory")
    locklo.path = args.lo_lock or out / ".lo.lock"
    locklo.path.parent.mkdir(parents=True, exist_ok=True)
    locklo.soffice = args.soffice
    frozen.PARAM.update(seed=args.seed, budget=args.budget)
    rows = []
    report = dict(
        prep_mode=args.prep_mode,
        seed=args.seed,
        budget=args.budget,
        step=2,
        versions=frozen.versions(),
        model_calls=0,
        families=rows,
    )
    seen = set()
    with (out / "funnel.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        for index, entry in enumerate(entries):
            try:
                row = run_one(entry, index, seen, args)
            except Exception as exc:
                row = dict(
                    family_id=f"_invalid_{index}",
                    status="failed",
                    failure=type(exc).__name__,
                    stage="verify",
                    reason=reason(exc),
                    items=[],
                    all_gates=False,
                    **dict.fromkeys(COUNTS, 0),
                )
            rows.append(row)
            writer.writerow(row)
            stream.flush()
            print(row["family_id"], row["status"], flush=True)
    report["totals"] = {key: sum(row[key] for row in rows) for key in COUNTS}
    frozen.dump(out / "summary.json", report)


if __name__ == "__main__":
    main()
