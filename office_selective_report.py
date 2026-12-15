"""Read-only audit of delivered files. Preserve every frozen score, including errors."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
import re
from pathlib import Path

from multifile_reconstruction.reasoning_graph_mvp.logic_first import hotel_office as native
from office_selective_logic import BLIND, BUILD, ORDER, ensure, sha
from office_selective_review import file_hashes, NATIVE_FILES, state_snapshot, LOG
from research_archive import Archive, digest, read, write, verify_inventory


def locations(before, delivery, oracle):
    """Inventory *actual* business deltas for log review, never score log text as an edit."""
    def observe(folder):
        return {x['evidence_id']: x for x in native.read_observations(folder, oracle['bindings'])}
    old, new = observe(before), observe(delivery)
    changes = defaultdict(list)
    for key, b in old.items():
        a = new[key]
        if b["value"] == a["value"]:
            continue
        loc = a["location"]
        if loc["kind"] == "cell":
            name = loc["sheet"] + "!" + loc["cell"]
        elif loc["kind"] == "paragraph":
            name = "paragraph (zero-based) " + str(loc["paragraph"])
        else:
            shape = 'table' if loc["kind"] == 'table' else 'chart'
            name = f"slide (zero-based) {loc['slide']} {shape} {loc['shape']}"
        changes[a["file"]+" / "+name].append({"key":key, "node":a["node_id"],
                                                  "before":b["value"], "after":a["value"]})
    return dict(changes)


def compare_log(path, changes):
    """Diagnostic only. Link evidence by exact location or a unique business label."""
    entries = []
    for j,line in enumerate(path.read_text(encoding="utf-8").splitlines() if path.is_file() else (),1):
        try:
            item = json.loads(line)
            if isinstance(item,dict):
                entries.append((j,item))
        except ValueError:
            pass
    links = {}
    names = {"issued.roster":"酒店编号集合", "issued.report.1":"季度成本余量合计", "e.report":"例外上报"}
    for key,deltas in changes.items():
        file,where = key.split(' / ',1)
        links[key] = []
        for j,e in entries:
            if e.get("file") != file:
                continue
            loc = str(e.get("location",""))
            if file == 'review.xlsx':
                address = where.rpartition('!')[2]
                matched = bool(re.search(r"(?<![A-Za-z0-9])"+address+r"(?![A-Za-z0-9])",loc.replace("$","")))
            elif file == 'policy.docx':
                name = names.get(deltas[0]['node'])
                matched = bool(name and name in loc)
            else:
                slide,kind,_ = where.rsplit(" ",3)[1:]
                view = deltas[0]['node'].split('.')[2]
                page = re.search(r"(?:第|[Ss]lide)\s*"+str(int(slide)+1)+r"(?:\s*页|\b)",loc)
                label = ("图表","原生图","图及","图与","图和","chart") if kind=="chart" else ("配套表","配表","表格","table")
                matched = bool(page or (view in loc and any(x in loc for x in label)))
            if matched:
                links[key].append(j)
    return {"matched":sum(bool(x) for x in links.values()),"total":len(links),
            "links":links,"check_manually":[k for k,v in links.items() if not v],
            "unit":"cell, paragraph, table or chart including its embedded data. Location matching alone does not verify semantics."}


def inspect(bundle, work, mode, protocol, cases, parent):
    alias = cases[mode]
    case = bundle/"tasks"/protocol["cases"][mode]
    submitted = work/"first_submissions"/alias
    source = work/"tasks"/alias
    initial = source/"public"
    delivery = submitted/"first_delivery"
    meta = read(source/"input_receipt.json")
    execution = read(submitted/"execution.json")
    original = read(submitted/"graded_receipt.json")
    receipt = read(submitted/"first_delivery_receipt.json")
    snapshot = read(submitted/"state_snapshot.json")
    score = read(submitted/"layered_evaluation.json")
    manifest = read(case/"private/difficulty_manifest.json")
    inputs = {n.name:digest(n) for n in initial.iterdir()}
    ensure(set(inputs) == {*NATIVE_FILES,"instruction.md"} and inputs == meta["input_sha256"], "input drift")
    ensure(inputs["instruction.md"] == digest(case/"public/instruction.md") == digest(submitted/"prompt.txt"), "prompt drift")
    for name in NATIVE_FILES:
        intended = manifest["public_sha256"] if parent is None else parent["files"]
        ensure(inputs[name] == intended[name], "mismatched parent: "+name)
    prev = parent["binding_sha256"] if parent else None
    ensure(meta["parent_binding"] == receipt["parent_binding"] == original["parent_binding"] == prev, "parent")
    ensure(meta["event_sha256"] == manifest["event_sha256"] == receipt["event_sha256"] == original["event_sha256"], "event")
    ensure(file_hashes(delivery) == receipt["sha256"] == original["sha256"], "submission drift")
    ensure(snapshot == state_snapshot(delivery,case,parent=prev,input_files=inputs), "parsed layer drift")
    ensure(snapshot['binding_sha256'] == original['binding_sha256'], "snapshot mismatch")
    ensure(sha({k:v for k,v in snapshot.items() if k!='binding_sha256'}) == snapshot['binding_sha256'], "hash")
    layers = score["office"]
    mech = score["mechanism"]
    ensure((original["office_strict"],original["mechanism_pass"],original["task_pass"]) ==
           (layers["office_strict"],mech["mechanism_pass"],score["task_pass"]), "original scores differ")
    charts = score["raw_evaluation"]["charts"]
    ensure(set(charts)==set(manifest["required"]+manifest["protected"]) and len(charts)==12, "chart coverage")
    readback = {}
    for v, item in charts.items():
        parts = item["parts"]
        ensure(set(parts)=={"chart_cache","chart_workbook","table"}, "parts")
        readback[v] = {"role":"required" if v in manifest['required'] else "protected",
                       "parts":{k:p["correct"] for k,p in parts.items()},"correct":item["correct"]}
    trace = [json.loads(line) for line in (submitted/"events.jsonl").read_text().splitlines() if line.strip()]
    sessions = [x["thread_id"] for x in trace if x["type"]=="thread.started"]
    ensure(len(sessions)==1 and execution["model"] == protocol["model"] and execution["effort"] == protocol["effort"], "backend")
    deltas = locations(initial,delivery,read(case/"private/oracle.json"))
    return {"mode":mode,"alias":alias,"session_hash":sha(sessions),"verified":True,
            "prior_receipt":prev, "binding":snapshot["binding_sha256"],"event":snapshot["event_sha256"],
            "strict":layers["office_strict"],"mechanism":mech["mechanism_pass"],"task":score["task_pass"],
            "required":manifest["required"],"protected":manifest["protected"],"layers":layers,
            "parts":readback, "changed_locations":deltas,"log":score["logs"],
            "log_location_links":compare_log(delivery/LOG,deltas),
            "first_utc":execution["process_started_utc"],"last_utc":execution["process_ended_utc"],
            "elapsed_s":round((execution["process_ended_ns"]-execution["process_started_ns"])/1e9,3),
            "usage":[x.get("usage") for x in trace if x.get("type")=="turn.completed"],
            "calls":sum(x["type"]=="item.completed" and x["item"]["type"]=="command_execution" for x in trace)},snapshot


def summarize(archive, work):
    frozen = read(work/"dispatch_freeze.json")
    verify_inventory(archive/BUILD,frozen["archive_sha256"])
    bundle = archive/BUILD/"bundle"
    protocol = read(bundle/"protocol.json")
    ensure(digest(bundle/"protocol.json")==frozen["protocol_sha256"] and
           digest(bundle/"acceptance.json")==frozen["acceptance_sha256"], "seal mismatch")
    ensure(all(digest(Path(f))==h for f,h in frozen["code_sha256"].items()), "frozen code mismatch")
    series = {}
    parent = None
    for k in ORDER:
        row, snap = inspect(bundle,work,k,protocol,frozen["cases"],parent)
        series[k] = row
        if k != "adjudication":
            parent = snap
    ensure(len(set(r["session_hash"] for r in series.values()))==4, "session reuse")
    executed = read(work/"execution_summary.json")
    ensure(executed["delivered"]==executed["invocations"]==4,"incomplete series")
    return {"blind":BLIND,"build":BUILD,"build_commit":frozen["build_commit"],"readback_verified":True,
            "independent_bases":1,"new_scores":0,"peak":executed["peak"],"elapsed_s":executed["elapsed_s"],"rows":series}


def archive_run(root, out, audit):
    ensure(not (root/BLIND/"inventory.json").exists(), "sealed already")
    a = Archive("office_selective_blind",BLIND,private_root=root)
    a.tree(out/"blind","evidence","isolated_first_attempt")
    a.add(out/"dispatch.stdout","dispatch.stdout","launch")
    a.add(out/"preflight.out","preflight.out","isolation")
    a.add(out/"readback.json","readback.json","hash_verification")
    a.add(out/"audit_notes.md","audit_notes.md","manual_review")
    a.add(Path(__file__),"frozen_code/office_selective_report.py","verification_code")
    a.add(Path("office_selective_diagnosis.py"),"frozen_code/office_selective_diagnosis.py","verification_code")
    a.add(out/"sequence_diagnosis.json","sequence_diagnosis.json","posthoc_only")
    a.add(out/"execution_commit.txt","execution_commit.txt","execution_baseline")
    rows = list(audit["rows"].values())
    a.seal("同权冲突与定向回滚四份首次提交","office_selective",{
        "build_commit":audit["build_commit"], "build":BUILD,
        "execution_lock":read(out/"blind/dispatch_freeze.json")["archive_sha256"],
        "execution_commit":(out/"execution_commit.txt").read_text().strip(),
        "model":read(out/"blind/dispatch_freeze.json")["model"],"effort":read(out/"blind/dispatch_freeze.json")["reasoning_effort"],
        "instances":len(rows),"independent_bases":1,"first_submissions":len(rows),
        "office_strict":sum(r["strict"] for r in rows),"mechanism":sum(r["mechanism"] for r in rows),
        "joint":sum(r["task"] for r in rows),"peak":audit["peak"],"elapsed_s":audit["elapsed_s"]})
    anchor = read(a.public/"manifest.json")["private_archive"]["inventory_sha256"]
    verify_inventory(a.private,anchor)
    print("SEALED",anchor,len(a.files))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("directory",type=Path,help="Parent of blind/ containing dispatch.stdout")
    parser.add_argument("--seal",action="store_true",help="Archive only after independent review")
    args = parser.parse_args()
    review = summarize(args.archive,args.directory/"blind")
    target = args.directory/"readback.json"
    if target.exists():
        ensure(read(target)==review, "existing readback does not match the frozen inputs")
    else:
        write(target,review)
    for k,row in review["rows"].items():
        print(k, row['strict'],row['mechanism'],len(row['changed_locations']),row['log']['entry_count'])
    if args.seal:
        archive_run(args.archive,args.directory,review)
