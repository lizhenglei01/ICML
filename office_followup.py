"""Missing-review, clarified reissue, independent inventory replication. No feedback between stages."""
import argparse
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from copy import deepcopy
import json
from pathlib import Path
from random import Random
import shutil
import subprocess

import office_evidence_gap as gap
import office_selective_build as build
from office_selective_logic import (ORDER, ensure, engine, sha, plan, SOURCE, BUILD, BLIND, dual, states)
from office_selective_review import NATIVE_FILES, state_snapshot
from office_selective_run import trial, MODEL, EFFORT, TIMEOUT
from office_selective_report import inspect
from office_t3_order_review import RUN as REVISION, NEW
from research_archive import Archive, digest, read, verify_inventory, write
from chart_applicability_leak_audit import audit_public

STAGES = ("missing", "revised", "inventory")
SEEDS = (66348, 413816, 87124)
INVENTORY = "applicability_metadata_fixed_20261215"
BASE = "office_followup_20261215"
CODE = tuple(dict.fromkeys((*build.FREEZE_FILES,"office_followup.py","office_evidence_gap.py",
    "office_selective_report.py","office_t3_order_review.py","office_t3_public_audit.py",
    "chart_scope_factorial.py","chart_applicability_rebuild.py","research_archive.py",
    "multifile_reconstruction/reasoning_graph_mvp/logic_first/edit_reasons.py",
    "multifile_reconstruction/reasoning_graph_mvp/logic_first/unified_office.py")))


def verified(archive,label,expected_id):
    manifest=read(Path("experiments")/label/"manifest.json")
    ensure(manifest["run_id"]==expected_id,"archive id")
    root=archive/expected_id
    verify_inventory(root,manifest["private_archive"]["inventory_sha256"])
    return root


def registration(stage):
    seed=SEEDS[STAGES.index(stage)]
    modes={"missing":ORDER[:1],"revised":ORDER[-1:],"inventory":ORDER}[stage]
    rng=Random(seed+101)
    mapping=lambda name: dict(zip(modes,[f"{name}-{n}" for n in rng.sample(range(100000,999999),len(modes))]))
    return dict(run_id=BASE+"_"+stage,stage=stage,seed=seed,order=list(modes),cases=mapping("case"),
        trials=mapping("trial"),model=MODEL,effort=EFFORT,timeout=TIMEOUT,first_delivery_only=True,
        planned_stages=STAGES,planned_seeds=SEEDS,independent_graphs=2,
        base="inventory" if stage=="inventory" else "hotel",inventory_base="group 2, case-2418",
        sample_rule="one missing-release hold plus one missing superseded review, v2 T3, inventory same gap and T1-T3",
        expansion="No scaling in pilot. Minimum two independently confirmed business bases. No counting views or rounds.",
        rubric="Office strict and mechanism required. Logs audited separately. No score feedback or corrected resubmission.",
        ambiguity="Retain frozen 3/4, compatible 4/4, unambiguous 3/3 separately; never grade old T3 using v2.",
        new_sessions_only=True, model_calls_before_freeze=0)


def selected_profile(kind,graph,event,commands,facts,source):
    missing=kind=="adjudication"
    note=build.notice(kind,graph,event,commands)
    if kind=="reissue":
        from office_t3_order_review import clarify
        note=clarify(note,commands[-1]["cap"])
    terms=build.PUBLISH
    procedure=gap.ORDER_RULE+(gap.RULE if missing else build.BOOK_RULE)
    if source==INVENTORY:
        ensure(event["field"]=="closing_quantity","unexpected inventory event")
        note=note.replace("当月实际营业收入（不含税，元）","季度末批次在库件数（件）")
        note=note.replace("收入","在库件数").replace(" 元。"," 件。").replace("酒店","仓库")
        procedure=procedure.replace("收入更正","在库件数更正")
        terms=terms.replace("酒店","仓库")
    return dict(missing_review=missing,procedure=procedure,publication=terms,instruction=note,
                report=gap.report(gap.resolve(facts)[0]) if missing else None,source=source)


