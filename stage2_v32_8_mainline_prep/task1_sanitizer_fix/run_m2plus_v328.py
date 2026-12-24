"""v328_prep, offline replay of authorized inputs only."""

from pathlib import Path
import sys, os, time, argparse, tempfile

ROOT = Path(__file__).resolve().parent
D = ROOT.parents[1]
F = D / "v32_6_remediation/trackA_error_contract_and_cli"
G = D / "v32_7_dual_source_blind/taskA_github6_v326_blind"
sys.path.insert(0, str(F))
import run_m2plus_v326 as f
from unittest.mock import patch

M = G / "private_isolated_inputs/manifest.json"
DEV = f.load(f.DEV)
GH = f.load(M)
assert f.sha(M) == "394d2be2d085f22c0adb84f68dddd794676f8a08cd430ad1aba8f15a68b90bb9"
assert list(GH) == ["C059", "C033", "C018", "C061", "C030", "C040"]
assert list(DEV) == [f"dev_0{i}" for i in range(1, 5)]


def normalize(i, r):
    import sanitizer_v328 as prep

    dev = i in DEV
    x = (DEV if dev else GH)[i]
    src = (f.san.SRC if dev else M.parent) / (i + ".xlsx")
    raw = src.read_bytes()
    assert f.sc.digest(raw) == x["raw_sha256"]
    b = prep.strip_links(raw, r)
    if dev:
        assert b == raw
        return f.normalize(i, x, True)
    assert x["approved"] is True
    assert isinstance(x["redactions"], dict)
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / "source.xlsx"
        p.write_bytes(b)
        with patch.object(f.san, "SRC", p.parent), patch.object(
            f.san, "clean", prep.cleaner(x["redactions"])
        ):
            out = prep.sanitize(f.san, r)
    if x["canonical_sha256"]:
        assert f.sc.digest(out) == x["canonical_sha256"]
    return out


def run(i, step):
    out = ROOT / "private_diag" / f"step{step}"
    out.mkdir(exist_ok=True, parents=True)
    start = time.monotonic()
    r = dict(
        version="v328_prep",
        mode="preprocessing_fix_dev_replay",
        family=i,
        step=step,
        seed=731,
        budget=8,
        items=[],
        status="failed",
        model_calls=0,
        new_openings=0,
    )
    try:
        b = normalize(i, r)
        r.update(
            canonical_sha256=f.sc.digest(b), raw_sha256=(DEV | GH)[i]["raw_sha256"]
        )
        r["items"] = f.build(out, i, b, r, step)
        r["status"] = "success" if r["items"] else "unsupported"
    except Exception as e:
        import traceback

        r["failure"] = type(e).__name__
        r["trace"] = [
            (Path(t.filename).name, t.lineno)
            for t in traceback.extract_tb(e.__traceback__)
        ]
    r["elapsed_s"] = round(time.monotonic() - start, 3)
    f.dump(out / (i + ".json"), r)
    print(i, step, r["status"], r.get("trace"), flush=True)


if __name__ == "__main__":
    if not os.getenv("V326_OFFLINE"):
        os.execvp(
            "bash",
            ["bash", str(ROOT / "offline.sh"), Path(__file__).name, *sys.argv[1:]],
        )
    cli = argparse.ArgumentParser()
    cli.add_argument("--family", choices=[*DEV, *GH, "dev", "github"], default="github")
    cli.add_argument("--step", choices=[1, 2], type=int)
    args = cli.parse_args()
    assert "7.3.7.2" in f.judge.version() and (f.PARAM["seed"], f.PARAM["budget"]) == (
        731,
        8,
    )
    for step in [args.step] if args.step else [1, 2]:
        for i in {"dev": DEV, "github": GH}.get(args.family, [args.family]):
            run(i, step)
