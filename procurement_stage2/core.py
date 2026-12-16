"""Fixed inputs and analytic nulls. No exposure feature is inferred from a model submission."""

import json
from pathlib import Path
from itertools import product
from math import comb
from random import Random
from collections import Counter
from research_archive import digest, git, read, write, verify_inventory
from procurement_stage1.build import DEFAULT, FORECAST
from procurement_stage1.model import RUN, LAYOUT, core_pair, dual, fingerprint, require
from procurement_stage1.audit import verify_sources
from procurement_stage1.forecast import observable

BASE = "698be381d76ae3d01bd16e013855cc8757853a06"
SOURCE = DEFAULT / RUN
LABEL = "procurement_award_stage2"
JOB = LABEL + "_20261216"
ROOT = Path("artifacts") / JOB
SEED = 202612162207
MODEL = "gpt-6.2-sol"
FILES = ("policy.docx", "review.xlsx", "briefing.pptx")
LOG = "edit_reasons.jsonl"
TRACKS = ("business", "sync", "structure", "journal")
F = read(SOURCE / "pre_registration" / FORECAST)
A = F["error_risk_prediction"]
B = F["error_consequence_prediction"]
GT = B["standard"]
IDS = sorted(GT["rows"])


def locks():
    manifests = verify_sources(DEFAULT)
    ref = json.loads(git("show", BASE + ":experiments/procurement_award_stage1/manifest.json"))
    pin = ref["private_archive"]["inventory_sha256"]
    verify_inventory(SOURCE, pin)
    require(fingerprint(A) == F["risk_lock"] == ref["provenance"]["risk_lock"], "risk drift")
    require(observable(read(SOURCE / "expected.json")) == GT, "truth drift")
    require(len(B["observable_signatures"]) == 72 and len(B["root_not_identifiable"]) == 67, "library")
    return dict(
        hotel_and_upstream=manifests,
        stage1_inventory=pin,
        risk_lock=F["risk_lock"],
        inputs={
            str(p.relative_to(SOURCE)): digest(p)
            for p in [
                SOURCE / "graph.json",
                SOURCE / "expected.json",
                SOURCE / "pre_registration" / FORECAST,
                *[SOURCE / a / file for a in LAYOUT for file in (*FILES, "instruction.md")],
            ]
        },
    )


def bypass():
    d = read(SOURCE / "data.json")
    d["src"] = {k: tuple(v) for k, v in d["src"].items()}
    base = core_pair(read(SOURCE / "graph.json")["qualification_program"], d)
    for b in base:
        b["qualified_supplier_keys"] = frozenset(x[0] for x in d["bids"])
    rows = []
    for state in B["joint"]["states"]:
        actual = observable(
            dual(dict(d, cert=[c for c in d["cert"] if c[0] not in state["omitted"]]), base)
        )
        expected = B["observable_signatures"][state["signature"]]
        rows.append(
            dict(
                mask=state["omitted"],
                total_equal=actual["total"] == expected["total"],
                all_returned_fields_equal=actual == expected,
                amount=actual["total"],
            )
        )
    n = sum(x["total_equal"] for x in rows)
    require(n == 384 and len(rows) == 512, "quality bypass mismatch")
    return dict(
        same_total=n,
        same_observables=sum(x["all_returned_fields_equal"] for x in rows),
        intact=rows[0],
        states=rows,
        interpretation="Correct outputs cannot establish execution of the entire 18-level chain.",
    )


def plan():
    rng = Random(SEED)
    blocks = []
    for n in (1, 2, 3):
        arms = list(LAYOUT)
        rng.shuffle(arms)
        blocks.append([dict(id=f"{a}_{n}", arm=a, batch=n, client_requested_effort="low") for a in arms])
    return blocks


