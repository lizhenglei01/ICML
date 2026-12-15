"""Run the initial A/B/C triplet and, if scheduled, the remaining frozen small batch."""
from __future__ import annotations

import argparse
from pathlib import Path
from random import Random
import shutil
import subprocess

from chart_applicability_blind_run import execute_phase
from chart_scope_factorial_run import EFFORT,MODEL,TIMEOUT
from research_archive import digest,read,verify_inventory,write


def main(source,out):
    out.mkdir(parents=True,exist_ok=False)
    verify_inventory(source)
    acceptance=read(source/"acceptance.json")
    protocol=read(source/"protocol.json")
    assert acceptance["passed"] and acceptance["constructed"]==9
    assert acceptance["model_calls_before_freeze"]==0 and protocol["initial_model_calls"]==3
    assert protocol["blanket_expansion_authorized"] is False
    selected={uid:row for uid,row in acceptance["cases"].items() if row["group"]==protocol["blind_pilot_group"]}
    assert {v["variant"] for v in selected.values()}=={"A","B","C"} and len(selected)==3
    rng=Random(829041)
    dispatch={}
    registered=acceptance["cases"]
    for (uid,job),number in zip(sorted(registered.items()),rng.sample(range(100000,999999),9),strict=True):
        case=f"trial-{number}"
        original=source/"tasks"/uid
        target=out/"tasks"/case
        shutil.copytree(original/"public",target/"public")
        (target/"private").mkdir()
        for name in ("oracle.json","difficulty_manifest.json"):
            shutil.copy2(original/"private"/name,target/"private"/name)
        assert digest(target/"private/difficulty_manifest.json")==job["manifest_sha256"]
        manifest=read(target/"private/difficulty_manifest.json")
        assert manifest["shortcut_audit"]["public_ooxml"]["fixed_metadata_pass"]
        assert manifest["shortcut_audit"]["public_ooxml"]["private_boundary_pass"]
        dispatch[case]={"source_case":uid,**job}
    order=[case for case,meta in dispatch.items() if meta["source_case"] in selected]
    remaining=[case for case in dispatch if case not in order]
    rng.shuffle(order)
    rng.shuffle(remaining)
    receipt={
        "source_run":source.name,"benchmark_commit":subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
        "runner_sha256":digest(Path(__file__)),"model":MODEL,"effort":EFFORT,"wall_time_seconds":TIMEOUT,
        "source_inventory_sha256":digest(source/"inventory.json"),"acceptance_sha256":digest(source/"acceptance.json"),
        "protocol_sha256":digest(source/"protocol.json"),"initial_calls":3,"order":order,"cases":dispatch,
        "remaining_order":remaining if protocol.get("complete_locked_small_batch") else [],
    }
    write(out/"dispatch_freeze.json",receipt)
    print("FROZEN 9 accepted tasks; 3 initial model calls",flush=True)
    record=execute_phase(out,receipt,order,"pilot")
    if receipt["remaining_order"] and record["graded"]:
        rest=execute_phase(out,receipt,receipt["remaining_order"],"remainder")
    else:
        rest=None
    write(out/"execution_summary.json",{
        "pilot":record,"remainder":rest,"invocations":record["invocations"]+(rest["invocations"] if rest else 0),
        "peak":max(record["actual_peak"],rest["actual_peak"] if rest else 0),
        "authorized_stage":"fixed_small_batch","further_model_calls_require_verified_scope_error":True,
    })


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sealed_source",type=Path)
    parser.add_argument("out",type=Path)
    args=parser.parse_args()
    main(args.sealed_source.resolve(),args.out.resolve())
