"""Dispatch the released 12-task Office trial using a frozen evaluator and public-only mounts."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from random import Random
import shutil
import subprocess
from tempfile import TemporaryDirectory
from threading import Barrier

from chart_applicability_review import assess
from chart_scope_factorial_run import EFFORT, MODEL, NATIVE_FILES, TIMEOUT, backend, launch, peak, prepare
from multifile_reconstruction.reasoning_graph_mvp.logic_first.edit_reasons import check_edit_reasons
from research_archive import digest, read, verify_inventory, write

SOURCE_COMMIT = "90e7beaa08bae423260758b51cba9132e95c7d67"
RUN_ID = "applicability_metadata_fixed_20261215"
ORDER_SEED = 20261215


def freeze(source, out):
    repo = Path(__file__).resolve().parent
    actual = subprocess.check_output(["git","-C",str(repo),"rev-parse","HEAD"],text=True).strip()
    if actual!=SOURCE_COMMIT:
        subprocess.run(["git","-C",str(repo),"diff","--quiet",SOURCE_COMMIT,"--",
                        "chart_applicability_review.py","chart_applicability_run.py","chart_scope_factorial_run.py",
                        "multifile_reconstruction/reasoning_graph_mvp/logic_first/hotel_office.py",
                        "multifile_reconstruction/reasoning_graph_mvp/logic_first/hotel_agent.py"],check=True)
    archive = read(repo/"experiments/chart_applicability_metadata_fix/manifest.json")
    assert archive["run_id"]==source.name==RUN_ID
    verify_inventory(source,archive["private_archive"]["inventory_sha256"])
    acceptance = read(source/"acceptance.json")
    assert acceptance["passed"] and acceptance["constructed"]==12 and acceptance["model_attempts"]==0
    protocol = read(source/"protocol.json")
    assert Counter(row["variant"] for row in acceptance["cases"].values())==dict(A=4,B=4,C=4)
    seed = Random(ORDER_SEED)
    scrambled = seed.sample(range(100000,999999),12)
    dispatch = {}
    for index,(case,info) in enumerate(sorted(acceptance["cases"].items())):
        target=f"trial-{scrambled[index]}"
        origin=source/"tasks"/case
        package=out/"tasks"/target
        shutil.copytree(origin/"public",package/"public")
        for name in ("oracle.json","difficulty_manifest.json"):
            (package/"private").mkdir(exist_ok=True)
            shutil.copy2(origin/"private"/name,package/"private"/name)
        manifest=read(package/"private/difficulty_manifest.json")
        public=package/"public"
        assert set(p.name for p in public.iterdir())=={*NATIVE_FILES,"instruction.md"}
        assert {p.name:digest(p) for p in public.iterdir()}==info["public_sha256"]
        assert digest(package/"private/oracle.json")==info["oracle_sha256"]
        audit=manifest["shortcut_audit"]["public_ooxml"]
        assert audit["pass"] and audit["private_boundary_pass"] and audit["fixed_metadata_pass"]
        dispatch[target]={"source_case":case,"group":info["group"],"variant":info["variant"],
                          "public_sha256":info["public_sha256"],"oracle_sha256":info["oracle_sha256"],
                          "manifest_sha256":digest(package/"private/difficulty_manifest.json")}
    pilot=[case for case,meta in dispatch.items() if meta["group"]==protocol["frozen_groups"][0]["group"]]
    remainder=[case for case in dispatch if case not in pilot]
    seed.shuffle(pilot)
    seed.shuffle(remainder)
    assert len(pilot)==3 and len(remainder)==9
    for name in ("acceptance.json","protocol.json","layered_controls.json","metadata_comparison.json","inventory.json"):
        (out/"freeze_inputs").mkdir(exist_ok=True)
        shutil.copy2(source/name,out/"freeze_inputs"/name)
    receipt={"source_run":source.name,"benchmark_commit":SOURCE_COMMIT,"execution_checkout_commit":actual,
             "runner_sha256":digest(Path(__file__)),
             "evaluator_sha256":digest(repo/"chart_applicability_review.py"),
             "source_inventory_sha256":digest(source/"inventory.json"),"acceptance_sha256":digest(source/"acceptance.json"),
             "layered_controls_sha256":digest(source/"layered_controls.json"),"dispatch_order_seed":ORDER_SEED,
             "model":MODEL,"effort":EFFORT,"wall_time_seconds":TIMEOUT,"provider_seed":None,
             "pilot_order":pilot,"remaining_order":remainder,"cases":dispatch,
             "release":"12 tasks only; one independent session per task; no benchmark sample expansion",
             "freeze_utc":datetime.now(timezone.utc).isoformat()}
    write(out/"dispatch_freeze.json",receipt)
    print(f"FROZEN 12 complete cases and grading evidence; acceptance {receipt['acceptance_sha256']}",flush=True)
    return receipt


def snapshot_grade(root,case,interval):
    run=root/"first_submissions"/case
    package=root/"tasks"/case
    source=run/"submission"
    snapshot=run/"first_delivery"
    snapshot.mkdir()
    copied={}
    for name in (*NATIVE_FILES,"edit_reasons.jsonl"):
        item=source/name
        if name=="edit_reasons.jsonl" and not item.exists():
            item=run/"completion"/name
        if item.is_file() and not item.is_symlink():
            saved=snapshot/name
            shutil.copy2(item,saved)
            copied[name]=digest(saved)
    altered={name for name in NATIVE_FILES if name in copied and copied[name]!=digest(package/"public"/name)}
    for item in snapshot.iterdir():
        item.chmod(0o444)
    receipt={"returned":interval["status"]=="first_submission","sha256":copied,
             "office_payload_complete":set(NATIVE_FILES)<=copied.keys(),
             "bytes_changed":sorted(altered),"reason_log":check_edit_reasons(snapshot/"edit_reasons.jsonl",set(NATIVE_FILES),altered)}
    write(run/"first_delivery_receipt.json",receipt)
    if receipt["returned"] and receipt["office_payload_complete"]:
        try:
            score=assess(snapshot,package)
        except (ValueError,KeyError,AttributeError,OSError,IndexError,TypeError,RuntimeError) as error:
            score={"scoring_error":f"{type(error).__name__}: {error}"}
        write(run/"layered_evaluation.json",score)
        receipt["score_available"]="whole_pass" in score
        receipt["whole_pass"]=score.get("whole_pass")
    else:
        receipt.update(score_available=False,whole_pass=None)
    write(run/"graded_receipt.json",receipt)
    print("GRADED",case,receipt["returned"],receipt["whole_pass"],flush=True)
    return receipt


def execute_phase(root,receipt,order,label):
    codex=Path(shutil.which("codex")).resolve()
    if len(order)==0:
        raise ValueError("No released cases in phase")
    env=backend.isolated_env()
    if not codex.is_file():
        raise RuntimeError("Codex executable unavailable")
    intervals={}
    results={}
    with TemporaryDirectory(prefix="approval-scope-auth-",dir="/dev/shm") as auth:
        with ThreadPoolExecutor(max_workers=len(order)) as pool:
            preflight={case:pool.submit(prepare,root,receipt["cases"][case],case,codex,auth,env,instructions="") for case in order}
            mounts={case:task.result() for case,task in preflight.items()}
            for case in order:
                prompt=root/"first_submissions"/case/"prompt.txt"
                assert digest(prompt)==receipt["cases"][case]["public_sha256"]["instruction.md"]
            print(f"BOUNDARY_OK {label} {len(order)} independent public-only workspaces",flush=True)
            barrier=Barrier(len(order))
            plans={pool.submit(launch,root,case,mounts[case],env,barrier):case for case in order}
            with ThreadPoolExecutor(max_workers=3) as grading:
                pending={}
                for future in as_completed(plans):
                    case=plans[future]
                    intervals[case]=future.result()
                    pending[case]=grading.submit(snapshot_grade,root,case,intervals[case])
                results={case:future.result() for case,future in pending.items()}
    turns=[(v["turn_started_ns"],v.get("turn_ended_ns",v["process_ended_ns"])) for v in intervals.values()
           if "turn_started_ns" in v]
    status={"phase":label,"invocations":len(intervals),"started_turns":len(turns),"actual_peak":peak(turns),
            "first_submissions":sum(v["returned"] for v in results.values()),
            "graded":sum(v["score_available"] for v in results.values()),"cases":results}
    write(root/f"{label}_summary.json",status)
    print("PHASE_COMPLETED",label,status["first_submissions"],status["graded"],"PEAK",status["actual_peak"],flush=True)
    return status


def main(source,out):
    out.mkdir(parents=True,exist_ok=False)
    receipt=freeze(source,out)
    first=execute_phase(out,receipt,receipt["pilot_order"],"pilot")
    if not first["graded"]:
        raise RuntimeError("Pilot yielded no usable scoring path; preserve first attempts before diagnosing")
    second=execute_phase(out,receipt,receipt["remaining_order"],"remainder")
    write(out/"execution_summary.json",{"pilot":first,"remainder":second,"peak":max(first["actual_peak"],second["actual_peak"]),
          "invocations":first["invocations"]+second["invocations"]})


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("sealed_source",type=Path)
    cli.add_argument("output",type=Path)
    opts=cli.parse_args()
    main(opts.sealed_source.resolve(),opts.output.resolve())