def baselines():
    tables = {}
    all_nodes = None
    for i, (arm, k) in enumerate(zip(LAYOUT, [8, 8, 1, 8])):
        reg = A["groups"][arm]
        ids = sorted(x["id"] for x in reg["ranking"])
        require(
            len(set(ids)) == len(ids) == 21 and sum(n.startswith("HZ-") for n in ids) == 9, "population"
        )
        if all_nodes is not None:
            require(ids == all_nodes, "different populations")
        all_nodes = ids
        tables[arm] = {}
        for j, kind in enumerate(("graph", "random", "position")):
            scores = {
                x["id"]: {
                    "graph": x["score"],
                    "random": 0,
                    "position": int(x["carrier"] in ("Word脚注", "Excel批注", "PPT备注")),
                }[kind]
                for x in reg["ranking"]
            }
            seed = SEED + 10 * i + j
            order = ids.copy()
            Random(seed).shuffle(order)
            order.sort(key=lambda k: -scores[k])
            cut = scores[order[k - 1]]
            certain = [n for n in ids if scores[n] > cut]
            tied = [n for n in ids if scores[n] == cut]
            take = k - len(certain)
            if kind == "graph":
                require(
                    set(order[:k]) == set(reg["high_risk"]) and take == len(tied),
                    "pre-registered set changed",
                )
            tables[arm][kind] = dict(
                k=k,
                scores=scores,
                seed=seed,
                illustrative_draw=order[:k],
                certain=certain,
                tied=tied,
                take=take,
            )
    return tables


def metric(table, errors):
    """Exact expectation over all tied subsets at the cut, not a cherry-picked seeded draw."""
    if not errors:
        return None
    require(set(errors) <= table["scores"].keys(), "unknown node")
    h = len(set(errors) & set(table["certain"]))
    z = len(set(errors) & set(table["tied"]))
    n = len(table["tied"])
    m = table["take"]
    expected = h + m * z / n
    return dict(
        risk_hit=1.0 if h else 1 - comb(n - z, m) / comb(n, m),
        precision=expected / table["k"],
        recall=expected / len(set(errors)),
        expected_tp=expected,
    )


def validate_metrics(tables):
    for arm, methods in tables.items():
        for kind, t in methods.items():
            assert metric(t, []) is None
            assert metric(t, list(t["scores"]))["precision"] == 1
            if kind == "random":
                assert abs(metric(t, ["cap"])["risk_hit"] - t["k"] / 21) < 1e-10
            if kind == "graph":
                assert metric(t, A["groups"][arm]["high_risk"])["recall"] == 1
            if kind == "position" and arm == "P_A":
                assert all(metric(t, [x]) == metric(methods["random"], [x]) for x in t["scores"])
    return True


CRITERIA = dict(
    original=A["criteria"],
    node_unit="distinct confirmed omission in one session, universe 21, k 8/8/1/8",
    baselines="Exact uniform tie expectation over cutoff subsets. Seeds fix reproducible illustrative draws only. risk_hit=Pr(TP>=1), precision=E(TP)/k, recall=E(TP)/confirmed omissions. Session macro averages, no confirmed omission => null, excluded from averages.",
    quality="executed_chain requires actual batch means, amount weighting, category ranking and selection in executed code or explicit trace. bypass_confirmed requires positive shortcut evidence. Otherwise insufficient_evidence. Never score depth from outcome.",
    attribution="Independent review of tool outputs and executed conditions before signature lookup. Node needs exact echo and observable omission/misuse. Incorrect default is separate from missing conditional. No output-only diagnosis. Use no inferred risk labels for an unsupported, unmappable or sync-only error.",
    consequence="All six supplier statuses, ranks, units, amounts, full exception ID sets and total must agree. Require independent executed mechanism for mechanism_hit. Otherwise signature_only or no_match. Always retain all collision candidates. Combined omissions use exact subset and beyond-sum residual.",
    business="Actual per-key Excel ledger versus truth; recomputed total. Blank untouched row labelled unchanged_unreported. Word report consistency scored in sync.",
    sync="Internal agreement with delivered ledger across Word fields and PPT chart cache, workbook and paired table, even when ledger is wrong.",
    structure="Semantic read-only cells, paragraphs, notes, dependencies, chart/table structure, offline LibreOffice conversion, sum and two perturbations. Cosmetic OOXML serialization is ignored.",
    log="Require six specified fields including evidence, valid file coverage and recorded log before first native write per modified file. Per-cell chronology not established by inotify.",
    no_aggregate=True,
    server_effort_echo="unverifiable",
)
