import subprocess, fcntl, json, sys
from pathlib import Path

H = Path.cwd().parents[1] / "v31_3_taskH_builder_ablation"
R = Path("./review_inputs")


def run(args):
    with open("/tmp/icml_v32_lo.lock", "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        p = subprocess.run([sys.executable, *args], capture_output=True, text=True)
    return dict(
        args=list(map(str, args)), exit=p.returncode, stdout=p.stdout, stderr=p.stderr
    )


if __name__ == "__main__":
    a = []
    for flags in [
        "--second-driver --toy-arithmetic",
        "--second-driver",
        "--second-driver --packed-lo",
        "",
    ]:
        a.append(run([R / "repro_H.py", H, *flags.split()]))
        Path("pre_fix_repro_H.json").write_text(json.dumps(a, indent=2))


def review():
    import urllib.request, hashlib, concurrent.futures, time

    dirs = []
    for commit, name in [
        ("247d554ca85ee047e5e045b25d3eab4c22f6eae1", "stage2_v31_4_review"),
        (
            "ac42b1905a069145038e8ce6138db247aef106cb",
            "stage2_v31_3_luna_diagnostic_pilot",
        ),
    ]:
        d = Path("review_inputs") / name
        dirs.append(d)
        d.mkdir(parents=True, exist_ok=True)

        def fetch(line):
            digest, path = line.split("  ", 1)
            p = d / path
            assert p.resolve().is_relative_to(d.resolve())
            p.parent.mkdir(exist_ok=True, parents=True)
            for _ in range(5):
                try:
                    data = (
                        p.read_bytes()
                        if p.exists()
                        else urllib.request.urlopen(
                            f"https://raw.githubusercontent.com/lizhenglei01/ICML/{commit}/{name}/{p.relative_to(d)}",
                            timeout=30,
                        ).read()
                    )
                    assert not digest or hashlib.sha256(data).hexdigest() == digest
                    p.write_bytes(data)
                    return
                except Exception as ex:
                    print(ex, path, flush=True)
                    time.sleep(1)
            raise ValueError(path)

        fetch("  SHA256SUMS.txt")
        with concurrent.futures.ThreadPoolExecutor(8) as e:
            list(e.map(fetch, (d / "SHA256SUMS.txt").read_text().splitlines()))
    p = Path("pre_fix_repro_H.json")
    a = json.loads(p.read_text())[:4]
    a.append(run([R / "review.py", *dirs]))
    p.write_text(json.dumps(a, indent=2))
    print(a[-1]["exit"])


if __name__ == "__main__":
    review()
