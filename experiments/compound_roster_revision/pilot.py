"""Generate and verify a compound Word conclusion on a new procurement graph."""

import argparse
import json
from pathlib import Path
import re

from multifile_reconstruction.reasoning_graph_mvp.logic_first import hotel_office, program_office, unified_office
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_graph import read_json, save_json
from multifile_reconstruction.reasoning_graph_mvp.logic_first.program_operators import require
from multifile_reconstruction.reasoning_graph_mvp.logic_first.unified_program import compile_objects, finalize, revisions

ROSTER = "issued.roster"
APPROVAL = "policy.purchase_approval"
APPROVAL_TITLE = "批准记录 Q4-01"
APPROVAL_TEXT = "发布入选结论时须注明：入选供应商完成采购审批后，方可正式下单。"
PURCHASE_CONDITION = "完成采购审批后方可下单。"


def procurement_graph():
    base, schemas = compile_objects({
        "title": "供应商季度质量复核", "period": "2026-Q4", "decision_object": "vendors",
        "objects": [
            {"id": "vendors", "label": "供应商名录", "rows": 5,
             "key": {"id": "vendor", "label": "供应商编号", "examples": [f"供应商{i:02d}" for i in range(1, 6)]},
             "fields": [{"id": "category", "label": "主营品类", "kind": "category",
                         "values": ["工具", "包装", "耗材"]}]},
            {"id": "orders", "label": "验收订单", "rows": 12,
             "key": {"id": "order", "label": "订单编号", "examples": []},
             "fields": [
                 {"id": "supplier", "label": "供应商", "kind": "reference", "target": "vendors"},
                 {"id": "amount", "label": "订单金额", "kind": "number",
                  "unit": {"CNY": 1}, "min": 1000, "max": 5000, "step": 1000},
                 {"id": "quality", "label": "验收质量分", "kind": "number",
                  "unit": {}, "min": 70, "max": 100, "step": 5},
             ]},
        ],
    })

    def op(key, label, operator, inputs, **params):
        return {"id": key, "label": label, "op": operator, "inputs": inputs, "params": params}

    forward = {"target": "scored", "nodes": [
        op("weighted", "订单加权分", "MUL", ["orders"], left="amount", right="quality", **{"as": "points"}),
        op("grouped", "供应商订单分组", "GROUP_BY", ["weighted"], by=["supplier"]),
        op("points_total", "供应商加权分总和", "GROUP_SUM", ["grouped"], value="points", **{"as": "points_sum"}),
        op("amount_total", "供应商订单总额", "GROUP_SUM", ["grouped"], value="amount", **{"as": "amount_sum"}),
        op("totals", "供应商验收汇总", "JOIN", ["points_total", "amount_total"], on=["supplier", "supplier"], fields=["amount_sum"]),
        op("scores", "供应商加权质量计算", "DIV", ["totals"], left="points_sum", right="amount_sum", **{"as": "score"}),
        op("scored", "含主营品类的供应商评分", "LOOKUP", ["scores", "vendors"], on=["supplier", "vendor"], field="category"),
    ]}
    policy = {"roster": "selected", "reports": ["headcount", "amount_report"], "nodes": [
        op("categories", "主营品类分组", "GROUP_BY", ["scored"], by=["category"]),
        op("averages", "品类平均质量分", "GROUP_AVG", ["categories"], value="score", **{"as": "category_score"}),
        op("ranking", "主营品类质量排名", "RANK", ["averages"], score="category_score", order="DESC"),
        op("top_categories", "入选品类", "TOP_K", ["ranking"], k=2),
        op("category_set", "入选品类集合", "PROJECT_SET", ["top_categories"], field="category"),
        op("in_top_categories", "主营品类入围的供应商", "FILTER_IN", ["scored", "category_set"], field="category"),
        op("score_pass", "满足质量门槛的供应商", "FILTER_NUM", ["in_top_categories"],
           field="score", comparison="GE", threshold=85),
        op("selected", "供应商入选结论", "PROJECT_SET", ["score_pass"], field="supplier"),
        op("headcount", "入选供应商家数", "COUNT", ["selected"]),
        op("amount_report", "入选供应商订单金额", "TOTAL", ["score_pass"], field="amount_sum"),
    ]}
    graph = finalize(base, schemas, forward, policy, 4)
    graph["policy_origin"] = "authored synthetic procurement rule for compound-output pilot"
    return graph


def clause_parts(graph):
    rank = next(node["program_parameters"]["k"] for node in graph["productions"] if node["output"] == "top_categories")
    score = next(node["program_parameters"]["threshold"] for node in graph["productions"] if node["output"] == "score_pass")
    return rank, score


def conclusion(names, rank, score):
    return f"{', '.join(sorted(names))}入选。入选须同时满足主营品类排名前{rank}和加权质量分至少{score}分。"


