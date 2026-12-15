"""Preregister, build, and independently validate the three scope treatments."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import sqlite3

from docx import Document
from openpyxl import load_workbook
from pptx import Presentation

from chart_scope_factorial import chart_readback, controls, counts
from multifile_reconstruction.reasoning_graph_mvp.logic_first import hotel_office as native
from multifile_reconstruction.reasoning_graph_mvp.logic_first.chart_applicability import (
    CANDIDATES, CUTOFF, FIELDS, REQUIRED, active_set, parse_window, records, resolve, shortcut_audit, witness_worlds,
)
from multifile_reconstruction.reasoning_graph_mvp.logic_first.controlled_office import build_applicability_case
from multifile_reconstruction.reasoning_graph_mvp.logic_first.controlled_program import generate
from multifile_reconstruction.reasoning_graph_mvp.logic_first.controlled_graph import GraphConfig
from multifile_reconstruction.reasoning_graph_mvp.logic_first.test_controlled_program import frozen_inventory
from multifile_reconstruction.reasoning_graph_mvp.logic_first.unified_program import compile_objects, revisions
from multifile_reconstruction.reasoning_graph_mvp.logic_first.unified_office import choose_layout
from research_archive import digest, git, read, write

SEED = 891301
VERSIONS = "ABC"
FILES = tuple(native.BUSINESS_FILES.values())
SOURCES = (
    "chart_applicability_study.py", "chart_applicability_run.py",
    "multifile_reconstruction/reasoning_graph_mvp/logic_first/chart_applicability.py",
    "multifile_reconstruction/reasoning_graph_mvp/logic_first/controlled_office.py",
    "multifile_reconstruction/reasoning_graph_mvp/logic_first/hotel_office.py",
    "chart_scope_factorial.py", "chart_scope_factorial_run.py",
)


def frozen_graph():
    observations, _, inventory = frozen_inventory()
    base, schemas = compile_objects(observations)
    config = GraphConfig(10, 11, 2, 2, 1, exact_branch_depth=True, seed=23)
    graph, _, _, proof = generate(base, schemas, inventory, 4, config)
    return graph, proof["metrics"]


def preregister(root):
    graph, metrics = frozen_graph()
    rng = Random(SEED)
    ids = rng.sample(range(1000, 9999), 30)
    cases = [dict(seed=SEED+17*i, group=i+1, ids=dict(zip(VERSIONS, [f"case-{n}" for n in ids[i*3:i*3+3]])))
             for i in range(10)]
    order = [trial for case in cases for trial in case["ids"].values()]
    rng.shuffle(order)
    protocol = {
        "base_commit": git("rev-parse", "HEAD"), "graph": metrics, "graph_source": "fixed controlled service-case program",
        "groups": cases, "order": order, "variants": {"A": "direct register", "B": "approval chain", "C": "similar candidates"},
        "candidate_charts": CANDIDATES, "required_charts": REQUIRED, "affected_objects": CUTOFF,
        "candidate_selection": "first generated revision changing exactly two roster members with a readable matching layout",
        "runtime": {"model": "gpt-6.2-sol", "effort": "medium", "workers": 30, "first_submission_only": True},
        "comparisons": ["A/B scope selection bundle", "B/C identifier similarity under the same precedence logic"],
        "expand_only_if": (
            "At least two distinct paired groups show a verifiable additional scope failure on the harder arm, "
            "matched to the same prespecified approval, source or identifier decision. Accept after human evidence audit. "
            "Otherwise hold sample size and report the observed mechanism counts. Infrastructure failures do not count."
        ),
        "score_metrics": ["Excel business values", "scope error", "sync error", "protected edit", "structure side effect"],
        "baseline_30": "historical claims not yet verified",
        "model_scope_prompt": "ordinary business task and common edit-reason log only",
        "mechanism_evidence": "post-submission extraction from native values and optional locations/reasons in the common edit log",
    }
    root.mkdir(parents=True, exist_ok=True)
    if (root/"protocol.json").exists():
        assert read(root/"protocol.json") == protocol
        assert read(root/"common_graph.json") == graph
    else:
        write(root/"protocol.json", protocol)
        write(root/"common_graph.json", graph)
    return graph, protocol


def read_office(directory):
    workbook = load_workbook(directory/"review.xlsx", read_only=True)
    evidence = {"excel": {}, "word": {}, "ppt": {}}
    try:
        for sheet in workbook:
            for label, value in sheet.iter_rows(min_col=1, max_col=2, values_only=True):
                if isinstance(label, str) and label.startswith(FIELDS["excel"]):
                    period, basis, minimum = value.split(" / ")
                    key = label.removeprefix(FIELDS["excel"])
                    assert key not in evidence["excel"]
                    evidence["excel"][key] = (period, basis, int(minimum))
    finally:
        workbook.close()
    for paragraph in Document(directory/"policy.docx").paragraphs:
        title, sep, value = paragraph.text.partition(native.TEXT_SEPARATOR)
        if title == "发布复核事项":
            evidence["window"] = parse_window(value)
        elif title.startswith(FIELDS["word"]):
            key = title.removeprefix(FIELDS["word"])
            assert sep and key not in evidence["word"]
            evidence["word"][key] = tuple(value.split(" / "))
    deck = Presentation(directory/"briefing.pptx")
    for slide in deck.slides:
        for shape in slide.shapes:
            if not shape.has_text_frame:
                continue
            label, sep, value = shape.text.partition(native.TEXT_SEPARATOR)
            if not label.startswith(FIELDS["ppt"]):
                continue
            key = label.removeprefix(FIELDS["ppt"])
            vals = value.split(" / ")
            assert sep and key not in evidence["ppt"] and len(vals) in (2, 3)
            evidence["ppt"][key] = tuple(vals) if len(vals) == 3 else (vals[0], None, None)
    assert [len(evidence[key]) for key in ("excel", "word", "ppt")] == [36, 48, 12]
    assert all(len(row) == 5 for row in evidence["word"].values())
    return evidence


def sql_scope(evidence, version, affected):
    period, basis = evidence["window"]
    with sqlite3.connect(":memory:") as db:
        db.executescript("""
            CREATE TABLE view (chart text PRIMARY KEY, docket text UNIQUE, p text, b text);
            CREATE TABLE record (id text PRIMARY KEY, docket text, version text, ts text, status text, ref text);
            CREATE TABLE receipt (key text PRIMARY KEY, p text, b text, threshold int);
        """)
        for table, key, sql in (
            ("view", "ppt", "(?,?,?,?)"), ("record", "word", "(?,?,?,?,?,?)"), ("receipt", "excel", "(?,?,?,?)")
        ):
            db.executemany(f"INSERT INTO {table} VALUES {sql}", [(k, *v) for k, v in evidence[key].items()])
        if version == "A":
            result = db.execute("SELECT chart FROM view WHERE p=? AND b=?", (period, basis))
        else:
            result = db.execute("""
                SELECT v.chart
                FROM view v JOIN record r ON v.docket=r.docket AND r.status='签批'
                JOIN receipt t ON t.key=r.ref
                WHERE t.p=? AND t.b=? AND t.threshold<=?
                AND NOT EXISTS (
                  SELECT 1 FROM record z WHERE z.docket=r.docket AND z.ts>r.ts
                  AND (z.status='签批' OR (z.status='撤签' AND z.ref=r.version))
                )
            """, (period, basis, affected))
        return {row[0] for row in result}


def accepted_selection(graph, seed):
    for selection in revisions(graph, seed):
        roster = graph["targets"][0]
        if len(selection[0][roster] ^ selection[1][roster]) != CUTOFF:
            continue
        try:
            placement, minimum = choose_layout(graph, selection[1], selection[2])
        except ValueError:
            continue
        return selection, placement, minimum
    raise ValueError("No eligible revision")


def selection_receipt(graph, selection, placement, minimum):
    old, new, event, _ = selection
    sources = {source: {"before": old[source], "after": new[source]} for source in graph["objects"]}
    return {"source_sha256": sha256(json.dumps(sources, ensure_ascii=False, sort_keys=True).encode()).hexdigest(),
            "event": event, "source_layout": placement, "minimum_files": minimum}


def build_group(root, graph, case):
    seed, group = case["seed"], case["group"]
    selection, placement, minimum = accepted_selection(graph, seed)
    assert selection_receipt(graph, selection, placement, minimum) == read(root/"base_plan.json")[str(group)]
    old, new, event, _ = selection
    roster = graph["targets"][0]
    group_summary = {}
    proof_layout = None
    for version, uid in case["ids"].items():
        target = root/"tasks"/uid
        data, wanted = records(seed, version)
        calculated = resolve(data, version, CUTOFF)
        expected_scope = {view for view, reason in wanted.items() if reason == "apply"}
        assert active_set(calculated) == expected_scope and len(expected_scope) == REQUIRED
        native_manifest = build_applicability_case(target, graph, seed, selection, placement, minimum, data, version, calculated)
        public, private = target/"public", target/"private"
        original = read_office(public)
        assert original == data
        actual = resolve(original, version, CUTOFF)
        assert active_set(actual) == sql_scope(original, version, CUTOFF) == expected_scope
        assert {key: answer["reason"] for key, answer in actual.items()} == wanted
        alternatives = witness_worlds(original, version, CUTOFF)
        for filename, witness in alternatives.items():
            key = native.FORMAT_NAMES[filename]
            changed = {**original, key: witness["masked_values"]}
            assert sql_scope(changed, version, CUTOFF) == set(witness["alternative"])
        audit = shortcut_audit(original, actual, version, CUTOFF)
        oracle = read(private/"oracle.json")
        input_charts, reference_charts = [chart_readback(path, oracle) for path in (public, private/"reference")]
        before = {entity: int(entity in old[roster]) for entity in graph["entities"]}
        after = {entity: int(entity in new[roster]) for entity in graph["entities"]}
        charts = {}
        for chart, verdict in actual.items():
            target_values = after if verdict["update"] else before
            assert len(input_charts[chart]) == len(reference_charts[chart]) == 3
            assert all(values == before for values in input_charts[chart].values())
            assert all(values == target_values for values in reference_charts[chart].values())
            charts[chart] = {"before": before, "expected": target_values, "required": verdict["update"],
                             "approval_evidence": verdict}
        structure = [(r["file"], r.get("chart"), r["node_id"].split(".")[0], r["location"])
                     for r in oracle["bindings"]]
        if proof_layout is None:
            proof_layout = structure
        else:
            assert structure == proof_layout
        audit["blocked_audits"] = alternatives
        audit["no_scope_table_in_answer_prompt"] = all(docket not in (public/"instruction.md").read_text()
                                                      for docket, _, _ in original["ppt"].values())
        audit["native_candidate_values_equal"] = True
        audit["neutral_chart_registry"] = version == "A" or all(p is None and b is None for _, p, b in original["ppt"].values())
        assert audit["no_scope_table_in_answer_prompt"] and audit["neutral_chart_registry"]
        write(private/"shortcut_audit.json", audit)
        fault_report = controls(target, oracle, charts, old[roster], new[roster])
        manifest = {"passed": True, "case": uid, "group": group, "version": version, "base": group, "variant": version,
                    "seed": seed,
                    **counts(graph), "minimum_depth": native_manifest["minimum_depth"], "minimum_files": minimum,
                    "candidate_charts": CANDIDATES, "required_charts": REQUIRED, "graphs_updated_points": CUTOFF*REQUIRED,
                    "charts": charts, "required": sorted(expected_scope), "fault_controls": fault_report, "event": event,
                    "public_sha256": {filename: digest(public/filename) for filename in (*FILES, "instruction.md")},
                    "oracle_sha256": digest(private/"oracle.json"),
                    "graph_sha256": digest(private/"graph.json"), "truth_sha256": digest(private/"truth.json"),
                    "shortcut_audit_sha256": digest(private/"shortcut_audit.json")}
        write(private/"difficulty_manifest.json", manifest)
        group_summary[uid] = {k: v for k, v in manifest.items() if k != "charts"}
    assert len({(m["graph_sha256"], m["truth_sha256"], tuple(m["required"]), m["public_sha256"]["instruction.md"])
                for m in group_summary.values()}) == 1
    write(root/"groups"/f"{group:02}.json", group_summary)
    print("ACCEPTED",group,list(group_summary),flush=True)
    return group_summary


def construct(root, phase):
    graph, protocol = preregister(root)
    base_receipts = {str(case["group"]): selection_receipt(graph, *accepted_selection(graph, case["seed"]))
                     for case in protocol["groups"]}
    if (root/"base_plan.json").exists():
        assert read(root/"base_plan.json") == base_receipts
    else:
        write(root/"base_plan.json", base_receipts)
    sources = {p: digest(Path(p)) for p in SOURCES}
    if phase == "pilot":
        build_group(root, graph, protocol["groups"][0])
        write(root/"pilot_acceptance.json", {"pass": True, "group":1, "source_hashes":sources})
        return
    assert read(root/"pilot_acceptance.json")["pass"]
    groups = [read(root/"groups/01.json")]
    with ProcessPoolExecutor(max_workers=4) as pool:
        jobs = [pool.submit(build_group, root, graph, case) for case in protocol["groups"][1:]]
        groups.extend(job.result() for job in jobs)
    combined = {key: line for group in groups for key, line in group.items()}
    assert len(combined) == 30
    assert len({str(v["event"]) for v in combined.values()}) >= 9
    assert len({v["truth_sha256"] for v in combined.values()}) == 10
    assert len({v["graph_sha256"] for v in combined.values()}) == 1
    write(root/"frozen.json", {"source_hashes": sources, "cases": combined, "order": protocol["order"],
                                "protocol_sha256": digest(root/"protocol.json"),
                                "base_plan_sha256": digest(root/"base_plan.json")})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("phase", choices=("pilot","remaining"))
    cli.add_argument("root", type=Path)
    args = cli.parse_args()
    construct(args.root.resolve(), args.phase)
