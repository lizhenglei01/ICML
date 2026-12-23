from build_taskF import R, G, M, save, sha
import sys, os, json, fcntl, subprocess, tempfile, time

sys.path.insert(0, str(G))
os.environ["MAX_CONCURRENCY"] = "1"
import v31_grade_and_stats as vg
from engine import digest, patch, cells, key, read

clock = time.perf_counter


class Cached:
    def __init__(self):
        self.cache = {}
        self.batches = []

    def warm(self, jobs):
        jobs = list({digest(b): b for b in jobs}.values())
        for i in range(0, len(jobs), 32):
            start = clock()
            with tempfile.TemporaryDirectory(dir=R) as td:
                d = R / td
                out = d / "out"
                out.mkdir()
                batch = jobs[i : i + 32]
                files = []
                for j, b in enumerate(batch):
                    f = d / f"{j}.xlsx"
                    f.write_bytes(b)
                    files.append(f)
                with open("/tmp/icml_v32_lo.lock", "a") as lock:
                    fcntl.flock(lock, fcntl.LOCK_EX)
                    t = clock()
                    subprocess.run(
                        [
                            "libreoffice",
                            "-env:UserInstallation=" + (d / "profile").as_uri(),
                            "--headless",
                            "--convert-to",
                            "xlsx",
                            "--outdir",
                            out,
                            *files,
                        ],
                        check=True,
                        capture_output=True,
                        timeout=120,
                        env=dict(os.environ, TMPDIR=td, HOME=td),
                    )
                    end = clock()
                for b, f in zip(batch, files):
                    w = read((out / f.name).read_bytes(), True)
                    assert all(c.data_type != "e" for c in cells(w))
                    self.cache[digest(b)] = {key(c): c.value for c in cells(w)}
            self.batches.append(
                dict(
                    hashes=list(map(digest, batch)), elapsed=clock() - start, lo=end - t
                )
            )
            print(len(self.cache), flush=True)

    def run(self, bs):
        self.calls.append(list(map(digest, bs)))
        return [self.cache[digest(b)] for b in bs]


def main():
    dest = R / "first_run_results.json"
    assert (
        not dest.exists() and sha(M) == (R / "freeze_sha256.txt").read_text().split()[0]
    )
    m = vg.load(M)
    e = Cached()
    jobs = []
    cases = []
    for item in m["items"]:
        sid = item["id"]
        sd = R / "slots" / sid
        h = item["hashes"]
        assert all(sha(sd / p) == v for p, v in h.items())
        kp = sd / "key.json"
        k = vg.load(kp)
        data = (sd / "first_submission/output.xlsx").read_bytes()
        record = dict(
            slot_id=sid,
            arm="C",
            provider="mock",
            status="completed",
            input_hash=h["workdir/workbook.xlsx"],
            prompt_hash=h["workdir/prompt.txt"],
            key_path=str(kp),
            key_hash=h["key.json"],
            first_submission={
                p.split("/")[1]: v
                for p, v in h.items()
                if p.startswith("first_submission/")
            },
        )
        bs = [data] + [patch(data, q) for q in k["probes"] + [item["witness"]]]
        jobs.extend(bs)
        cases.append((item, record, list(map(digest, bs))))
    e.warm(jobs)
    save(R / "recalculations.json", dict(batches=e.batches, values=e.cache))
    rows = []
    for item, r, ids in cases:
        e.calls = []
        t = clock()
        g = vg.grade(R, r, e)
        elapsed = clock() - t
        rows.append(
            dict(
                id=item["id"],
                grade=g,
                seconds=elapsed,
                calls=e.calls,
                states=ids,
                witness=e.cache[ids[-1]],
            )
        )
        if g.get("primary_error") or g.get("dual_error"):
            print(g.get("primary_error"), g.get("dual_error"))
    save(
        dest,
        dict(
            manifest=sha(M),
            model_calls=0,
            records=rows,
            recalc_sha=sha(R / "recalculations.json"),
        ),
    )
    (R / "first_run_sha256.txt").write_text(sha(dest) + "  " + dest.name + "\n")


if __name__ == "__main__":
    main()
