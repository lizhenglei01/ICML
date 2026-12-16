"""Freeze paired endpoints and trace requirements before worker dispatch."""

from repeat_evidence import commands, snippets
from office_ceiling_run import hashes
from p04a_consistency import triple
from .design import ROOT, ARMS, old, digest, read, write, require

PATTERNS = {
    "discovery": (
        "body",
        dict(word="policy|docx", excel="review|openpyxl", slides="pptx|notesSlide"),
    ),
    "retrieval": (
        "output",
        dict(
            quality="品类成绩为|订单金额加权",
            approval="正式件有效|常规授权仅认",
            limit="500000元|累计采购净额达到",
            batch="delivery_batches-11",
            order="purchase_orders-01",
            supplier="suppliers-06",
            cert1="HZ-84964",
            cert2="HZ-33614",
            request="SQ-5297",
        ),
    ),
    "coding": (
        "body",
        dict(
            aggregate=r"groupby|mean\(|average\(|sum\(|品类|加权|category|cat_score",
            prune="缺证|超界|exclude|eligible|skip|valid|continue",
        ),
    ),
    "execution": (
        "body",
        dict(
            write=r"save\(|writestr|replace\(|write_bytes|write_text|edit_reasons|\.py\b"
        ),
    ),
}


def evidence(t):
    calls = commands(t / "events.jsonl")
    out = {}
    for stage, (field, patterns) in PATTERNS.items():
        out[stage] = {}
        for key, pattern in patterns.items():
            hits = [
                dict(
                    event_line=c["event_line"],
                    exit_code=c["exit_code"],
                    command=c["body"][:140],
                    lines=matches[:4],
                )
                for c in calls
                if (matches := snippets(c, pattern, field, width=220))
            ]
            out[stage][key] = hits or "insufficient_evidence"
    return out


def summarize(lock):
    truth = read(ROOT / "gate/pair.json")["arms"]
    rows = []
    pairs = []
    for block in lock["blocks"]:
        matched = {}
        for rec in block:
            t = ROOT / "trials" / rec["id"]
            receipt = read(t / "first_delivery_receipt.json")
            require(
                receipt["files"] == hashes(t / "first_delivery")
                and receipt["trace_sha256"] == digest(t / "events.jsonl"),
                "first changed",
            )
            x = dict(**rec, receipt=receipt)
            if receipt["submitted"]:
                x["configuration"] = triple(
                    rec, read(t / "started.json"), read(t / "effort.json"), lock
                )
                require(
                    read(t / "scoring_receipt.json")["sha256"]
                    == digest(t / "layered_evaluation.json"),
                    "score changed",
                )
                ev = read(t / "layered_evaluation.json")
                match = [
                    k
                    for k, v in truth[rec["arm"]]["expectations"].items()
                    if v == ev["observed"]
                ]
                x.update(evaluation=ev, tracks=ev["tracks"], output_matches_only=match)
                matched[rec["arm"]] = ev
            rows.append(x)
        tests = {}
        if len(matched) == 2:
            for key in ["suppliers-02", "suppliers-03", "suppliers-06"]:
                tests[key] = all(
                    ev["observed"]["rows"].get(key) == ev["expected"]["rows"][key]
                    for ev in matched.values()
                )
            tests["amounts"] = all(
                ev["observed"]["total"] == ev["expected"]["total"]
                for ev in matched.values()
            )
        pair_ok = {
            k: (
                all(ev["tracks"][k] for ev in matched.values())
                if len(matched) == 2
                else None
            )
            for k in old.TRACKS
        }
        pairs.append(
            dict(
                batch=block[0]["batch"],
                tests=tests,
                paired_tracks=pair_ok,
                paired_business_and_sync=pair_ok["business"] and pair_ok["sync"],
            )
        )
    tids = [tid for row in rows for tid in row["receipt"]["thread_ids"]]
    require(len(tids) == len(set(tids)), "thread reused")

    def rates(rr):
        valid = [x for x in rr if "tracks" in x]
        return dict(
            scheduled=len(rr),
            submitted=len(valid),
            passed={k: sum(x["tracks"][k] for x in valid) for k in old.TRACKS},
        )

    return dict(
        rows=rows,
        pairs=pairs,
        sessions=len(tids),
        groups={a: rates([x for x in rows if x["arm"] == a]) for a in ARMS},
        total=rates(rows),
        protocol_sha256=digest(ROOT / "protocol.json"),
        server_effort_echo="unverifiable",
    )
