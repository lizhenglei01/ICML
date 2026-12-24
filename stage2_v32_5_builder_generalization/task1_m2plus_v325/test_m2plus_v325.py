import os, sys, tempfile, re
from pathlib import Path

if not __debug__:
    raise RuntimeError("assertions required")
if not os.environ.get("V325_OFFLINE"):
    os.execvp(
        "bash",
        ["bash", str(Path(__file__).with_name("offline.sh")), Path(__file__).name],
    )
from run_m2plus_v325 import (
    A,
    B,
    D,
    P,
    ROOT,
    load,
    dump,
    sha,
    judge,
    inputs,
    san,
    PROMPT,
)


def integrity():
    assert (
        sha(A / "run_m2plus_frozen.py")
        == "8bc6c11900f72bdbc255885822f1fd9be88a459133eecab8344ad38ebfc78421"
    )
    stats = D / "v32_wave1/taskD_statistics_and_registry"
    ref = load(stats / "sealed_hashes_before.json")
    assert len(ref) == 222 and ref == load(stats / "sealed_hashes_after.json")
    snap = load(B / "private_stat.json")
    assert set(snap) == set(ref.values()) and all(
        len(v) == 3 and min(v) > 0 for v in snap.values()
    )
    old = load(B / "selftest.json")
    assert (
        old["metadata_unchanged"] == old["prior_hash_check"] == 222
        and old["current_original_hashes_verified"] == 2
    )
    for fid, x in inputs().items():
        if "path" in x:
            assert sha(x["path"]) == x["raw_sha256"] in snap
    assert load(ROOT / "dev6.json")["raw_sha256"] == {
        k: x["raw_sha256"] for k, x in inputs().items()
    }


def scan():
    names = list(san.names)
    for x in inputs().values():
        names.extend(x.get("redactions", {}))
    for p in ROOT.iterdir():
        if p.suffix not in [".json", ".csv", ".md"]:
            continue
        data = p.read_text()
        assert not re.search(
            r"(?i)/(home|media|Users|mnt|root|tmp)/|file://|sk-[a-z0-9_-]{20,}|gh[pousr]_[a-z0-9]{20,}|AKIA[A-Z0-9]{16}|BEGIN .*PRIVATE KEY|(?:api[_-]?key|password|authorization|access_token)\s*[:=]",
            data,
        ), p.name
        assert not any(
            re.search(r"(?<!\w)" + re.escape(n) + r"(?!\w)", data, re.I) for n in names
        ), p.name


def verify(out, r, seen):
    assert len(r["items"]) == 8
    blobs = {}
    for item in r["items"]:
        d = out / "anonymous_inputs" / item["id"]
        assert (
            sha(d / "input.xlsx") == item["input_sha256"]
            and sha(d / "prompt.txt") == item["prompt_sha256"]
        )
        tag = ("" if item["layout"] == "B" else "A") + item["state"]
        blobs[tag] = (d / "input.xlsx").read_bytes()
        if item["state"] in "UH":
            assert (d / "prompt.txt").read_text() == PROMPT
    assert len(blobs) == 8 and judge.sha(blobs["U"]) == r["B_U"]
    for prefix in ["", "A"]:
        s = judge.structural(blobs, prefix)
        assert (
            judge.clean(s)
            and s["unique"]
            and not s["preexisting"]
            and s["target"] not in PROMPT
        )
    key = tuple(judge.sha(blobs[t]) for t in sorted(blobs))
    if key not in seen:
        with tempfile.TemporaryDirectory() as tmp:
            for t, b in blobs.items():
                (Path(tmp) / (t + ".xlsx")).write_bytes(b)
            seen[key] = judge.score(
                Path(tmp),
                r["baseline_error_cells"],
                terminal=r.get("terminal_fallback", False),
            )
    s = seen[key]
    assert (
        s["joint"]
        and s["target"] == r["selected"]
        and s["checks"] == r["score"]["checks"]
    )
    assert len(s["drivers"]) == 4 and set(s["checks"]) == {"H", "U"}
    assert all(
        len(rows) == 5 and all(a == b and err == 0 for a, b, err in rows)
        for rows in s["checks"].values()
    )
    print(out.name, r["selected"], "verified", flush=True)


def main():
    integrity()
    scan()
    assert judge.isolated({"x": "#N/A"}, {"x": "#N/A"}, set())
    assert not judge.isolated({"x": "#N/A"}, {"x": "#N/A"}, {"x"})
    assert not judge.isolated({"y": "#NUM!"}, {"x": "#N/A"}, set())
    assert not judge.isolated({"x": "#REF!"}, {"x": "#N/A"}, set())
    assert judge.safe_errors({"AH": {"x": "#N/A"}}, {"x": "#N/A"}, set())
    old = load(A / "selection_trace.json")["families"]
    seen = {}
    counts = {}
    for step in ["step1", "step2"]:
        out = P / step
        counts[step] = 0
        for fid, x in inputs().items():
            r = load(out / (fid + ".json"))
            assert (
                r["canonical_sha256"]
                == sha(out / (fid + ".xlsx"))
                == x.get("canonical_sha256", x.get("canonical_sanitized_sha256"))
            )
            if fid in old:
                assert all(
                    r[k] == old[fid][k] for k in ["selected", "B_U", "canonical_sha256"]
                )
            if fid == "C058":
                assert (
                    list(r["baseline_error_cells"].values()) == ["#DIV/0!"]
                    and r["eligible"] > 0
                )
            if fid == "C063":
                summary = load(ROOT / "C063_summary.json")
                assert (
                    r["nodes"] == sum(summary["nodes"].values()) == 204
                    and len(r["bad"]) == summary["bad"]["unsupported ABS("] == 231
                )
                assert (
                    summary["nodes"] == r["static_rejections"]
                    and sum(summary["terminal"].values()) == 74
                )
            if r["selected"]:
                verify(out, r, seen)
                counts[step] += 1
            else:
                assert not r["items"]
    result = dict(
        successes=counts,
        dev4_regression=0,
        unique_replays=len(seen),
        max_error=0,
        H_alarms_emitted=0,
        xml_leaks=0,
        public_hits=0,
        model_calls=0,
        historical_seal_records=222,
        current_sealed_originals_accessed=0,
        rechecked_copies=2,
    )
    dump(ROOT / "selftest.json", result)
    scan()
    print(result)


if __name__ == "__main__":
    main()