def render_compound_roster(
    graph, old, new, event, layout, *, split_evidence=False, purchase_approval=False, earlier_approval=False
):
    slots, before, after, task, cells, policies, event_key = unified_office.surfaces(graph, old, new, event, layout)
    rank, score = clause_parts(graph)
    before[ROSTER] += "入选。"
    after[ROSTER] = conclusion(new[graph["targets"][0]], rank, score)
    roster_label = graph["nodes"][graph["targets"][0]]["label"]
    update = f"更新{roster_label}（写明入选名单及完整资格依据）"
    if purchase_approval:
        slot = {"file": "word", "node_id": APPROVAL, "role": "policy", "label": APPROVAL_TITLE}
        approval_text = APPROVAL_TEXT
        update = f"按本次批准记录更新{roster_label}（写明入选名单和完整资格依据，同步完整的核准内容）"
        if earlier_approval:
            position = next(i for i, item in enumerate(slots) if item["file"] == "word" and item["role"] == "policy")
            slots.insert(position, slot)
            approval_text = (
                f"本次核准的入选资格为主营品类排名前{rank}，且供应商加权质量分至少{score}分。"
                "入选供应商完成采购审批后，方可正式下单。"
            )
            update = f"按本次核准版本更新{roster_label}"
        else:
            slots.append(slot)
        policies[APPROVAL] = before[APPROVAL] = after[APPROVAL] = approval_text
        after[ROSTER] += PURCHASE_CONDITION
    require(f"更新{roster_label}和" in task, "Missing Word conclusion edit")
    task = task.replace(f"更新{roster_label}和", f"{update}和", 1)
    if split_evidence:
        step, = (index for index, rule in enumerate(graph["productions"], 1) if rule["output"] == "top_categories")
        approval = f"policy.step.{step}"
        slot, = (slot for slot in slots if slot["node_id"] == approval)
        slot["file"] = "excel"
    return slots, before, after, task, cells, policies, event_key


def assess_conclusion(text, names, rank, score):
    normalized = re.sub(r"\s+", "", text)
    rank_values = f"{rank}|二|两" if rank == 2 else str(rank)
    mentioned_names = set(re.findall(r"供应商\d+", normalized))
    category = bool(re.search(rf"品类(?:质量)?(?:排名|排在|位列)前(?:{rank_values})(?:名|位)?(?:[，、和且。；]|$)", normalized))
    quality = bool(re.search(rf"加权质量(?:评分|得分|分)(?:至少|不低于|达到|≥){score}分", normalized))
    joint = None if not (category and quality) else (
        bool(re.search(r"同时满足|同时须|且|并且", normalized)) and "或" not in normalized
    )
    return {"入选名单": mentioned_names == set(names) and "入选" in normalized,
            "品类排名": category, "质量门槛": quality, "同时满足": joint}


def states_purchase_condition(text):
    normalized = re.sub(r"\s+", "", text)
    purchase = r"(?:正式)?下单"
    approval = r"(?:(?:完成|通过|办妥)采购审批(?:流程)?|采购审批(?:完成|通过))"
    prohibited_shortcut = r"(?:无需|无须|不用|不必)(?:完成|通过|办妥)?采购审批|可直接(?:正式)?下单|先下单再(?:完成)?采购审批"
    condition = (
        rf"{approval}(?:之后|后)[，,]?(?:方可|才可|才能|才可以|方能){purchase}"
        rf"|{purchase}(?:之前|前)[，,]?(?:必须先?|须先?|需先?|应先?){approval}"
        rf"|未(?:经|完成|通过)采购审批(?:前)?[，,]?(?:不得|不能|不可){purchase}"
    )
    return bool(re.search(condition, normalized)) and not re.search(prohibited_shortcut, normalized)


def score_submission(package, submission):
    private = package / "private"
    oracle = read_json(private / "oracle.json")
    spec = read_json(private / "clause_spec.json")
    binding, = (b for b in oracle["bindings"] if b["node_id"] == ROSTER)
    location, = hotel_office.structural_key(package / "public", binding)
    native = hotel_office.grade(submission, oracle)
    excluded = {location, binding["evidence_id"]}
    other_checks = all(check["pass"] for check in native["checks"] if check["object"] not in excluded)
    native_target = next((check for check in native["checks"] if check["object"] == location), None)
    content = next((check for check in native["checks"] if check["object"] == binding["evidence_id"]), None)
    if native_target and content:
        expected = native_target["expected"]
        actual = expected if native_target["pass"] else native_target.get("observed")
        other_checks &= actual is not None and all(actual.get(key) == value for key, value in expected.items() if key != "text")
        text = content["observed"]
    else:
        text = ""
    checks = assess_conclusion(text, spec["names"], spec["rank"], spec["score"])
    if spec.get("purchase_approval"):
        checks["下单前须采购审批"] = states_purchase_condition(text)
    return {"pass": other_checks and all(checks.values()), "word_conclusion": text,
            "conclusion_checks": checks, "other_native_checks_pass": other_checks,
            "protected": native["groups"]["protected"], "original_native_pass": native["pass"]}


