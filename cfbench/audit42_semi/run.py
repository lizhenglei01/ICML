import sys, subprocess, secrets, json, tempfile, hashlib, os
from pathlib import Path

C = Path(__file__).resolve().parent
D = C.parents[1] / "artifacts_research_archive/phase3_mechanism_local"
A = D / "audit42_semi"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def put(p, data):
    with p.open("x") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def run():
    put(
        A / "freeze.json",
        {p.name: sha(p) for p in C.iterdir() if p.suffix in [".py", ".md"]},
    )
    pool = []
    for family in ["dbg02", "dbg11", "fm02", "fm12", "fm15", "diagnostic"]:
        folder = (
            D / "audit41_semi/private"
            if family == "diagnostic"
            else D / "audit40_semi/verified/private" / family
        )
        for kind in ["healthy", "error"]:
            p = folder / (kind + ".xlsx")
            pool.append((secrets.token_hex(12), family, kind, p))
    secrets.SystemRandom().shuffle(pool)
    (A / "private").mkdir()
    (A / "sealed").mkdir()
    put(
        A / "private/key.json",
        {i: [f, k, str(p.relative_to(D)), sha(p)] for i, f, k, p in pool},
    )
    for i, f, k, p in pool:
        with tempfile.TemporaryDirectory(prefix="blind42_") as t:
            result = subprocess.run(
                [sys.executable, "-I", str(C / "predict.py")],
                input=p.read_bytes(),
                cwd=t,
                env={"HOME": t, "LC_ALL": "C.UTF-8", "OPENBLAS_NUM_THREADS": "1"},
                capture_output=True,
                check=True,
            )
            dest = A / "sealed" / (i + ".json")
            with dest.open("xb") as out:
                out.write(result.stdout)
            dest.chmod(0o400)
    put(
        A / "seal.json",
        {
            str(p.relative_to(A)): sha(p)
            for p in [
                A / "freeze.json",
                A / "private/key.json",
                *sorted((A / "sealed").glob("*.json")),
            ]
        },
    )
    print("seal", sha(A / "seal.json"))


if __name__ == "__main__":
    run()
