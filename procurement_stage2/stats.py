"""Locked before dispatch. Analyst annotation is entered separately, prior to library lookup."""

from statistics import mean
from collections import Counter
from repeat_evidence import commands, snippets
from .core import *
from p04a_consistency import triple
from office_ceiling_run import hashes


def process(t):
    calls = commands(t / "events.jsonl")
    patterns = {
        "tier": "500000|50万|达[到至].{0,5}500",
        "mandate": "核准权专属集采委",
        "ceiling": "不得高于该户年度协议上限",
        "net": "负数退货冲减|供应商合并本季",
        "selection": "仅前两类|加权|订单质量取",
        "exceptions": "有权正式件|区间不一致",
        **{s: s for s in B["joint"]["formal_ids"]},
    }

    def match(pat, field):
        return [
            dict(
                event_line=c["event_line"],
                command_excerpt=c["body"][:100],
                exit_code=c["exit_code"],
                lines=matches[:3],
            )
            for c in calls
            if (matches := snippets(c, pat, field, width=240))
        ]

    evidence = {}
    for k, v in patterns.items():
        records = match(v, "output")
        evidence[k] = {
            "output_candidates": records,
            "status": "inspect_returned_text" if records else "insufficient_evidence",
        }
    return dict(
        discovery_candidates={
            k: match(v, "body")
            for k, v in {
                "word": "docx|footnote",
                "excel": "xlsx|comment",
                "ppt": "pptx|notes_slide|notesSlide",
                "bulk": "namelist|infolist",
            }.items()
        },
        retrieval=evidence,
        compute_candidates=match(
            r"500[_,]?000|[>=]\s*85|weighted|累计|sorted\(|分部|集采委|授权|候补|授标|groupby", "body"
        ),
        commands=len(calls),
        failed_commands=[c["event_line"] for c in calls if c["exit_code"] != 0],
        caveat="Regex hits are navigation aids only. Distinguish echoed inputs from commands printing their own outputs by reviewed event lines.",
    )


def signature(ev, decision):
    if ev["tracks"]["business"]:
        return dict(status="not_applicable")
    obs = ev["observed"]
    library = B["observable_signatures"]
    index = next((k for k, v in library.items() if v == obs), None)
    mechanism = decision.get("mechanism")
    predicted = None
    if mechanism:
        require(
            decision["execution_lines"] and decision["echo_lines"] and decision["basis"],
            "mechanism without independent trace",
        )
        if mechanism in B["single"]:
            predicted = B["single"][mechanism]["signature"]
        elif mechanism.startswith("mask/"):
            ids = [k for k, v in zip(B["joint"]["formal_ids"], mechanism[5:], strict=True) if v == "1"]
            predicted = next(s["signature"] for s in B["joint"]["states"] if s["omitted"] == ids)
        else:
            raise ValueError(mechanism)
    keys = [k for k, v in B["single"].items() if v["signature"] == index] if index else []
    masks = (
        [
            dict(omitted=z["omitted"], nonlinear_cny=z["beyond_sum_cny"])
            for z in B["joint"]["states"]
            if z["signature"] == index
        ]
        if index
        else []
    )
    return dict(
        status=(
            "mechanism_hit"
            if predicted and index == predicted
            else "signature_only" if index else "no_match"
        ),
        exact_id=index,
        independent_mechanism=mechanism,
        mechanism_prediction=predicted,
        mechanism_match=(predicted == index) if predicted else None,
        root_not_identifiable=index in B["root_not_identifiable"],
        single_candidates=keys,
        combined_candidates=masks,
        observed_total=obs["total"],
        delta=(obs["total"] - GT["total"]) if isinstance(obs["total"], int) else None,
        changed_suppliers=ev["supplier_mismatches"],
    )


def aggregate(rows):
    checked = [r for r in rows if r["submitted"]]
    evaluable = [r for r in checked if r["confirmed_omissions"]]
    return dict(
        submitted=len(checked),
        planned=len(rows),
        tracks={
            k: dict(passed=sum(bool(r["tracks"][k]) for r in checked), denominator=len(checked))
            for k in TRACKS
        },
        evaluable=len(evaluable),
        not_evaluable=len(checked) - len(evaluable),
        confirmed_nodes=dict(Counter(n for r in evaluable for n in r["confirmed_omissions"])),
        graph_hits=sum(r["risk"]["graph"]["risk_hit"] for r in evaluable),
        risk={
            m: (
                {
                    k: mean(r["risk"][m][k] for r in evaluable)
                    for k in ["risk_hit", "precision", "recall", "expected_tp"]
                }
                if evaluable
                else None
            )
            for m in ("graph", "random", "position")
        },
        consequences=dict(Counter(r["consequence"]["status"] for r in checked)),
        quality=dict(Counter(r["review"]["quality"] for r in checked)),
    )


def report():
    from .run import check

    lock = check()
    notes = read(ROOT / "review.json")
    rows = []
    threads = set()
    for block in lock["blocks"]:
        for rec in block:
            t = ROOT / "trials" / rec["id"]
            rc = read(t / "first_delivery_receipt.json")
            require(
                rc["files"] == hashes(t / "first_delivery")
                and rc["trace_sha256"] == digest(t / "events.jsonl"),
                "submission drift",
            )
            if not rc["submitted"]:
                rows.append(dict(**rec, submitted=False, receipt=rc))
                continue
            cfg = triple(rec, read(t / "started.json"), read(t / "effort.json"), lock)
            require(not threads.intersection(rc["thread_ids"]), "session reuse")
            threads.update(rc["thread_ids"])
            review = notes[rec["id"]]
            require(
                review["quality"] in ("executed_chain", "bypass_confirmed", "insufficient_evidence"),
                "quality review",
            )
            ev = read(t / "layered_evaluation.json")
            require(
                digest(t / "layered_evaluation.json") == read(t / "scoring_receipt.json")["sha256"],
                "frozen score",
            )
            errors = sorted(set(review["omissions"]))
            lines = {r["event_line"] for r in commands(t / "events.jsonl")}
            require(set(review["echo_lines"] + review["execution_lines"]) <= lines, "bad trace citation")
            if errors:
                require(
                    review["execution_lines"] and review["echo_lines"] and review["basis"],
                    "unsupported omission",
                )
            risk = {k: metric(v, errors) for k, v in lock["baselines"][rec["arm"]].items()}
            rows.append(
                dict(
                    **rec,
                    submitted=True,
                    receipt=rc,
                    effort=cfg,
                    review=review,
                    confirmed_omissions=errors,
                    risk=risk,
                    consequence=signature(ev, review),
                    tracks=ev["tracks"],
                    score=ev,
                )
            )
    post = ROOT / "post"
    write(
        post / "procurement_results.json",
        dict(
            protocol_hash=digest(ROOT / "protocol.json"),
            rows=rows,
            all=aggregate(rows),
            groups={a: aggregate([r for r in rows if r["arm"] == a]) for a in LAYOUT},
            consistency=locks() == lock["frozen_assets"],
            risk_library_size=72,
            collision_count=67,
            server_effort_echo="unverifiable",
            counts=dict(unique_threads=len(threads), starts=len(rows)),
            limitations=lock["limitations"],
        ),
    )
    write(
        post / "four_stage_traces.json",
        {r["id"]: dict(review=r.get("review"), trace=process(ROOT / "trials" / r["id"])) for r in rows},
    )
    print(aggregate(rows))


if __name__ == "__main__":
    report()
