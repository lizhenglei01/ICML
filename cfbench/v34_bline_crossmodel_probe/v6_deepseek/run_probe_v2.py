#!/usr/bin/env python3
"""Fresh independent at-most-once slots for DeepSeek B-M2-A v2 probe."""
import json, re, shutil, sqlite3, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SOURCE = REPO / "cfbench/v34_bline_dev/unified_b_pilot/public/m2"
LIVE = HERE / "live/deepseek_v2"
LEDGER = HERE / "slots_v2.sqlite"
PYTHON = "/home/lzl/anaconda3/bin/python3"

def redact(s):
    s = re.sub(r"sk-[A-Za-z0-9_-]+", "[REDACTED]", str(s))
    return re.sub(r"Bearer\s+\S+", "Bearer [REDACTED]", s, flags=re.I)

def run_slot(model, db):
    work = LIVE / "work"
    work.mkdir(parents=True, exist_ok=True)
    # Each slot gets a pristine public input, including chat fallback.
    shutil.copy2(SOURCE / "fm02_m2_a_TASK.md", work / "TASK.md")
    shutil.copy2(SOURCE / "fm02_m2_a.xlsx", work / "output.xlsx")
    db.execute("INSERT INTO slot VALUES (?,?,?,NULL,NULL)", (model, "claimed", time.time()))
    db.commit()
    session = LIVE / "session.jsonl"
    if session.exists(): session.unlink()
    env = {"PATH": "/usr/bin:/bin", "DEEPSEEK_MODEL": model, "DEEPSEEK_WORK": str(work), "DEEPSEEK_SESSION": str(session)}
    started = time.monotonic()
    cp = subprocess.run([PYTHON, str(HERE / "agent.py")], capture_output=True, text=True, timeout=900, env=env)
    elapsed = round(time.monotonic()-started, 2)
    try: agent = json.loads(redact(cp.stdout.strip().splitlines()[-1]))
    except Exception: agent = {"model": model, "status": "failed", "error_type": "InvalidResult", "error": "no sanitized result payload"}
    result = {"model": model, "elapsed_seconds": elapsed, **agent}
    result["status"] = "ok" if cp.returncode == 0 and agent.get("status") == "ok" else "failed"
    db.execute("UPDATE slot SET state='finished',finished=?,rc=? WHERE model=?", (time.time(), cp.returncode, model)); db.commit()
    return result, work

def main():
    if LEDGER.exists(): raise RuntimeError("v2 ledger exists; refusing to reuse slots")
    LIVE.mkdir(parents=True)
    # One-second pure-offline credential parse self-check: expose only a boolean.
    check = subprocess.run([PYTHON, "-c", "import importlib.util; p='"+str(HERE / "agent.py")+"'; s=importlib.util.spec_from_file_location('deepseek_agent',p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); k=m.key_from_private_file(); assert len(k)>0; print('credential_parse_ok')"], capture_output=True, text=True, timeout=1, env={"PATH":"/usr/bin:/bin"})
    if check.returncode or check.stdout.strip() != "credential_parse_ok": raise RuntimeError("offline credential parser self-check failed")
    db = sqlite3.connect(LEDGER)
    db.execute("CREATE TABLE slot (model TEXT PRIMARY KEY,state TEXT,started REAL,finished REAL,rc INTEGER)")
    results=[]
    result, work = run_slot("deepseek-reasoner", db); results.append(result)
    err = result.get("error", "").lower()
    unsupported = result.get("status") == "failed" and "http_status=400" in err and any(x in err for x in ("tool", "function")) and any(x in err for x in ("not support", "unsupported", "does not support", "not allowed"))
    if unsupported:
        result, work = run_slot("deepseek-chat", db); results.append(result)
    final = results[-1]
    if final.get("status") == "ok" and (work / "output.xlsx").is_file():
        candidate = LIVE / "candidate.json"
        candidate.write_text(json.dumps({"B-M2-A": str(work / "output.xlsx")}) + "\n")
        grade = subprocess.run([PYTHON, str(REPO / "cfbench/v34_bline_dev/unified_b_pilot/grade_b_unified.py"), "--candidates", str(candidate), "--out", str(LIVE / "grade.json")], capture_output=True, text=True, timeout=600)
        final["grade_exit_code"] = grade.returncode
        if grade.returncode == 0: final["grade"] = json.loads((LIVE/"grade.json").read_text())["rows"][0]
        else: final["grade"] = {"status":"grader_failed","detail":redact(grade.stderr)[:500]}
    (LIVE / "result.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n")
    db.close()
    print(json.dumps(results, ensure_ascii=False))

if __name__ == "__main__": main()
