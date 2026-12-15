from copy import deepcopy
from pathlib import Path

from office_borrow_audit import tie_audit
from office_selective_logic import SEED, BASELINE, blocked_text, dual, engine, plan, states, witnesses
from office_selective_review import parse_report
from office_selective_run import WriteMonitor


def test_conflict_acceptance_and_counterfactuals():
    assert tie_audit()["identifier_invariant"]
    a,b,_,_=plan(SEED)
    py,sql=dual(a)
    assert engine.chosen(py)==engine.chosen(sql)==engine.chosen(dual(b)[0])
    assert len(engine.chosen(py))==4
    holds={k:r for k,r in py.items() if r["action"]=="hold"}
    assert len(holds)==2
    w=witnesses(a,py)
    for key in ("review","withdrawal","period","basis","threshold","signature_time","approval"):
        assert w[key]["original"]!=w[key]["alternative"]
    auth=deepcopy(a)
    auth["time_lanes"]=["LX-7316"]
    assert engine.chosen(dual(auth)[0])!=engine.chosen(py)


def test_semantic_hold_reporting():
    text="V102暂停，缺终局授权，LR-73获准则更新，LR-11获准则保留"
    want={"V102":{"LR-11":"保留","LR-73":"更新"}}
    assert parse_report(text,want)["branches_correct"]
    assert not parse_report(text.replace("更新","保留"),want)["branches_correct"]
    assert not parse_report(text+"；"+text,want)["branches_correct"]
    assert not parse_report("无",want)["branches_correct"]
    assert not parse_report(text.replace("终局授权","附件"),want)["branches_correct"]


def test_partial_reauthorization_is_not_full_rollback():
    _,b,budgets,cap=plan(SEED)
    series=[dict(op="reserve",id="book",approved=True),dict(op="release",id="old",approved=True,cap=99),
            dict(op="withdraw",id="cancel",approved=True,target="old"),dict(op="release",id="new",approved=True,cap=cap)]
    start,locked,after,withdraw,again=states(b,budgets,series)
    assert start!=withdraw==locked
    assert all(d["mandate"]==BASELINE for d in withdraw.values())
    assert sum(d["mandate"]=="old" for d in after.values())==4
    assert sum(d["mandate"]=="new" for d in again.values())==2
    assert all(d["mandate"]!="old" for d in again.values())
    alt=deepcopy(series[:3])
    alt[-1]["approved"]=False
    assert states(b,budgets,alt)[-1]==after


def test_file_order_observer_does_not_assume_cell_timings(tmp_path):
    work=tmp_path/"work"
    work.mkdir()
    with WriteMonitor(work) as watcher:
        (work/"review.xlsx").write_text("1")
        (work/"edit_reasons.jsonl").write_text("{}")
        (work/"policy.docx").write_text("2")
    assert watcher.summary()["log_before_first_write"]=={"review.xlsx":False,"policy.docx":True}
