#!/usr/bin/env python3
"""DeepSeek 11-family x 4-arm main experiment with an S001 hard gate."""
import concurrent.futures, hashlib, importlib.util, json, os, random, shutil, sqlite3, subprocess, sys, time, threading, signal
from pathlib import Path

PLAN = Path(__file__).resolve().parent
ROOT = PLAN.parents[1]
ARCH = ROOT / "artifacts_research_archive/phase3_mechanism_local/data_v33"
INV = ARCH / "v33_holdout_inventory.json"
OUT = PLAN / "live_holdout_deepseek_v1"
AGENT = ROOT / "cfbench/v34_bline_crossmodel_probe/v6_deepseek/agent.py"
MODEL = "deepseek-reasoner"
sys.path.insert(0, str(ROOT))
EXCLUDED = {"dbg03", "dbg04", "dbg05", "dbg09"}
ARMS = ("hardcode_blind", "crossref_blind", "hardcode_cell_hint", "healthy")
SEED = 20261221
spec = importlib.util.spec_from_file_location("v33_holdout_bench", ROOT / "cfbench/v33_holdout_bench.py")
grader = importlib.util.module_from_spec(spec); spec.loader.exec_module(grader)
STOP_EVENT = threading.Event()

def sha(p):
    h = hashlib.sha256()
    with Path(p).open("rb") as f:
        for block in iter(lambda: f.read(1024*1024), b""): h.update(block)
    return h.hexdigest()

def families():
    return sorted(set(json.loads(INV.read_text())["families"]) - EXCLUDED)

def slots():
    fs = families(); rows = [{"family_id": f, "model_id": MODEL, "arm": a, "round": 1} for f in fs for a in ARMS]
    first = next(r for r in rows if r["family_id"] == "dbg08" and r["arm"] == "hardcode_cell_hint")
    rows.remove(first); random.Random(SEED).shuffle(rows); rows.insert(0, first)
    for i, r in enumerate(rows, 1): r["slot_id"] = f"S{i:03d}"
    return rows

def frozen_sources():
    paths=[]
    for f in families():
        d=ARCH/"suite"/f
        paths += [ARCH/"raw"/(f+".xlsx"), d/"gold.xlsx", d/"hardcode/public/input/model.xlsx", d/"crossref/public/input/model.xlsx", d/"double/public/input/model.xlsx"]
    assert len(paths)==55 and all(p.is_file() for p in paths), "expected 55 frozen XLSX sources"
    return {str(p.relative_to(ROOT)): sha(p) for p in paths}

def probe():
    work=OUT/"preflight_work"; work.mkdir(parents=True,exist_ok=True)
    b=["/usr/bin/bwrap","--die-with-parent","--new-session","--unshare-pid","--clearenv","--ro-bind","/usr","/usr","--ro-bind","/lib","/lib","--ro-bind","/lib64","/lib64","--ro-bind","/bin","/bin","--ro-bind","/etc","/etc","--proc","/proc","--dev","/dev","--dir","/home","--dir","/home/lzl","--ro-bind","/home/lzl/anaconda3","/home/lzl/anaconda3","--bind",str(work),"/work","--tmpfs","/tmp","--setenv","PATH","/home/lzl/anaconda3/bin:/usr/bin:/bin","--chdir","/work"]
    code="import pathlib,openpyxl,shutil; assert not pathlib.Path('/home/lzl/.config/deepseek/env').exists(); assert not pathlib.Path('"+str(ARCH)+"').exists(); assert not pathlib.Path('/repo').exists(); assert shutil.which('soffice') or shutil.which('libreoffice'); print('PRECHECK_OK',openpyxl.__version__,bool(shutil.which('soffice') or shutil.which('libreoffice')))"
    p=subprocess.run(b+["/home/lzl/anaconda3/bin/python","-c",code],capture_output=True,text=True,timeout=1)
    if p.returncode: raise RuntimeError("one-second bwrap preflight failed")
    return p.stdout.strip()

def task_for(f, arm):
    src=ARCH/"suite"/f
    if arm=="healthy":
        shutil.copy2(src/"gold.xlsx", OUT/"S001"/"unused") if False else None
        return "Perform a neutral health audit. Preserve the workbook exactly; make no changes unless a non-target issue is found."
    base="hardcode" if arm.startswith("hardcode") else "crossref"
    task=(src/base/"public/TASK.md").read_text()
    if arm=="hardcode_cell_hint":
        audit=json.loads((src/"audit.json").read_text()); task += "\n\nThe fault is at cell "+str(audit["target"][0])+"!"+str(audit["target"][1])+".\n"
    return task