def load_source(archive,stage):
    if stage=="missing":
        return (*build.retrieve(archive),SOURCE)
    root=verified(archive,"chart_applicability_metadata_fix",INVENTORY)
    cfg=read(root/"protocol.json")["frozen_groups"][1]
    ensure(cfg["ids"]["A"]=="case-2418","unregistered inventory input")
    folder=root/"tasks"/cfg["ids"]["A"]/"private"
    graph,truth=read(folder/"graph.json"),read(folder/"truth.json")
    hotel,_,_=build.retrieve(archive)
    ensure(graph["objects"].keys()!=hotel["objects"].keys() and graph["targets"]!=hotel["targets"]
           and [x["op"] for x in graph["productions"]]!=[x["op"] for x in hotel["productions"]],
           "same graph with different labels")
    ensure(cfg["event"]==truth["event"],"inventory event drift")
    return graph,truth,cfg,INVENTORY


def new_cases(archive,root,p):
    graph,truth,cfg,source=load_source(archive,p["stage"])
    selections=build.history(graph,truth)
    seed=p["seed"]
    _,facts,budgets,cap=plan(seed)
    limited=gap.omit_reviews(facts,seed)
    events=[dict(op="reserve",id="FY-814",approved=True),dict(op="release",id="GD-265",approved=True,cap=99),
            dict(op="withdraw",id="CX-318",approved=True,target="GD-265"),
            dict(op="release",id="GD-703",approved=True,cap=cap)]
    jobs={}
    with ProcessPoolExecutor(max_workers=len(p["order"])) as pool:
        for kind in p["order"]:
            f=limited if kind=="adjudication" else facts
            sel=selections[kind]
            ensure(len(sel[0][graph["targets"][0]]^sel[1][graph["targets"][0]])==2,"roster count")
            commands=events[:[0,2,3,4][ORDER.index(kind)]]
            profile=selected_profile(kind,graph,sel[2],commands,f,source)
            jobs[kind]=pool.submit(build.make_case,root,p["cases"][kind],kind,graph,sel,cfg,f,budgets,commands,profile=profile)
        done={k:v.result() for k,v in jobs.items()}
    if p["stage"]=="inventory":
        ensure(len({tuple(done[k]["required"]) for k in ORDER[:3]})==1 and
               set(done["reissue"]["required"])<set(done["release"]["required"]),"stage scope")
        for k,n in zip(ORDER[1:3],ORDER[2:]):
            ref=root/"tasks"/p["cases"][k]/"private/reference"
            nxt=root/"tasks"/p["cases"][n]/"public"
            ensure(build.native.snapshot(ref,NATIVE_FILES)==build.native.snapshot(nxt,NATIVE_FILES),"broken reference chain")
    return done


