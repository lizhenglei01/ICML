"""Dispatch the three independently frozen diagnostic variants once each."""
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
    assert acceptance["passed"] and acceptance["constructed"]==3 and acceptance["business_graphs"]==1
    assert acceptance["model_calls_before_freeze"]==0
    protocol=read(source/"protocol.json")
    assert protocol["registered_model_calls"]==3
    rng=Random(protocol["order_seed"])
    cases={}
    for (uid,row),code in zip(sorted(acceptance["cases"].items()),rng.sample(range(100000,999999),3),strict=True):
        alias=f"trial-{code}"
        original=source/"tasks"/uid
        dest=out/"tasks"/alias
        shutil.copytree(original/"public",dest/"public")
        (dest/"private").mkdir()
        for file in ("oracle.json","difficulty_manifest.json"):
            shutil.copy2(original/"private"/file,dest/"private"/file)
        assert digest(dest/"private/difficulty_manifest.json")==row["manifest_sha256"]
        audit=read(dest/"private/difficulty_manifest.json")["shortcut_audit"]["public_ooxml"]
        assert audit["pass"] and audit["private_boundary_pass"] and audit["fixed_metadata_pass"]
        cases[alias]={"source_case":uid,**row}
    order=list(cases)
    rng.shuffle(order)
    receipt={"benchmark_commit":subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
             "runner_sha256":digest(Path(__file__)),"model":MODEL,"effort":EFFORT,"wall_time_seconds":TIMEOUT,
             "build_inventory_sha256":digest(source/"inventory.json"),"acceptance_sha256":digest(source/"acceptance.json"),
             "protocol_sha256":digest(source/"protocol.json"),"registered_model_calls":3,"order":order,"cases":cases}
    write(out/"dispatch_freeze.json",receipt)
    print("FROZEN three diagnostic interventions; exactly three session starts authorized",flush=True)
    run=execute_phase(out,receipt,order,"diagnostic")
    write(out/"execution_summary.json",{"invocations":run["invocations"],"peak":run["actual_peak"],"diagnostic":run})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("out",type=Path)
    args=parser.parse_args()
    main(args.source.resolve(),args.out.resolve())
