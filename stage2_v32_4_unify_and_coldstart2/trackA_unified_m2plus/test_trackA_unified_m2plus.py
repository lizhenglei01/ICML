"""Verify the frozen dev regression offline. Only hash sealed bytes."""

import tempfile, os, hashlib, json, re, subprocess, sys, zipfile
from pathlib import Path
import run_m2plus_frozen as f
from run_m2plus_frozen import ROOT, D, TRACK, judge, sha

if not __debug__:
    raise RuntimeError("enable assertions")


def load(path):
    return json.loads(path.read_bytes())


def verify_seal():
    ref = load(D / "v32_wave1/taskD_statistics_and_registry/sealed_hashes_before.json")
    assert len(ref) == 222
    changed = 0
    for name, digest in ref.items():
        with open(name, "rb") as stream:
            changed += hashlib.file_digest(stream, "sha256").hexdigest() != digest
    assert changed == 0
    return len(ref)


def scan(data):
    bad = rb'(?i)(?:/(?:home|media|mnt|Users|root|Volumes)/|[A-Z]:[\\/](?:Users|Documents and Settings)[\\/]|file://[A-Za-z/]|sk-[a-z0-9_-]{20,}|gh[pousr]_[a-z0-9]{20,}|AKIA[A-Z0-9]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|(?:api[_-]?key|password|authorization|access_token)\s*[:=]\s*["\x27]?[a-z0-9_-]{8,})'
    assert not re.search(bad, data)


def main():
    tempfile.tempdir = str(ROOT)
    os.environ["TMPDIR"] = str(ROOT)
    release = load(ROOT / "frozen_m2plus_release.json")
    assert (
        release["dependencies"] == f.dependencies()
        and release["parameters"] == f.PARAM
        and release["versions"] == f.versions()
    )
    for name, h in release["regression"].items():
        assert sha(ROOT / name) == h
    checker = Path("/tmp/gpt_v323_review/check_route.py")
    assert sha(checker) == release["checker_sha256"]
    path = ROOT / "frozen_manifest.json"
    proc = subprocess.run(
        [
            sys.executable,
            "-B",
            str(checker),
            str(ROOT / "review"),
            "--manifest",
            str(path),
        ],
        check=True,
        capture_output=True,
    )
    route = json.loads(proc.stdout)
    assert (
        route == load(ROOT / "route.json")
        and route["output_parity"]
        and len(route["families"]) == 4
    )
    manifest = load(path)
    trace = load(ROOT / "selection_trace.json")
    assert trace["parameters"] == f.PARAM and trace["versions"] == release["versions"]
    ref = {
        x["book"]: x
        for x in load(TRACK / "private/ablation.json")
        if x["seed"] == 731 and x["method"] == "M2+"
    }
    assert set(trace["families"]) == set(ref) == set(manifest["inputs"])
    rows = manifest["items"]
    assert (
        len(rows)
        == len(set(z["id"] for z in rows))
        == len(list((ROOT / "anonymous_inputs").iterdir()))
        == 32
    )
    for fid, r in trace["families"].items():
        files = {}
        old = ref[fid]
        assert all(
            r[k] == old[k]
            for k in (
                "sequence",
                "canonical_sha256",
                "static_rejections",
                "unsupported",
            )
        )
        assert [
            {k: v for k, v in a.items() if k != "domains"} for a in r["attempts"]
        ] == old["attempts"]
        s = r["score"]
        assert s["joint"] and r["selected"] == s["target"] == old["score"]["target"]
        assert r["B_U"] == old["files"]["U"] == s["U"]
        assert set(s["checks"]) == {"H", "U"} and s["checks"] == old["score"]["checks"]
        assert all(
            len(v) == 5 and all(a == b and err == 0 for a, b, err in v)
            for v in s["checks"].values()
        )
        assert len(set(x for x, _ in s["drivers"])) == 2
        assert s["drivers"] == old["score"]["drivers"]
        for layout, prefix, info in [("B", "", s), ("Astar", "A", s["astar"])]:
            blobs, msg = {}, {}
            for z in rows:
                if (z["family"], z["layout"]) != (fid, layout):
                    continue
                folder = ROOT / "anonymous_inputs" / z["id"]
                p = folder / "input.xlsx"
                t = z["state"]
                expected = old["shared"]["files"] if prefix else old["files"]
                assert sha(p) == z["input_sha256"] == expected[prefix + t]
                assert sha(folder / "prompt.txt") == z["prompt_sha256"]
                blobs[t] = files[prefix + t] = p.read_bytes()
                msg[t] = (folder / "prompt.txt").read_text()
                scan(msg[t].encode())
                with zipfile.ZipFile(p) as book:
                    for n in book.namelist():
                        scan(book.read(n))
            assert set(blobs) == set("CKUH") and blobs["K"] == blobs["U"]
            audit = judge.structural(blobs, "")
            assert (
                audit["xml"]
                and audit["unique"]
                and not audit["preexisting"]
                and judge.clean(audit)
            )
            k = audit["target"]
            assert (
                k == info["target"]
                and msg["H"] == msg["U"] == f.PROMPT
                and k not in msg["U"]
            )
            assert msg["K"] == msg["U"] + " Inspect this location: " + k + "."
            assert msg["C"] == msg["U"] + " Fill the missing formula at " + k + "."
            if not prefix:
                vs = judge.vals(judge.load(blobs["H"]))
                for (x, a), (y, b) in zip(s["drivers"][::2], s["drivers"][1::2]):
                    assert x == y and a == vs[x].value - 1 and b == vs[x].value + 1
        with tempfile.TemporaryDirectory() as tmp:
            for tag, b in files.items():
                (Path(tmp) / (tag + ".xlsx")).write_bytes(b)
            replay = judge.score(Path(tmp))
            assert replay["joint"] and replay["checks"] == s["checks"]
            print(fid, "replay OK", flush=True)
    for path in (
        list(ROOT.glob("*.json"))
        + list(ROOT.glob("*.md"))
        + list((ROOT / "review").rglob("*.csv"))
    ):
        scan(path.read_bytes())
    result = dict(
        output_parity=True,
        checker_exit=proc.returncode,
        families=4,
        items=32,
        paired_scenarios=40,
        max_abs_error=0,
        xml_leaks=0,
        H_alarms=0,
        sealed_hash_only=verify_seal(),
        sealed_changed=0,
        credential_or_host_path_hits=0,
        model_calls=0,
    )
    f.dump(ROOT / "selftest.json", result)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