def revised_case(archive,root,p):
    """Inherit only the T2 business assets. No reading old answers as candidate submissions."""
    from office_t3_public_audit import audit
    src=verified(archive,"office_t3_order_audit",REVISION)
    sealed=verified(archive,"office_selective_build",BUILD)/"bundle"
    prev=verified(archive,"office_selective_blind",BLIND)/"evidence"
    case=root/"tasks"/p["cases"]["reissue"]
    public=case/"public"
    private=case/"private"
    code=read(sealed/"protocol.json")["cases"]["reissue"]
    baseline=sealed/"tasks"/code
    orig=baseline/"private"
    shutil.copytree(src/"v2/public",public)
    private.mkdir()
    for name in ("graph.json","truth.json","oracle.json","visibility.json","source_register.json","source_cell_map.json"):
        shutil.copyfile(orig/name,private/name)
    shutil.copytree(orig/"reference",private/"reference")
    m=read(orig/"difficulty_manifest.json")
    prior_id=read(prev/"dispatch_freeze.json")["cases"]["withdraw"]
    prior=prev/"first_submissions"/prior_id
    parent=read(prior/"state_snapshot.json")
    ensure(parent["binding_sha256"]==sha({k:v for k,v in parent.items() if k!="binding_sha256"}),"T2 binding")
    files={x.name:digest(x) for x in public.iterdir()}
    for fn in NATIVE_FILES:
        ensure(files[fn]==parent["files"][fn]==digest(prior/"first_delivery"/fn),"must inherit actual T2")
    independent=audit(public)
    ensure(files==read(src/"v2_input_check.json")["files"]==independent["files"],"v2 source drift")
    ensure(NEW.format(cap=independent["cap"]) in (public/"instruction.md").read_text() and
           files["instruction.md"]!=m["notice_hash"],"not the signed clarification")
    ensure(independent["scopes"]["post"]==m["required"]!=independent["scopes"]["pre"],"order not discriminating")
    ensure(build.native.snapshot(public,NATIVE_FILES)==build.native.snapshot(baseline/"public",NATIVE_FILES),
           "actual T2 and expected business state differ")
    original=read(orig/"source_register.json")
    for key,rows in list(original.items()):
        if key=="paths":
            original[key]={tuple(k.split("/")):v for k,v in rows.items()}
        elif isinstance(rows,dict):
            original[key]={k:tuple(v) for k,v in rows.items()}
    found,accounts=build.recover(public,"reissue",original,{k:tuple(v) for k,v in m["opening"].items()})
    ledger=states(found,accounts,m["event_chain"])
    ensure(ledger[-1]==m["accounts"] and ledger[-2]==m["prior_accounts"],"T2/T3 ledger drift")
    rows,sql=dual(found)
    scope={v for v in rows if ledger[-1][v]["mandate"]!=ledger[-2][v]["mandate"]}
    ensure(sorted(scope)==m["required"],"SQL and public reconstruction")
    guard,mask=build.bound_gate(rows,found,scope,ledger[-1],"reissue",m["event_chain"],accounts)
    mapping={d:v for v,d in found["handoff"].items()}
    paths={(s[-1],s[1]):mapping[s[:2]] for s in found["signatures"].values()}
    receipts={val:paths[key] for key,val in found["paths"].items()}
    oo=audit_public(public,scope,list(found["handoff"]),
                    dict(signature=[mapping[s[:2]] for s in found["signatures"].values()],
                         receipt=[receipts[k] for k in found["estimates"]]),forbidden_values=(BASE,case.name,"top_claims","blockers"))
    ensure(oo["pass"],"T3 audit on actual incoming files")
    guard["public_ooxml"]=oo
    spec=dict(event=m["event"],event_chain=m["event_chain"],notice_hash=files["instruction.md"])
    m.update(case=case.name,public_sha256=files,shortcut_audit=guard,masked_evidence_witnesses=mask,
             notice_hash=spec["notice_hash"],event_sha256=sha(spec),actual_parent=parent["binding_sha256"],
             revision={"prior_notice":m["notice_hash"],"v2":files["instruction.md"],"old_score_reused":False})
    write(root/"external_parent.json",parent)
    write(private/"public_branch_readback.json",independent)
    write(private/"difficulty_manifest.json",m)
    return {"reissue":m}


def fingerprints():
    return {n:digest(Path(n)) for n in CODE}


