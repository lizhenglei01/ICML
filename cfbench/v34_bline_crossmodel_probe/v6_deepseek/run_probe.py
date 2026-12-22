#!/usr/bin/env python3
"""One at-most-once DeepSeek probe on public B-M2-A only."""
import json, shutil, sqlite3, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SOURCE = REPO / "cfbench/v34_bline_dev/unified_b_pilot/public/m2"
LIVE = HERE / "live/deepseek"
LEDGER = HERE / "slots.sqlite"
PYTHON = Path("/home/lzl/anaconda3/bin/python3")

def main():
    if LEDGER.exists():
        raise RuntimeError("single-slot ledger exists; refusing to resend")
    work = LIVE / "work"
    work.mkdir(parents=True)
    shutil.copy2(SOURCE / "fm02_m2_a_TASK.md", work / "TASK.md")
    shutil.copy2(SOURCE / "fm02_m2_a.xlsx", work / "output.xlsx")
    db = sqlite3.connect(LEDGER)
    db.execute("CREATE TABLE slot (model TEXT PRIMARY KEY, state TEXT, started REAL, finished REAL, rc INTEGER)")
    db.execute("INSERT INTO slot VALUES ('deepseek-reasoner','claimed',?,NULL,NULL)", (time.time(),))
    db.commit(); db.close()
    # 1-second offline bwrap preflight: python/openpyxl available; host secret, repo,
    # and mounted project/holdout paths absent. Container gets only the public task copy.
    probe = ["bwrap", "--die-with-parent", "--new-session", "--unshare-pid", "--clearenv",
             "--ro-bind", "/usr", "/usr", "--ro-bind", "/lib", "/lib", "--ro-bind", "/lib64", "/lib64", "--ro-bind", "/bin", "/bin", "--ro-bind", "/etc", "/etc",
             "--proc", "/proc", "--dev", "/dev", "--dir", "/home", "--dir", "/home/lzl", "--ro-bind", "/home/lzl/anaconda3", "/home/lzl/anaconda3",
             "--bind", str(work), "/work", "--tmpfs", "/tmp", "--setenv", "PATH", "/home/lzl/anaconda3/bin:/usr/bin:/bin", "--chdir", "/work",
             "/home/lzl/anaconda3/bin/python", "-c", "import openpyxl, pathlib; assert pathlib.Path('/work/output.xlsx').is_file(); assert not pathlib.Path('/home/lzl/.config/deepseek/env').exists(); assert not pathlib.Path('/mnt/docker_disk/tmp/data/ICM2027').exists(); assert not pathlib.Path('/repo').exists(); print('offline_preflight_ok',openpyxl.__version__)"]
    pre = subprocess.run(probe, capture_output=True, text=True, timeout=1)
    if pre.returncode != 0:
        (LIVE / "preflight.txt").write_text("offline bwrap preflight failed; output redacted\n")
        raise RuntimeError("offline bwrap preflight failed")
    (LIVE / "preflight.txt").write_text(pre.stdout.strip() + "\n")
    started = time.monotonic()
    proc = subprocess.run([str(PYTHON), str(HERE / "agent.py")], capture_output=True, text=True, timeout=900)
    elapsed = round(time.monotonic() - started, 2)
    # Persist only sanitized result; never persist stderr or API response bodies.
    result = {"model": "deepseek-reasoner", "elapsed_seconds": elapsed, "status": "ok" if proc.returncode == 0 else "failed", "exit_code": proc.returncode}
    if proc.returncode == 0:
        try:
            result["agent"] = json.loads(proc.stdout.strip().splitlines()[-1])
        except Exception:
            result["agent"] = {"status": "ok", "note": "agent finished; completion payload omitted"}
    db = sqlite3.connect(LEDGER)
    db.execute("UPDATE slot SET state=?,finished=?,rc=? WHERE model='deepseek-reasoner'", ("finished", time.time(), proc.returncode))
    db.commit(); db.close()
    (LIVE / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    if proc.returncode == 0 and (work / "output.xlsx").is_file():
        candidate = HERE / "live/deepseek/candidate.json"
        candidate.write_text(json.dumps({"B-M2-A": str(work / "output.xlsx")}) + "\n")
        grade = subprocess.run([str(PYTHON), str(REPO / "cfbench/v34_bline_dev/unified_b_pilot/grade_b_unified.py"), "--candidates", str(candidate), "--out", str(LIVE / "grade.json")], capture_output=True, text=True, timeout=600)
        result["grade_exit_code"] = grade.returncode
        if grade.returncode == 0:
            result["grade"] = json.loads((LIVE / "grade.json").read_text())["rows"][0]
        else:
            result["grade"] = {"status": "grader_failed", "detail": "grader stderr omitted"}
        (LIVE / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False))

if __name__ == "__main__":
    main()