def build(output, seed, *, split_evidence=False, purchase_approval=False, earlier_approval=False):
    require(not earlier_approval or purchase_approval, "Earlier approval needs a purchase condition")
    graph = procurement_graph()
    old, new, event, search = next(revisions(graph, seed))
    layout, minimum = unified_office.choose_layout(graph, new, event)
    package = output / "case"
    public, private = package / "public", package / "private"
    def render(*args):
        return render_compound_roster(
            *args, layout, split_evidence=split_evidence, purchase_approval=purchase_approval,
            earlier_approval=earlier_approval,
        )

    result = program_office.build_case(package, graph, seed, selection=(old, new, event, search),
                                     minimum_files=minimum, render_surfaces=render)
    _, before, after, *_ = render(graph, old, new, event)
    names = sorted(new[graph["targets"][0]])
    rank, score = clause_parts(graph)
    spec = {"names": names, "rank": rank, "score": score}
    if purchase_approval:
        spec["purchase_approval"] = {"source_node": APPROVAL, "file": "policy.docx", "label": APPROVAL_TITLE}
    save_json(private / "clause_spec.json", spec)
    oracle = read_json(private / "oracle.json")
    prefix = ", ".join(names) + "入选。"
    expected = {
        "reference": (True, None),
        "paraphrase": (True, None),
        "omits_rank": (False, "品类排名"),
        "omits_score": (False, "质量门槛"),
        "uses_or": (False, "同时满足"),
    }
    alternatives = {
        "paraphrase": prefix + f"入选依据是主营品类位列前{rank}名，且加权质量评分不低于{score}分。",
        "omits_rank": prefix + f"入选依据是加权质量分至少{score}分。",
        "omits_score": prefix + f"入选依据是主营品类排名前{rank}。",
        "uses_or": prefix + f"主营品类排名前{rank}，或加权质量分至少{score}分。",
    }
    if purchase_approval:
        alternatives = {name: text + PURCHASE_CONDITION for name, text in alternatives.items()}
        complete = conclusion(names, rank, score)
        alternatives.update(
            omits_purchase_approval=complete,
            reverses_purchase_approval=complete + "可以先下单再完成采购审批。",
            paraphrases_purchase_approval=complete + "正式下单前必须完成采购审批。",
            negated_purchase_approval=complete + "无需完成采购审批后方可下单。",
        )
        expected.update(
            omits_purchase_approval=(False, "下单前须采购审批"),
            reverses_purchase_approval=(False, "下单前须采购审批"),
            paraphrases_purchase_approval=(True, None),
            negated_purchase_approval=(False, "下单前须采购审批"),
        )
    scores = {"reference": score_submission(package, private / "reference")}
    for name, text in alternatives.items():
        submission = output / "controls" / name
        hotel_office.patch_reference(public, submission, oracle["bindings"], before, after | {ROSTER: text},
                                     files=hotel_office.BUSINESS_FILES)
        scores[name] = score_submission(package, submission)
    for name, (passed, failure) in expected.items():
        record = scores[name]
        require(record["pass"] == passed and record["other_native_checks_pass"], f"Unexpected verdict for {name}")
        rejected = [key for key, value in record["conclusion_checks"].items() if value is False]
        require(rejected == ([failure] if failure else []), f"Wrong omission diagnosis for {name}: {rejected}")
    summary = {"seed": seed, "split_evidence": split_evidence, "purchase_approval": purchase_approval,
               "earlier_approval": earlier_approval, "model_submissions": 0, "graph": result,
               "original_word": before[ROSTER], "expected_word": after[ROSTER], "controls": scores}
    save_json(output / "results.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("build", "score"))
    parser.add_argument("path", type=Path)
    parser.add_argument("submission", type=Path, nargs="?")
    parser.add_argument("--seed", type=int, default=8128)
    parser.add_argument("--split-evidence", action="store_true")
    parser.add_argument("--purchase-approval", action="store_true")
    parser.add_argument("--earlier-approval", action="store_true",
                        help="Put the approval at the beginning of the Word rules and use a general revision instruction")
    args = parser.parse_args()
    if args.operation == "build":
        if args.earlier_approval and not args.purchase_approval:
            parser.error("--earlier-approval requires --purchase-approval")
        args.path.mkdir(parents=True, exist_ok=False)
        result = build(args.path, args.seed, split_evidence=args.split_evidence,
                       purchase_approval=args.purchase_approval, earlier_approval=args.earlier_approval)
    else:
        if args.submission is None:
            parser.error("score needs a submission directory")
        result = score_submission(args.path, args.submission)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result.get("pass", True) else 1)


if __name__ == "__main__":
    main()