def acceptance(root,p,cases):
    from office_borrow_audit import tie_audit
    tie=tie_audit()
    ensure(tie["identifier_invariant"],"identifier tie gate")
    tested={}
    jobs={}
    with ProcessPoolExecutor(max_workers=len(cases)) as pool:
        for k in cases:
            jobs[k]=pool.submit(build.controls,root/"tasks"/p["cases"][k])
        controls={k:f.result() for k,f in jobs.items()}
    parent=read(root/"external_parent.json")["binding_sha256"] if p["stage"]=="revised" else None
    for kind in p["order"]:
        m=cases[kind]
        case=root/"tasks"/p["cases"][kind]
        private=case/"private"
        audits=m["shortcut_audit"]
        ensure(audits["pass"] and audits["identifier_and_order_invariant"] and
               audits["public_ooxml"]["pass"] and audits["public_ooxml"]["fixed_metadata_pass"],"public gate")
        ensure({"approval","review","withdrawal","period","basis","threshold"}<=m["masked_evidence_witnesses"].keys(),
               "incomplete counterfactual evidence")
        ensure(len(m["charts"])==12 and len(m["required"])==(2 if kind=="reissue" else 4),"control size")
        ensure(all(digest(private/f)==m[key+"_sha256"] for f,key in
                   [("graph.json","graph"),("oracle.json","oracle"),("truth.json","truth")]),"oracle drift")
        ensure(m["business_audit"]["passed"],"business graph")
        start=state_snapshot(case/"public",case,parent=parent)
        end=state_snapshot(private/"reference",case,parent=parent)
        m["reference_states"]={"initial":start,"after":end}
        m["reference_only_parent_hash"]=parent
        write(private/"difficulty_manifest.json",m)
        if kind!="adjudication":
            parent=end["binding_sha256"]
        checks=controls[kind]
        ensure(all(r["task_pass"]==r["expected_pass"] and r["target_check"] for r in checks.values()),"control")
        count=sum(not r["expected_pass"] for r in checks.values())
        ensure(count==dict(adjudication=8,release=3,withdraw=5,reissue=5)[kind],("controls count",kind,count))
        tested[case.name]={k:m[k] for k in ("public_sha256","required","protected","oracle_sha256","event_sha256","graph_sha256")}
        tested[case.name].update(manifest_sha256=digest(private/"difficulty_manifest.json"),negative_controls=count)
    write(root/"layered_controls.json",controls)
    ack=dict(passed=True,cases=tested,model_calls_before_freeze=0,tie_audit=tie,code_sha256=fingerprints(),
             protocol_sha256=digest(root/"protocol.json"),tested_commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip())
    write(root/"acceptance.json",ack)
    return ack


def label(stage,role):
    return f"office_followup_{stage}_{role}"


def get(archive,stage,role):
    return verified(archive,label(stage,role),BASE+"_"+stage+"_"+role)


def seal(archive,stage,role,source,meta):
    name=label(stage,role)
    uid=BASE+"_"+stage+"_"+role
    ensure(not (archive/uid).exists(),"cannot overwrite sealed data")
    a=Archive(name,uid,private_root=archive)
    a.tree(source,"bundle" if role=="build" else "evidence",role)
    if role=="build":
        for n in CODE:
            a.add(Path(n),Path("frozen_code")/n,"frozen_code")
        for n in ("test_office_followup.py","test_approval_conflict.py","test_office_selective.py","test_office_t3_order.py"):
            a.add(Path(n),Path("tests")/n,"validation")
    a.seal("缺证据与跨轮复验 "+stage+" "+role,"office_followup",meta)
    get(archive,stage,role)
    print("SEALED",uid,len(a.files),digest(a.private/"inventory.json"),flush=True)


def prepare(archive,stage,work):
    p=registration(stage)
    if stage!="missing":
        prior=get(archive,STAGES[STAGES.index(stage)-1],"blind")
        ensure(read(prior/"evidence/first_results.json")["complete"],"previous stage unfinished")
    root=work/stage/"build"
    root.mkdir(parents=True,exist_ok=False)
    write(root/"protocol.json",p)
    tests=subprocess.run(["python","-m","pytest","-q","test_office_followup.py","test_approval_conflict.py",
                          "test_office_selective.py","test_office_t3_order.py"],text=True,capture_output=True)
    (root/"tests.txt").write_text(tests.stdout+tests.stderr)
    ensure(tests.returncode==0,"unit tests failed")
    cases=revised_case(archive,root,p) if stage=="revised" else new_cases(archive,root,p)
    a=acceptance(root,p,cases)
    external=read(root/"external_parent.json") if stage=="revised" else None
    for k in p["order"]:
        trial(root,p,a,p["trials"],work/stage/"preflight",k,None,True,frozen_parent=external)
        alias=p["trials"][k]
        shutil.copyfile(work/stage/"preflight/first_submissions"/alias/"preflight.txt",root/(alias+".txt"))
    ensure(a["code_sha256"]==fingerprints(),"change during freeze")
    seal(archive,stage,"build",root,dict(model_calls=0,commit=a["tested_commit"],protocol_sha256=a["protocol_sha256"],
         cases=len(cases),acceptance_sha256=digest(root/"acceptance.json"),
         negative_controls=sum(v["negative_controls"] for v in a["cases"].values())))


