"""One isolated adjudication trial and a strictly sequential chain of three first deliveries."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
import json
import os
from pathlib import Path
from random import Random
import select
import shutil
import struct
import subprocess
from tempfile import TemporaryDirectory
from threading import Barrier, Event, Thread
import time
import traceback

from chart_scope_factorial_run import MODEL, EFFORT, TIMEOUT, prepare, launch, backend, peak
from office_selective_build import FREEZE_FILES
from office_selective_logic import ORDER, BUILD, BLIND, SEED, ensure, sha
from office_selective_review import evaluate, state_snapshot, file_hashes, NATIVE_FILES, LOG
from research_archive import read, write, digest, Archive, verify_inventory


def seal_inputs(source, archive_root):
    acceptance=read(source/"acceptance.json")
    protocol=read(source/"protocol.json")
    ensure(protocol["run_id"]==BUILD and acceptance["passed"] and len(acceptance["cases"])==4,"unaccepted input")
    ensure(acceptance["code_sha256"]=={n:digest(Path(n)) for n in FREEZE_FILES},"code drift")
    ensure(not (archive_root/BUILD/"inventory.json").exists(),"build already frozen")
    a=Archive("office_selective_build",BUILD,private_root=archive_root)
    a.tree(source,"bundle","preflight_bundle")
    for n in FREEZE_FILES:
        a.add(Path(n),Path("frozen_code")/n,"frozen_code")
    for n in ("tie_tests.txt","tie_audit.json","checks.txt","visual_review.json","build.out","preflight_attempts.json"):
        a.add(source.parent/n,"verification/"+n,"verification")
    a.seal("单图冲突与跨轮撤回构建验收","office_selective",{
        "commit":acceptance["tested_commit"],"model_calls":0,"graph_count":1,"reference_deliveries":4,
        "faults_caught":acceptance["faults_caught"],"protocol_sha256":digest(source/"protocol.json"),
        "acceptance_sha256":digest(source/"acceptance.json")})
    anchor=read(a.public/"manifest.json")["private_archive"]["inventory_sha256"]
    verify_inventory(a.private,anchor)
    print("SEALED",anchor,len(a.files),flush=True)


class WriteMonitor:
    """Only observe names and write order in the workspace. No timing claim at cell granularity."""
    def __init__(self,path):
        self.path=path
        self.rows=[]
        self.finished=Event()
        self.lib=ctypes.CDLL(None,use_errno=True)
        self.fd=self.lib.inotify_init1(os.O_NONBLOCK|os.O_CLOEXEC)
        ensure(self.fd>=0,"file event monitoring unavailable")
        self.mask=2|8|128
        ensure(self.lib.inotify_add_watch(self.fd,os.fsencode(path),self.mask)>=0,"cannot watch public folder")
        self.worker=Thread(target=self.collect,daemon=True)

    def collect(self):
        while True:
            if not select.select([self.fd],[],[],.05)[0]:
                if self.finished.is_set():
                    break
                continue
            data=os.read(self.fd,65536)
            off=0
            while off<len(data):
                wd,mask,cookie,n=struct.unpack_from("iIII",data,off)
                name=os.fsdecode(data[off+16:off+16+n].split(b"\0")[0])
                off+=16+n
                if name in (*NATIVE_FILES,LOG) or mask & 0x4000:
                    self.rows.append(dict(order=len(self.rows),file=name,mask=mask,observed_ns=time.monotonic_ns()))

    def __enter__(self):
        self.worker.start()
        return self

    def __exit__(self,*exc):
        self.finished.set()
        self.worker.join()
        os.close(self.fd)
        write(self.path.parent/"public_write_order.json",self.rows)

    def summary(self):
        first={}
        for r in self.rows:
            if r["mask"] & (2|128):
                first.setdefault(r["file"],r["order"])
        return {"first_write_index":first,"log_before_first_write":{k:LOG in first and first[LOG]<v
                for k,v in first.items() if k in NATIVE_FILES},
                "queue_overflow":any(r["mask"] & 0x4000 for r in self.rows),
                "per_edit_status":"unverified_without_operation_trace"}


def freeze_run(archive_root,out):
    anchor=read(Path("experiments/office_selective_build/manifest.json"))["private_archive"]["inventory_sha256"]
    verify_inventory(archive_root/BUILD,anchor)
    bundle=archive_root/BUILD/"bundle"
    a=read(bundle/"acceptance.json")
    p=read(bundle/"protocol.json")
    ensure(__debug__ and a["passed"] and a["model_calls_before_freeze"]==0 and p["tie_audit"]["identifier_invariant"],"build gate")
    ensure(a["code_sha256"]=={f:digest(Path(f)) for f in FREEZE_FILES},"runner or grader changed")
    ensure((p["model"],p["effort"])==(MODEL,EFFORT),"wrong model")
    ensure(a["positive_controls"]==5 and a["faults_caught"]==19,"controls gate")
    ensure(len(p["cases"])==len(a["cases"])==4 and len(set(p["cases"].values()))==4,"dispatch count")
    ensure(not (archive_root/BLIND).exists(),"blind run already archived")
    out.mkdir(parents=True,exist_ok=False)
    ids={k:f"trial-{v}" for k,v in zip(ORDER,Random(SEED+5).sample(range(100000,999999),4),strict=True)}
    receipt={"run_id":BLIND,"build_commit":a["tested_commit"],"archive_sha256":anchor,
             "model":MODEL,"reasoning_effort":EFFORT,"timeout_seconds":TIMEOUT,
             "acceptance_sha256":digest(bundle/"acceptance.json"),"cases":ids,
             "protocol_sha256":digest(bundle/"protocol.json"),"code_sha256":a["code_sha256"]}
    write(out/"dispatch_freeze.json",receipt)
    return bundle,p,a,ids


def trial(bundle,protocol,ack,ids,out,kind,previous,preflight_only=False,*,frozen_parent=None):
    uid=protocol["cases"][kind]
    alias=ids[kind]
    src=bundle/"tasks"/uid
    case=out/"tasks"/alias
    run=out/"first_submissions"/alias
    job=deepcopy_record(ack["cases"][uid])
    ensure(digest(src/"private/difficulty_manifest.json")==job["manifest_sha256"],"manifest drift")
    meta=read(src/"private/difficulty_manifest.json")
    ensure(meta["shortcut_audit"]["pass"] and meta["shortcut_audit"]["public_ooxml"]["pass"],"leak gate")
    public=case/"public"
    public.mkdir(parents=True,exist_ok=False)
    (case/"private").mkdir()
    for name in ("oracle.json","difficulty_manifest.json"):
        shutil.copyfile(src/"private"/name,case/"private"/name)
    shutil.copyfile(src/"public/instruction.md",public/"instruction.md")
    parent=None
    if frozen_parent:
        ensure(not previous and kind=="reissue" and
               all(job["public_sha256"][n]==frozen_parent["files"][n] for n in NATIVE_FILES),"external T2 mismatch")
        parent=frozen_parent["binding_sha256"]
    if previous:
        old=out/"first_submissions"/ids[previous]
        receipt=read(old/"graded_receipt.json")
        ensure(receipt["submitted"],"incomplete parent")
        path=old/"first_delivery"
        ensure(file_hashes(path)==receipt["sha256"],"first delivery changed")
        parent=receipt["binding_sha256"]
    else:
        path=src/"public"
    for n in NATIVE_FILES:
        shutil.copyfile(path/n,public/n)
        if previous:
            job["public_sha256"][n]=receipt["sha256"][n]
    ensure({n.name:digest(n) for n in public.iterdir()}==job["public_sha256"],"dispatch drift")
    write(case/"input_receipt.json",dict(input_sha256=job["public_sha256"],source_case=uid,
          parent_binding=parent,parent_files={n:receipt["sha256"][n] for n in NATIVE_FILES} if previous else (
              {n:frozen_parent["files"][n] for n in NATIVE_FILES} if frozen_parent else None),
          event_sha256=meta["event_sha256"],parser=meta["parser"]))
    env=backend.isolated_env()
    with TemporaryDirectory(prefix="scoped-office-",dir="/dev/shm") as auth:
        mounts=prepare(out,job,alias,Path(shutil.which("codex")).resolve(),auth,env,instructions="")
        ensure(digest(run/"prompt.txt")==job["public_sha256"]["instruction.md"],"hidden prompt")
        ensure({p.name for p in (run/"submission").iterdir() if p.is_file()}==set(job["public_sha256"]),"boundary")
        if preflight_only:
            return
        print("PUBLIC_ONLY",alias,flush=True)
        with WriteMonitor(run/"submission") as monitor:
            interval=launch(out,alias,mounts,env,Barrier(1))
    frozen=run/"first_delivery"
    frozen.mkdir()
    for name in (*NATIVE_FILES,LOG):
        item=run/"submission"/name
        if item.is_file() and not item.is_symlink():
            shutil.copyfile(item,frozen/name)
            (frozen/name).chmod(0o444)
    hashes=file_hashes(frozen)
    returned=interval["status"]=="first_submission" and set(NATIVE_FILES)<=hashes.keys()
    record={"submitted":returned,"sha256":hashes,"event_sha256":meta["event_sha256"],
            "parent_binding":parent,"parser":meta["parser"],"timing":monitor.summary(),
            "binding_sha256":sha([hashes,parent,meta["event_sha256"],meta["parser"]])}
    write(run/"first_delivery_receipt.json",record)
    if returned:
        try:
            # Frozen control baselines remain the target even if the previous agent made a mistake.
            score=evaluate(frozen,src)
            score["logs"]["timing"]=monitor.summary()
            write(run/"layered_evaluation.json",score)
            record.update(office_strict=score["office"]["office_strict"],mechanism_pass=score["mechanism"]["mechanism_pass"],
                          task_pass=score["task_pass"])
            snapshot=state_snapshot(frozen,src,parent=parent,input_files=job["public_sha256"])
            write(run/"state_snapshot.json",snapshot)
            record["binding_sha256"]=snapshot["binding_sha256"]
        except Exception:
            (run/"grading_error.txt").write_text(traceback.format_exc())
            record["grading_exception"]=True
    write(run/"graded_receipt.json",record)
    print("FIRST_ATTEMPT",alias,returned,record.get("office_strict"),record.get("mechanism_pass"),flush=True)
    return record


def deepcopy_record(row):
    return json.loads(json.dumps(row))


def dispatch(archive,out,preflight=False):
    bundle,p,a,ids=freeze_run(archive,out)
    def call(k,parent=None):
        try:
            return trial(bundle,p,a,ids,out,k,parent,preflight)
        except Exception:
            (out/(ids[k]+"_error.txt")).write_text(traceback.format_exc())
            print("ERROR",ids[k],flush=True)
            raise
    if preflight:
        for k in ORDER:
            call(k)
        print("ISOLATED_PREFLIGHT_OK",flush=True)
        return
    results={}
    def sequence():
        previous=None
        for k in ORDER[1:]:
            results[k]=call(k,previous)
            if not results[k]["submitted"]:
                break
            previous=k
    with ThreadPoolExecutor(max_workers=2) as pool:
        future=pool.submit(sequence)
        results[ORDER[0]]=call(ORDER[0])
        future.result()
    spans=[read(x) for x in out.glob("first_submissions/*/execution.json")]
    turns=[(x["turn_started_ns"],x.get("turn_ended_ns",x["process_ended_ns"])) for x in spans if "turn_started_ns" in x]
    write(out/"execution_summary.json",{"cases":results,"invocations":len(spans),"peak":peak(turns) if turns else 0,
          "delivered":sum(r["submitted"] for r in results.values()),
          "strict":sum(r.get("office_strict",False) for r in results.values()),
          "mechanism":sum(r.get("mechanism_pass",False) for r in results.values()),
          "elapsed_s":(max(x["process_ended_ns"] for x in spans)-min(x["process_started_ns"] for x in spans))/1e9})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=("seal","preflight","blind"))
    parser.add_argument("archive",type=Path)
    parser.add_argument("path",type=Path)
    args=parser.parse_args()
    if args.mode=="seal":
        seal_inputs(args.path.resolve(),args.archive.resolve())
    else:
        dispatch(args.archive.resolve(),args.path.resolve(),args.mode=="preflight")
