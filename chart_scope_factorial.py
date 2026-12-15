"""Construct the paired prompt-by-chart-load experiment without exposing the Oracle."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from random import Random
import re
import shutil
from zipfile import ZipFile

from docx import Document
from lxml import etree
from openpyxl import load_workbook
from pptx import Presentation

from multifile_reconstruction.reasoning_graph_mvp.logic_first import hotel_office as native
from multifile_reconstruction.reasoning_graph_mvp.logic_first import program_office
from multifile_reconstruction.reasoning_graph_mvp.logic_first.controlled_office import GraphConfig
from multifile_reconstruction.reasoning_graph_mvp.logic_first.controlled_program import generate
from multifile_reconstruction.reasoning_graph_mvp.logic_first.program_graph import evaluate
from multifile_reconstruction.reasoning_graph_mvp.logic_first.program_reference import reference
from multifile_reconstruction.reasoning_graph_mvp.logic_first.unified_office import choose_layout, surfaces
from multifile_reconstruction.reasoning_graph_mvp.logic_first.unified_program import compile_objects, revisions
from research_archive import digest, read, write

SEED = 20261215
HINT = "请同步受本次更正影响的工作簿记录、Word 结论与汇总、PowerPoint 原生图表及配套表。"
PERIOD = ("P-517", "P-294")
SOURCE = ("S-364", "S-782")
TITLE = "发布视图 "
PERIOD_LABEL = "发布期间登记 "
SOURCE_LABEL = "数据来源登记 "
NATIVE_FILES = tuple(native.BUSINESS_FILES.values())
SOURCE_GRAPHS = (
    "automatic_business_difficulty_20261129/generation/hotel/block01",
    "automatic_business_difficulty_20261129/generation/inventory/block01",
    "automatic_business_difficulty_20261129/generation/logistics/block02",
    "automatic_business_difficulty_20261129/generation/procurement/guided02",
    "automatic_business_difficulty_20261129/generation/finance/block01",
    "automatic_business_policy_pair_20261127",
    "source_attribution_ab_v1/builds/hotel_refunds",
    "source_attribution_ab_v1/builds/inventory_returns",
    "source_attribution_ab_v1/builds/logistics_claims",
)


def graph_for(library, index):
    if index < len(SOURCE_GRAPHS):
        path = library / SOURCE_GRAPHS[index] / "case"
        if index == 5:
            path /= "definitions"
        path = path / "private/graph.json"
        return read(path), {"path": str(path), "sha256": digest(path)}
    from multifile_reconstruction.reasoning_graph_mvp.logic_first.test_controlled_program import frozen_inventory

    observations, _, inventory = frozen_inventory()
    base, schemas = compile_objects(observations)
    config = GraphConfig(10, 11, 2, 2, 1, exact_branch_depth=True, seed=23)
    graph, _, _, proof = generate(base, schemas, inventory, 4, config)
    return graph, {"repository_fixture": "test_controlled_program.frozen_inventory", "structure": proof["metrics"]}


def counts(graph):
    depths = {source: 0 for source in graph["objects"]}
    for rule in graph["productions"]:
        depths[rule["output"]] = 1 + max(depths[source] for source in rule["inputs"])
    return {"computed_nodes": len(graph["productions"]), "source_nodes": len(graph["objects"]),
            "graph_depth": max(depths[target] for target in graph["targets"])}


def registries(all_ids, index, load):
    order = list(all_ids)
    Random(SEED + index).shuffle(order)
    return ({name: PERIOD[0 if name in order[:10] else 1] for name in all_ids},
            {name: SOURCE[0 if name in {*order[:load], order[10]} else 1] for name in all_ids})


def amend_prompt(original, with_hint):
    amendment, _ = original.split("\n\n-", 1)
    lines = [amendment, "按获批更正复核本期结果，交付与业务留存口径一致的完整材料。",
             "保留仍然正确的内容、现有公式及版式。提交三份原生文件并沿用原文件名。"]
    if with_hint:
        lines.append(HINT)
    return "\n\n".join(lines) + "\n"


def render(placement, periods, sources, targets, graph, old, new, event):
    rows, before, after, original, cells, policies, event_key = surfaces(graph, old, new, event, placement)
    rows = [row for row in rows if not row.get("chart")]

    def add(key, file, role, title, prior, revised, **options):
        rows.append({"node_id": key, "file": file, "role": role, "label": title, **options})
        before[key], after[key] = prior, revised

    rule = (f"本次更正的生效期间登记为 {PERIOD[0]}，获批数据来源登记为 {SOURCE[0]}。"
            "发布视图须同时符合两项登记，才承接本次更正。其余视图为独立发布记录。"
            "以视图代号对应工作簿的发布期间登记和本文件的数据来源登记。"
            "名单按对象名称的 Unicode 顺序，用英文逗号加空格分隔。")
    policies["policy.scope_factorial"] = rule
    add("policy.scope_factorial", "word", "policy", "更正适用口径", rule, rule)
    roster = graph["targets"][0]
    for chart_id, period in periods.items():
        source = sources[chart_id]
        add(f"registration.period.{chart_id}", "excel", "evidence", PERIOD_LABEL + chart_id, period, period)
        add(f"registration.source.{chart_id}", "word", "policy", SOURCE_LABEL + chart_id, source, source)
        chart = TITLE + chart_id
        for i, entity in enumerate(graph["entities"]):
            prior = entity in old[roster]
            revised = entity in (new[roster] if chart_id in targets else old[roster])
            add(f"view.{chart_id}.{i}", "ppt", "output", f"{chart} {entity}", prior, revised,
                chart=chart, category=entity, series="发布状态（1＝列入，0＝未列入）", additional_review_view=True)
    return rows, before, after, amend_prompt(original, False), cells, policies, event_key


def read_registries(directory):
    workbook = load_workbook(directory / native.BUSINESS_FILES["excel"], read_only=True)
    try:
        periods = {label.removeprefix(PERIOD_LABEL): value for sheet in workbook
                   for label, value in sheet.iter_rows(min_col=1, max_col=2, values_only=True)
                   if isinstance(label, str) and label.startswith(PERIOD_LABEL)}
    finally:
        workbook.close()
    document = Document(directory / native.BUSINESS_FILES["word"])
    sources = {}
    rule = None
    for paragraph in document.paragraphs:
        label, _, value = paragraph.text.partition(native.TEXT_SEPARATOR)
        if label.startswith(SOURCE_LABEL):
            sources[label.removeprefix(SOURCE_LABEL)] = value
        elif label == "更正适用口径":
            rule = value
    declared = re.search(r"生效期间登记为 (P-\d+)，获批数据来源登记为 (S-\d+)", rule or "")
    assert declared and all(len(registry) == 12 for registry in (periods, sources))
    return periods, sources, declared.groups()


def correct_scope(periods, sources, active):
    assert periods.keys() == sources.keys()
    return {key for key in periods if (periods[key], sources[key]) == active}


def masked_worlds(periods, sources, active):
    scope = correct_scope(periods, sources, active)
    witness = next(iter(sorted(scope)))
    worlds = {}
    for mask, original, protected in (
        ("period", periods, [k for k in sources if sources[k] == active[1] and k not in scope]),
        ("source", sources, [k for k in periods if periods[k] == active[0] and k not in scope]),
    ):
        swap = sorted(protected)[0]
        hidden = dict(original)
        hidden[witness], hidden[swap] = original[swap], original[witness]
        alternative = correct_scope(hidden if mask == "period" else periods,
                                    hidden if mask == "source" else sources, active)
        assert alternative == (scope - {witness}) | {swap}
        worlds[mask] = {"masked_registry_alternative": hidden, "original_scope": sorted(scope),
                        "alternative_scope": sorted(alternative), "swap": [witness, swap]}
    return worlds


def chart_readback(directory, oracle):
    result = {}
    rows = [row for row in oracle["bindings"] if row.get("chart", "").startswith(TITLE)]
    observations = native.read_observations(directory, rows)
    for row in observations:
        chart_id = row["chart"].removeprefix(TITLE)
        kind = row["location"]["kind"]
        values = result.setdefault(chart_id, {}).setdefault(kind, {})
        assert row["category"] not in values
        values[row["category"]] = int(row["value"])
    deck = Presentation(directory / native.BUSINESS_FILES["ppt"])
    assert sum(shape.has_chart for slide in deck.slides for shape in slide.shapes) == len(result) == 12
    return result


def controls(package, oracle, by_chart, roster_before, roster_after):
    results = {}
    reference_dir = package / "private/reference"
    for label, edited, prior, revised in (
        ("one_required_chart_stale", True, roster_after, roster_before),
        ("one_protected_chart_modified", False, roster_before, roster_after),
    ):
        chart_id = next(key for key, data in by_chart.items() if data["required"] == edited)
        relevant = [row for row in oracle["bindings"] if row.get("chart") == TITLE + chart_id]
        old = {row["node_id"]: row["category"] in prior for row in relevant}
        new = {row["node_id"]: row["category"] in revised for row in relevant}
        path = package / "private/controls" / label
        native.patch_reference(reference_dir, path, relevant, old, new, files=native.BUSINESS_FILES)
        grade = native.grade(path, oracle)
        allowed = {key for row in relevant for key in (*native.structural_key(path, row), row["evidence_id"])}
        failed = {check["object"] for check in grade["checks"] if not check["pass"]}
        assert not grade["pass"] and failed and failed <= allowed, (chart_id, failed - allowed)
        for kind in ("chart_cache", "chart_workbook", "table"):
            assert any(row["evidence_id"] in failed for row in relevant if row["location"]["kind"] == kind)
        results[label] = {"chart": chart_id, "detected_objects": sorted(failed)}
    return results


def compare_load_assets(earlier, later):
    """Allow source registration text and the Excel writer's modified timestamp."""
    def normalize(document, member):
        if member == "docProps/core.xml":
            for element in document.xpath("//*[local-name()='modified']"):
                element.text = "normalized"
        elif member == "word/document.xml":
            for paragraph in document.xpath("//*[local-name()='p']"):
                parts = paragraph.xpath(".//*[local-name()='t']")
                if "".join(part.text or "" for part in parts).startswith(SOURCE_LABEL):
                    for part in parts:
                        part.text = re.sub(r"S-\d{3}", "S-000", part.text)
        return etree.tostring(document)

    allowed = {"review.xlsx": "docProps/core.xml", "policy.docx": "word/document.xml"}
    evidence = {}
    for filename in NATIVE_FILES:
        with ZipFile(earlier / filename) as left, ZipFile(later / filename) as right:
            assert set(left.namelist()) == set(right.namelist())
            changes = [part for part in left.namelist() if left.read(part) != right.read(part)]
            for part in changes:
                assert part == allowed.get(filename), (filename, part)
                assert normalize(etree.fromstring(left.read(part)), part) == normalize(
                    etree.fromstring(right.read(part)), part), (filename, part)
            evidence[filename] = changes
    return evidence