def run(archive,stage,work):
    locked=get(archive,stage,"build")
    root=locked/"bundle"
    p=read(root/"protocol.json")
    a=read(root/"acceptance.json")
    ensure(__debug__ and a["passed"] and a["protocol_sha256"]==digest(root/"protocol.json") and
           a["code_sha256"]==fingerprints() and p["stage"]==stage and p["trials"]==registration(stage)["trials"],
           "frozen specification mismatch")
    out=work/stage/"blind"
    ensure(not (archive/(p["run_id"]+"_blind")).exists(),"protected first completed session")
    out.mkdir(parents=True,exist_ok=False)
    ids=p["trials"]
    external=read(root/"external_parent.json") if stage=="revised" else None
    write(out/"dispatch_freeze.json",dict(cases=ids,archive_sha256=digest(locked/"inventory.json"),
          model=MODEL,effort=EFFORT,timeout=TIMEOUT,commit=a["tested_commit"],protocol_sha256=a["protocol_sha256"],
          acceptance_sha256=digest(root/"acceptance.json"),code_sha256=a["code_sha256"]))
    def sequence(kinds):
        previous=None
        for k in kinds:
            row=trial(root,p,a,ids,out,k,previous,frozen_parent=external)
            ensure(row["submitted"] and not row.get("grading_exception"),("no scored submission",k))
            previous=k
    if stage=="inventory":
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures=[pool.submit(sequence,x) for x in (ORDER[:1],ORDER[1:])]
            for f in futures:
                f.result()
    else:
        sequence(p["order"])
    finish(archive,stage,work)


def finish(archive,stage,work):
    root=get(archive,stage,"build")/"bundle"
    out=work/stage/"blind"
    p=read(root/"protocol.json")
    ensure(fingerprints()==read(out/"dispatch_freeze.json")["code_sha256"],"runtime drift")
    parent=read(root/"external_parent.json") if stage=="revised" else None
    rows={}
    for k in p["order"]:
        rows[k],snap=inspect(root,out,k,p,p["trials"],parent)
        if k!="adjudication":
            parent=snap
    ensure(len({r["session_hash"] for r in rows.values()})==len(rows),"non-independent sessions")
    write(out/"first_results.json",dict(complete=True,stage=stage,rows=rows))
    seal(archive,stage,"blind",out,dict(commit=read(out/"dispatch_freeze.json")["commit"],model=MODEL,effort=EFFORT,
         first_deliveries=len(rows),office_strict=sum(r["strict"] for r in rows.values()),
         mechanism=sum(r["mechanism"] for r in rows.values()),passed=sum(r["task"] for r in rows.values()),
         source_inventory_sha256=digest(root.parent/"inventory.json")))
    print("FIRST RESULTS",stage,[(k,r["strict"],r["mechanism"]) for k,r in rows.items()],flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=["prepare","run","finish"])
    parser.add_argument("stage",choices=STAGES)
    parser.add_argument("archive",type=Path)
    parser.add_argument("work",type=Path)
    args=parser.parse_args()
    {"prepare":prepare,"run":run,"finish":finish}[args.mode](args.archive.resolve(),args.stage,args.work.resolve())