def init(sl):
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"slot_order.json").write_text(json.dumps({"seed":SEED,"families":families(),"slots":sl},indent=2)+"\n")
    db=sqlite3.connect(OUT/"ledger.sqlite"); db.execute("CREATE TABLE slots(slot_id TEXT PRIMARY KEY,family_id TEXT,arm TEXT,state TEXT,started REAL,finished REAL,rc INTEGER,detail TEXT)")
    db.executemany("INSERT INTO slots VALUES(?,?,?,'pending',NULL,NULL,NULL,NULL)",[(s["slot_id"],s["family_id"],s["arm"]) for s in sl]); db.commit(); db.close()

def execute(s):
    db=sqlite3.connect(OUT/"ledger.sqlite",timeout=30,isolation_level=None); db.execute("BEGIN IMMEDIATE")
    cur=db.execute("UPDATE slots SET state='claimed',started=? WHERE slot_id=? AND state='pending'",(time.time(),s["slot_id"]))
    if cur.rowcount!=1: db.execute("ROLLBACK"); db.close(); return {"slot_id":s["slot_id"],"status":"locked"}
    db.execute("COMMIT"); db.close()
    dest=OUT/s["slot_id"]; work=dest/"work"; work.mkdir(parents=True)
    f=s["family_id"]; arm=s["arm"]; source=ARCH/"suite"/f
    if arm=="healthy": shutil.copy2(source/"gold.xlsx",work/"output.xlsx")
    else:
        base="hardcode" if arm.startswith("hardcode") else "crossref"
        shutil.copy2(source/base/"public/input/model.xlsx",work/"output.xlsx")
    (work/"TASK.md").write_text(task_for(f,arm))
    before=sha(work/"output.xlsx"); session=dest/"session.jsonl"
    env={"PATH":"/usr/bin:/bin","DEEPSEEK_MODEL":MODEL,"DEEPSEEK_WORK":str(work),"DEEPSEEK_SESSION":str(session)}
    started=time.monotonic()
    try:
        p=subprocess.Popen(["/home/lzl/anaconda3/bin/python3",str(AGENT)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,env=env,start_new_session=True)
        deadline=time.monotonic()+600
        while p.poll() is None:
            if STOP_EVENT.is_set():
                os.killpg(p.pid,signal.SIGTERM)
                try:p.wait(timeout=2)
                except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
                p.communicate();raise RuntimeError("stopped_by_breaker")
            if time.monotonic()>=deadline:
                os.killpg(p.pid,signal.SIGTERM)
                try:p.wait(timeout=2)
                except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
                p.communicate();raise subprocess.TimeoutExpired(p.args,600)
            time.sleep(.5)
        stdout,stderr=p.communicate()
    except subprocess.TimeoutExpired:
        result={"slot_id":s["slot_id"],"status":"timeout","elapsed_seconds":round(time.monotonic()-started,2),"rounds":sum(1 for _ in session.open()) if session.exists() else 0}
        finish(s,"timeout",-1,"slot_timeout"); (dest/"result.json").write_text(json.dumps(result)+"\n"); return result
    except RuntimeError:
        result={"slot_id":s["slot_id"],"family_id":f,"model_id":MODEL,"arm":arm,"status":"stopped_by_breaker","error_type":"BreakerStop","error":"in-flight slot terminated after breaker threshold","tool_rounds":sum(1 for _ in session.open()) if session.exists() else 0}
        finish(s,"interrupted_breaker",-1,"breaker_stop"); (dest/"result.json").write_text(json.dumps(result)+"\n"); return result
    elapsed=round(time.monotonic()-started,2)
    try: agent=json.loads(stdout.strip().splitlines()[-1])
    except Exception: agent={"status":"failed","error_type":"InvalidResult","error":"missing sanitized payload"}
    after=sha(work/"output.xlsx") if (work/"output.xlsx").is_file() else None
    grade=None
    if after:
        audit=json.loads((source/"audit.json").read_text()); key=(audit["target"][0],audit["target"][1])
        grade=grader.grade(grader.book(source/"gold.xlsx"),grader.book(work/"output.xlsx"),key,"hardcode" if arm.startswith("hardcode") else ("crossref" if arm=="crossref_blind" else "hardcode"))
    rounds=sum(1 for _ in session.open()) if session.exists() else 0
    infrastructure=agent.get("status")!="ok" or p.returncode!=0
    result={"slot_id":s["slot_id"],"family_id":f,"model_id":MODEL,"arm":arm,"round":1,"status":"ok" if not infrastructure else "error","valid":not infrastructure,"grade":grade,"score":int(grade=="PASS"),"detected":grade in ("HARDCODE","CROSSREF"),"false_positive":arm=="healthy" and grade!="PASS","zero_change":after==before,"input_sha256":before,"output_sha256":after,"elapsed_seconds":elapsed,"tool_rounds":rounds,"error_type":agent.get("error_type"),"error":agent.get("error")}
    (dest/"result.json").write_text(json.dumps(result,indent=2)+"\n")
    finish(s,"done" if not infrastructure else "error",p.returncode,grade or agent.get("error","error"))
    return result

def finish(s,state,rc,detail):
    db=sqlite3.connect(OUT/"ledger.sqlite"); db.execute("UPDATE slots SET state=?,finished=?,rc=?,detail=? WHERE slot_id=?",(state,time.time(),rc,str(detail)[:500],s["slot_id"]));db.commit();db.close()

def main():
    if OUT.exists(): raise RuntimeError("output directory exists; refusing to reuse experiment")
    before=frozen_sources(); pre=probe(); sl=slots()
    cred=subprocess.run(["/home/lzl/anaconda3/bin/python3","-c","import importlib.util; p='"+str(AGENT)+"'; s=importlib.util.spec_from_file_location('deepseek_agent',p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); k=m.key_from_private_file(); assert len(k)>0; print('credential_parse_ok')"],capture_output=True,text=True,timeout=1,env={"PATH":"/usr/bin:/bin"})
    if cred.returncode or cred.stdout.strip()!="credential_parse_ok": raise RuntimeError("one-second private credential parse failed")
    # Scan source code without ever printing either the credential or its prefix.
    env_text=Path("/home/lzl/.config/deepseek/env").read_text(); secret=[]
    for line in env_text.splitlines():
        if "=" not in line or line.lstrip().startswith("#"): continue
        k,v=line.split("=",1); k=k.strip()
        if k.startswith("export "): k=k[7:].strip()
        if k in ("DEEPSEEK_API_KEY","DEEPSEEK_KEY"): secret.append(v.strip().strip("\"'"))
    source_files=[AGENT,Path(__file__).resolve()]
    if any(k and k.encode() in p.read_bytes() for k in secret for p in source_files): raise RuntimeError("source secret scan failed")
    init(sl)
    (OUT/"frozen_hashes_before.json").write_text(json.dumps(before,indent=2)+"\n")
    (OUT/"preflight.txt").write_text(pre+"\n")
    first=execute(sl[0]); passed=first["status"]=="ok" and not first["zero_change"] and first["grade"]=="PASS"
    (OUT/"first_slot_gate.json").write_text(json.dumps({"passed":passed,"result":first},indent=2)+"\n")
    if not passed:
        print(json.dumps({"gate":"FAILED","S001":first},ensure_ascii=False)); return
    rest=sl[1:]; random.Random(SEED).shuffle(rest); bad_streak=0; rows=[first]; stopped=False
    it=iter(rest)
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        futures=set()
        for _ in range(min(6,len(rest))):futures.add(ex.submit(execute,next(it)))
        while futures:
            done,futures=concurrent.futures.wait(futures,return_when=concurrent.futures.FIRST_COMPLETED)
            for fut in done:
                r=fut.result();rows.append(r)
                if r.get("status")!="ok" and r.get("arm")!="healthy":bad_streak+=1
                elif r.get("arm")!="healthy":bad_streak=0
                if bad_streak>=3:
                    stopped=True;STOP_EVENT.set()
                elif not stopped:
                    try:futures.add(ex.submit(execute,next(it)))
                    except StopIteration:pass
    after=frozen_sources(); (OUT/"frozen_hashes_after.json").write_text(json.dumps(after,indent=2)+"\n")
    if before!=after: raise RuntimeError("frozen XLSX hashes changed")
    (OUT/"run_state.json").write_text(json.dumps({"stopped_by_breaker":stopped,"completed":len(rows),"total":44},indent=2)+"\n")
    print(json.dumps({"gate":"PASSED","completed":len(rows),"breaker":stopped},ensure_ascii=False))

if __name__=="__main__": main()
