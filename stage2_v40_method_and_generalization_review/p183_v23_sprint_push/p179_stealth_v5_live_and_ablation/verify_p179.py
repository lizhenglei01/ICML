"""Read-only replay, without model subprocesses."""

import sys, json, re, zipfile, os
from pathlib import Path

sys.dont_write_bytecode = True
if not __debug__:
    raise RuntimeError("Assertions required")
import run_p179_live as r
import score_p179 as s

D = r.D


def privacy(data):
    assert not re.search(
        rb"(?i)(?:/h[o]me/[^/\s]+/|/m[e]dia/[^/\s]+/|[\w.+-]+@[\w.-]+\.[a-z]+|sk-[A-Za-z0-9_-]{20,}|Bear[e]r [A-Za-z0-9._-]{16,}|orc[a]_session_id:|ctx[_][a-f0-9]{10,})",
        data,
    )


def verify():
    s.frozen()
    assert (
        r.sha((r.P / "manifest.json").read_bytes())
        == "a80acd7e572a3393429d2e8715c7202838be74462c1281ecb42c9cb7fb964e0a"
    )
    assert (
        r.sha(r.PROMPT.encode())
        == "c9f510f8d52b2ae6c7c2f287d1fe7c2b3d3da2eaf871406c68f9d46993adf8ad"
    )
    for rel, digest in s.read(r.P / "manifest.json")["files"].items():
        assert r.sha((r.P / rel).read_bytes()) == digest
    rows = []
    previous = 0

    def check(m, ts, vs):
        nonlocal previous
        records = []
        batch = []
        for name in sorted("_".join((m, t, v)) for t in ts for v in vs):
            p = D / "records" / name
            x = s.read(p / "record.json")
            assert (
                name == "_".join((m, x["task"], x["version"]))
                and x["model"] == r.models[m]
            )
            assert (
                x["attempts"] == 1
                and 0 < x["elapsed_s"] < 610
                and x["source_unchanged"]
            )
            assert x["start"] > previous and not Path("<PROC>", str(x["pid"])).exists()
            assert x["status"] in [
                "submitted",
                "no_output",
                "timeout",
                "retry_blocked",
                "rate_limited",
            ]
            assert x["status"] != "submitted" or "output_sha" in x
            assert {f.name for f in p.iterdir()} == (
                {"record.json", "output.xlsx"} if "output_sha" in x else {"record.json"}
            )
            if m == "Gemini":
                # The second preflight rewrote the same version file before E17.
                f = D / "agy_version.txt"
                birth = int(s.subprocess.check_output(["stat", "-c", "%W", str(f)]))
                assert 0 < birth <= x["start"]
                if x.get("previously_queued_without_launch"):
                    assert f.stat().st_mtime <= x["start"] + 1
            records.append(x)
            batch.append(p)
        if records:
            previous = max(x["start"] + x["elapsed_s"] for x in records)
            peak = max(
                sum(
                    y["start"] <= x["start"] < y["start"] + y["elapsed_s"] - 0.002
                    for y in records
                )
                for x in records
            )
            assert peak <= (6 if m == "Astra" else 3)
            if m == "Astra" and len(ts) in (3, 6):
                assert peak == len(ts)
        with s.ThreadPoolExecutor(3) as pool:
            batch = list(pool.map(s.score, batch))
        rows.extend(batch)
        return batch

    v0, v1, v2 = r.versions
    check("Astra", r.beacons, ["V0_Beacon"])
    miss = [
        x["task"] for x in check("Astra", r.tasks, [v0]) if not x["target_4env_pass"]
    ]
    flip = [x["task"] for x in check("Astra", miss, [v2]) if x["target_4env_pass"]]
    check("Astra", flip, [v1])
    check("Gemini", [t for t in r.tasks if t in flip][:4], r.versions)
    assert {p.name for p in (D / "records").iterdir()} == {x["slot"] for x in rows}
    assert bool(flip) == (D / "agy_version.txt").exists()
    if flip:
        assert (D / "agy_version.txt").read_text().strip()
    for name, v in s.dump(rows).items():
        assert (D / name).read_bytes() == v.encode(), name
    report = (D / "p179_report.md").read_text()
    assert all(t in report for t in r.tasks)
    from report import render

    assert report == render(rows)
    for f in D.rglob("*"):
        if not f.is_file():
            continue
        if f.suffix == ".xlsx":
            with zipfile.ZipFile(f) as z:
                for k in z.namelist():
                    privacy(z.read(k))
        else:
            privacy(f.read_bytes())
    for cmd in Path("<PROC>").glob("[0-9]*/cmdline"):
        try:
            args = cmd.read_bytes().split(b"\0")
        except OSError:
            continue
        assert (
            r.PROMPT.encode() not in args
            and str(D / "lo_grid179.py").encode() not in args
        )
        assert not any(
            x.endswith(b"run_p179_live.py")
            or b"p179-lo-" in x
            and b"UserInstallation" in x
            for x in args
        )
    print("ALL PASS | privacy_hits=0 | residual_processes=0 | new_calls=0")


if __name__ == "__main__":
    verify()
