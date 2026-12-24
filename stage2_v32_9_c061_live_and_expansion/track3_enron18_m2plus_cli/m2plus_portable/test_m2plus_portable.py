"""Real LO integration test. Run with python3 -B test_m2plus_portable.py."""

import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent


def scan(root):
    for p in root.rglob("*"):
        assert not p.is_symlink()
        if p.is_dir():
            continue
        assert p.suffix in {".py", ".md", ".txt", ".json"}, p.name
        assert not re.search(
            rb"/(?:media|home)/lzl|icml_v32_lo\.lock|sk-[\w-]{20,}|gh[pousr]_[\w]{25,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|AKIA[A-Z0-9]{16}",
            p.read_bytes(),
        ), p.name


def test_prep():
    from io import BytesIO
    from openpyxl import Workbook
    from sanitizer_v328 import strip_links
    from engine import read

    w = Workbook()
    w.active["A1"] = "example"
    w.active["A1"].hyperlink = "https://example.invalid/"
    buf = BytesIO()
    w.save(buf)
    try:
        read(buf.getvalue())
    except ValueError as exc:
        assert str(exc).startswith("external or active content")
    else:
        raise AssertionError("strict mode accepted web link")
    diag = {}
    out = read(strip_links(buf.getvalue(), diag))
    assert diag["stripped"] == 1 and out.active["A1"].hyperlink is None


def test_isolated():
    scan(ROOT)
    with tempfile.TemporaryDirectory(
        prefix="isolated_m2plus_smoke_", dir="/tmp"
    ) as tmp:
        base = Path(tmp)
        pkg = shutil.copytree(ROOT, base / "m2plus_portable")
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        env["HOME"] = tmp

        def run(script, *args):
            result = subprocess.run(
                [sys.executable, "-B", pkg / script, *args],
                cwd=base,
                env=env,
                timeout=600,
            )
            assert result.returncode == 0

        run("make_synthetic_workbook.py", "data")
        ids = None
        for mode in ("v326", "v328_prep"):
            out = base / mode
            flags = (
                []
                if mode == "v326"
                else [
                    "--prep-mode",
                    mode,
                    "--lo-lock",
                    base / "shared.lock",
                    "--soffice",
                    shutil.which("soffice"),
                ]
            )
            run(
                "run_m2plus_portable.py",
                "--manifest",
                "data/manifest.json",
                "--out-dir",
                out,
                "--seed",
                "731",
                "--budget",
                "8",
                *flags
            )
            assert (out / ".lo.lock" if not flags else base / "shared.lock").exists()
            report = json.loads((out / "summary.json").read_text())
            assert report["prep_mode"] == mode and report["model_calls"] == 0
            bad, good = report["families"]
            assert (
                bad["status"] == "failed"
                and bad["failure"] == "ValueError"
                and bad["reason"]
                == ("external or active content" if not flags else "external target")
            ), bad
            assert good["status"] == "success" and good["all_gates"], good
            assert good["scenarios"] == 10 and good["max_error"] == 0
            assert good["H_alarms"] == good["astar_H_alarms"] == 0
            assert good["U_hits"] == good["astar_U_hits"] == 1
            assert report["totals"] == dict(
                raw_inputs=8, complete_sets=1, valid_slots=8
            )
            rows = list(csv.DictReader((out / "funnel.csv").read_text().splitlines()))
            assert [r["family_id"] for r in rows] == ["EN01", "EN02"]
            for key, value in report["totals"].items():
                assert (
                    bad[key] == 0 and good[key] == value and int(rows[1][key]) == value
                )
            current = [item["id"] for item in good["items"]]
            assert len(set(current)) == 8 and (ids is None or ids == current)
            ids = current
            for item in good["items"]:
                for name, key in [
                    ("input.xlsx", "input_sha256"),
                    ("prompt.txt", "prompt_sha256"),
                ]:
                    data = (out / "anonymous_inputs" / item["id"] / name).read_bytes()
                    assert hashlib.sha256(data).hexdigest() == item[key]
            for name in ("summary.json", "funnel.csv"):
                text = (out / name).read_text()
                assert all(
                    s not in text
                    for s in [tmp, "good.xlsx", "bad.xlsx", "Fin!", "example.invalid"]
                )
            print(
                json.dumps(
                    dict(
                        mode=mode,
                        versions=report["versions"],
                        totals=report["totals"],
                        ids=ids,
                    )
                ),
                flush=True,
            )
        scan(pkg)


if __name__ == "__main__":
    test_prep()
    test_isolated()