def freeze_group(out, library, index, blind_ids):
    graph, provenance = graph_for(library, index)
    def candidates():
        for selection in revisions(graph, SEED + index, worlds=120):
            try:
                placement, minimum = choose_layout(graph, selection[1], selection[2])
            except ValueError:
                continue
            return selection, placement, minimum
        raise ValueError("No accepted layout")
    selection, placement, minimum = candidates()
    old, new, event, _ = selection
    summary = {**counts(graph), "minimum_files": minimum}
    alternate = reference(graph, {key: new[key] for key in graph["objects"]})
    assert alternate == new == evaluate(graph, {key: new[key] for key in graph["objects"]})
    roster = graph["targets"][0]
    before_list, after_list = old[roster], new[roster]
    changed_points = len(before_list ^ after_list)
    rng = Random(SEED + 100 + index)
    ids = sorted(f"V{n:03}" for n in rng.sample(range(100, 999), 12))
    counterpart = None
    frozen = {}
    for load, hinted, unhinted in ((2, "A", "B"), (8, "C", "D")):
        package = out / "tasks" / blind_ids[hinted]
        periods, sources = registries(ids, index, load)
        expected = correct_scope(periods, sources, (PERIOD[0], SOURCE[0]))
        assert len(expected) == load
        result = program_office.build_case(
            package, graph, SEED + index, selection=selection, minimum_files=minimum, ppt_size="xlong",
            render_surfaces=lambda *args: render(placement, periods, sources, expected, *args))
        public, private = package / "public", package / "private"
        observed_period, observed_source, active = read_registries(public)
        actual = correct_scope(observed_period, observed_source, active)
        assert actual == expected and observed_period == periods and observed_source == sources
        oracle = read(private / "oracle.json")
        before_native, after_native = chart_readback(public, oracle), chart_readback(private / "reference", oracle)
        by_chart = {}
        for chart_id in ids:
            eligible = chart_id in actual
            prior = {key: int(key in before_list) for key in graph["entities"]}
            revised = {key: int(key in (after_list if eligible else before_list)) for key in graph["entities"]}
            assert len(before_native[chart_id]) == len(after_native[chart_id]) == 3
            assert all(values == prior for values in before_native[chart_id].values())
            assert all(values == revised for values in after_native[chart_id].values())
            by_chart[chart_id] = {"required": eligible, "period": observed_period[chart_id],
                                  "source": observed_source[chart_id], "period_matches": periods[chart_id] == active[0],
                                  "source_matches": sources[chart_id] == active[1], "before": prior, "expected": revised}
        assert {bool(row["period_matches"]) for row in by_chart.values() if not row["required"]} == {False, True}
        assert any(row["source_matches"] and not row["period_matches"] for row in by_chart.values())
        original = (public / "instruction.md").read_text()
        object_controls = controls(package, oracle, by_chart, before_list, after_list)
        plain = package.with_name(blind_ids[unhinted])
        shutil.copytree(package, plain)
        (public / "instruction.md").write_text(original.rstrip() + "\n\n" + HINT + "\n", encoding="utf-8")
        # Link neither Oracle nor fault fixtures into any model workspace.
        asset_hash = {name: digest(public / name) for name in NATIVE_FILES}
        assert asset_hash == {name: digest(plain / "public" / name) for name in NATIVE_FILES}
        assert (public / "instruction.md").read_text().replace("\n" + HINT + "\n", "") == original
        native_public = native.snapshot(public, NATIVE_FILES)
        if counterpart:
            earlier, earlier_oracle = counterpart
            earlier_public = earlier / "public"
            earlier_state = native.snapshot(earlier_public, NATIVE_FILES)
            permitted = {key for row in earlier_oracle["bindings"] if row["node_id"].startswith("registration.")
                         for key in native.structural_key(earlier_public, row)}
            changes = {key for key in native_public if native_public[key] != earlier_state.get(key)}
            assert native_public.keys() == earlier_state.keys() and changes and changes <= permitted, changes - permitted
            differences = compare_load_assets(earlier_public, public)
            assert (earlier_public / "instruction.md").read_bytes() == (public / "instruction.md").read_bytes()
            assert digest(earlier / "private/graph.json") == digest(private / "graph.json")
            assert digest(earlier / "private/truth.json") == digest(private / "truth.json")
            write(out / "pair_audits" / f"{index + 1:02}.json",
                  {"changed_ooxml_parts": differences, "permitted_native_objects_changed": sorted(changes)})
        else:
            counterpart = (package, oracle)
        for version, path in ((hinted, package), (unhinted, plain)):
            evidence = {"passed": True, "base": index + 1, "variant": version, "hint": version == hinted,
                        **summary, "minimum_depth": result["minimum_depth"], "provenance": provenance, "event": event,
                        "candidate_charts": len(ids), "required_charts": len(actual), "protected_charts": len(ids) - len(actual),
                        "changed_points": changed_points * load, "registry_keys": list(active), "charts": by_chart,
                        "masked_evidence_witnesses": masked_worlds(observed_period, observed_source, active),
                        "native_reference_pass": True, "fault_controls": object_controls,
                        "public_sha256": {**asset_hash, "instruction.md": digest(path / "public/instruction.md")},
                        "oracle_sha256": digest(path / "private/oracle.json")}
            write(path / "private/difficulty_manifest.json", evidence)
            frozen[blind_ids[version]] = {key: val for key, val in evidence.items() if key not in ("charts", "masked_evidence_witnesses")}
    print("FROZEN", index + 1, graph["title"], summary, changed_points, flush=True)
    return frozen


def build(library, out):
    if (out / "frozen.json").exists():
        raise RuntimeError("Already frozen")
    out.mkdir(parents=True, exist_ok=True)
    rng = Random(SEED)
    ids = rng.sample(range(1000, 9999), 40)
    assignments = [dict(zip("ABCD", [f"case-{n}" for n in ids[i:i+4]], strict=True)) for i in range(0, 40, 4)]
    (out / "tasks").mkdir(exist_ok=True)
    with ProcessPoolExecutor(max_workers=5) as pool:
        tasks = [pool.submit(freeze_group, out, library, index, pair) for index, pair in enumerate(assignments)]
        result = {key: data for future in tasks for key, data in future.result().items()}
    assert len(result) == 40
    order = list(result)
    rng.shuffle(order)
    write(out / "frozen.json", {"seed": SEED, "order": order, "cases": result})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    build(args.library.resolve(), args.out.resolve())
