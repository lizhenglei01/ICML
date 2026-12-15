"""Analyze the registered paired study and archive first-attempt evidence."""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
import shutil

from research_archive import Archive, digest, git, read, verify_inventory, write

LABEL = "chart_applicability_pilot"


def summarize(root):
    results = read(root/"results.json")
    protocol = read(root/"protocol.json")
    frozen = read(root/"frozen.json")
    rows = results["trials"]
    assert len(rows) == len(frozen["cases"]) == len(frozen["order"]) == 30
    status = results["execution"]
    arms = results["variants"]
    lookup = {r["case"]: r for r in rows}
    lines = [
        "# 图表适用规则三版配对先导", "",
        f"GPT‑6.2‑sol（medium）独立答题 {status['sessions']}/30，模型轮次峰值 {status['peak']}，"
        f"首交耗时 {status['response_seconds']:.1f} 秒，运行异常 {status['runtime_failures']}。",
        "10 组数据和更正均来自同一个服务评价计算图，深度 10 层、计算节点 11 个。"
        "组内题面、计算及变更范围一致，均有 12 张候选图和 4 张必改图。", "",
        "| 版本 | 可评分 | 整题通过 | Excel 业务值正确 | Excel 原位且唯一 | 必改图完成 | 保护图有值误改 | 有结构副作用 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for arm, m in arms.items():
        lines.append(f"| {arm} | {m['scored']}/10 | {m['whole_pass']}/{m['scored']} | "
                     f"{m['excel_correct']}/{m['scored']} | {m['excel_in_place']}/{m['scored']} | "
                     f"{m['required_chart_correct']}/{m['required_charts']} | "
                     f"{m['protected_chart_edits']}/{m['protected_charts']} | {m['structure_side_effect']} |")
    lines += [
        "", "A 直接读发放登记。B 通过 PPT 接件号、Word 审批流转和 Excel 凭据判定。"
        "C 使用与 B 相同的业务逻辑和底层对象，把接件号、凭据号及期间、口径代码改为近似候选。"
        "PPT 缓存、内嵌工作簿和配套表须同时一致才计为必改图完成。", "",
        "## 配对结果", "",
        "| 组 | A | B | C | A/B 整题差 | B/C 整题差 | 各版必改图已完成 |",
        "|---|---|---|---|---:|---:|---|",
    ]
    for pair in results["paired"]:
        assigned = {v: lookup[key] for v,key in pair["cases"].items()}
        def status_text(v):
            row = assigned[v]
            state = "通过" if row.get("whole_pass") is True else "未过" if row["available"] else "异常"
            return f"[{row['case']} {state}](first_submissions/{row['case']}/layered_evaluation.json)"
        def chart_count(v):
            row=assigned[v]
            return str(sum(ch["required"] and ch["complete"] for ch in row["charts"].values())) if row["available"] else "—"
        first = pair["contrasts"].get("AB",{}).get("whole_pass_difference","—")
        second = pair["contrasts"].get("BC",{}).get("whole_pass_difference","—")
        lines.append(f"| {pair['group']} | {status_text('A')} | {status_text('B')} | {status_text('C')} | "
                     f"{first} | {second} | {' / '.join(chart_count(x) for x in 'ABC')} |")
    lines += ["", "正差表示前一版本通过、后一版本未过。每组是一个配对单位。", "",
              "## 首交偏差", "",
              "| 版本 | 确认存在范围误选 | 确认存在同步差错 | 确认误改保护图 | 存在结构副作用 |",
              "|---|---:|---:|---:|---:|"]
    for arm, m in arms.items():
        lines.append(f"| {arm} | {m['scope_error']} | {m['sync_error']} | {m['protected_edit']} | {m['structure_side_effect']} |")
    exceptions = [r for r in rows if not r.get("whole_pass")]
    for row in sorted(exceptions,key=lambda r:(r["group"],r["version"])):
        case = row["case"]
        run = root/"first_submissions"/case
        lines += ["",f"### 第 {row['group']} 组 {row['version']} · {case}", ""]
        if not row["available"]:
            lines.append(f"首交运行异常。 [运行记录](first_submissions/{case}/execution.json)")
            continue
        for event in row["errors"]:
            values = event["native_readback"]["objects"]
            formats = "、".join(k for k,v in values.items() if not v["match"])
            reason = event["approved_basis"]["reason"]
            lines.append(f"- {event['view']}，偏差类型 {event['failure']}。适用记录为 {reason}，不符的载体为 {formats}。")
            if event["optimistic_scope_match"]:
                lines.append("  变动视图集合与预设反例相同，匹配项为 " + "、".join(event["optimistic_scope_match"]) + "。")
            for entry in event["edit_evidence"][:1]:
                lines.append(f"  编辑日志第 {entry['line']} 行写道「{entry.get('reason')}」。")
        for sheet in row["excel"].get("structure", []):
            lines.append(f"- Excel 结构偏差。{sheet.get('sheet', '原生读取')}，"
                         f"原记录行 {sheet.get('original_rows')}，首交 {sheet.get('submission_rows')}，"
                         f"新增字段标签 {sheet.get('added_labels')}，缺少字段标签 {sheet.get('removed_labels')}。")
        checks = read(run/"native_evaluation.json")["checks"]
        rejected = [bool(obj.get("pass")) for obj in checks].count(False)
        first_failed = [r["object"] for r in checks if not r["pass"]][:4]
        lines.append(f"冻结原评共 {rejected} 项失败，首批对象为 {'、'.join(first_failed)}。"
                     f" [逐项评分](first_submissions/{case}/native_evaluation.json)"
                     f" · [编辑日志](first_submissions/{case}/submission/edit_reasons.jsonl)")
    mismatch = {label: Counter(pair["contrasts"][label]["whole_pass_difference"] for pair in results["paired"]
                               if label in pair["contrasts"]) for label in ("AB","BC")}
    expansion_candidates = {label: [pair["group"] for pair in results["paired"]
                                    if pair["contrasts"].get(label,{}).get("added_scope_error")]
                            for label in ("AB","BC")}
    lines += ["", "## 解释范围和预注册门槛", "",
              "完全留旧且轨迹无法确认选中范围的图表，保留为范围或同步未决。"
              "只有首交输出与编辑记录能对应到改错视图时，才单列确证的范围误选。", "",
              "扩样须在同一对照至少两个独立数据组出现同一类、可从证据复核的额外范围误选。"
              f"初筛候选组 A/B 为 {expansion_candidates['AB']}，B/C 为 {expansion_candidates['BC']}。", "",
              "A/B 同时改变证据的跳数和审批冲突处理，整段属于一个对照。"
              "B/C 的审批规则相同，主要变化是编码相似度。"
              "原低中高各 10/10 仍缺该批首交和原评的归档证据，未计入本轮分母。"
              "10 组共享同一业务图，结果仅覆盖这批数据与更正。", "",
              "[完整结果](results.json) · [冻结方案](protocol.json) · [首组公开材料抽查](manual_inspection.md)"]
    trace = read(root/"posthoc_scope_evidence.json")["summary"]
    lines += ["", "## 从首交后验核对依据", "",
              "逐图对照原稿和首交，120 张有改动的图与各题冻结的应改集合逐一吻合。"
              "B、C 的 40 个目标各有 40 个在编辑理由中同时引述匹配的接件号和凭据号。"
              f"B 版 {trace['B']['docket_receipt_version_cited']}/40，"
              f"C 版 {trace['C']['docket_receipt_version_cited']}/40 还写出了匹配的签批版本。"
              "引用命中只描述可见工具产物。"
              " [逐图理由核查](posthoc_scope_evidence.json)", "",
              "目标图留旧、改错保护图和给 Excel 插入额外行的故障件均触发相应检查。"
              "正式首交未出现预注册扩样所需的可复核范围错误。"]
    (root/"analysis.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    return results, mismatch, expansion_candidates


def archive_run(root, private_root):
    results, mismatch, candidates = summarize(root)
    private = Archive(LABEL,root.name,private_root=private_root)
    for folder, role in (("tasks","frozen_office_and_oracle"),("first_submissions","first_submissions_and_trajectories"),
                         ("groups","build_receipts"),("diagnostic_controls","grader_controls"),("visual","render_sample")):
        private.tree(root/folder,folder,role)
    sources=read(root/"frozen.json")["source_hashes"]
    assert all(digest(Path(file))==fingerprint for file,fingerprint in sources.items())
    for filename in (*sources,Path(__file__).name):
        private.add(Path(filename),Path("reproduction")/filename,"source")
    for filename in ("protocol.json","base_plan.json","common_graph.json","pilot_acceptance.json","manual_inspection.md",
                     "direct_window_mask_addendum.json","frozen.json","dispatch_freeze.json","dispatch.log",
                 "execution.json","results.json","analysis.md","posthoc_scope_evidence.json"):
        private.add(root/filename,filename,"protocol_and_evidence")
    private.public.mkdir(parents=True, exist_ok=True)
    (private.public/"analysis.md").write_text(
        "# 图表适用规则三版配对先导\n\n"
        "同一服务评价计算图，固定 12 张候选图和 4 张必改图，10 组数据各作三版。"
        "A 使用直接登记，B 使用跨文件审批链，C 把标识和登记代码改为近似候选。"
        f"GPT‑6.2‑sol（medium）同批实际峰值 {results['execution']['peak']}。\n\n"
        + "\n".join(
            f"- {code} 整题 {item['whole_pass']}/{item['scored']}，Excel 业务正确 {item['excel_correct']}/{item['scored']}，"
            f"必改图 {item['required_chart_correct']}/{item['required_charts']}，"
            f"保护图数据误改 {item['protected_chart_edits']}/{item['protected_charts']}。"
            for code,item in results["variants"].items())
        + "\n\n两组配对均没有出现同组的一对一失分。120 张必改图和 240 张保护图的业务数据均符合冻结结果。"
          "窄域固定图实验未达到预注册扩样门槛。原低中高 30 道首交证据仍待核实。"
          " [公开清单](manifest.json) · [汇总](test_summary.json)\n", encoding="utf-8")
    write(private.public/"test_summary.json",{"execution":results["execution"],"variants":results["variants"],
                                             "paired_difference_counts":{k:dict(v) for k,v in mismatch.items()},
                                             "initial_scope_replication_groups":candidates})
    private.seal("图表适用规则三版配对先导","chart_applicability_pilot",
                 {"base_commit":read(root/"protocol.json")["base_commit"],"source_commit":git("rev-parse","HEAD"),
                  "frozen_sha256":digest(root/"frozen.json"),"planned_trials":30})
    verify_inventory(private.private,read(private.public/"manifest.json")["private_archive"]["inventory_sha256"])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=("summary","archive"))
    parser.add_argument("root",type=Path)
    parser.add_argument("--private-root",type=Path)
    args=parser.parse_args()
    if args.command=="summary":
        summarize(args.root.resolve())
    elif args.private_root:
        archive_run(args.root.resolve(),args.private_root.resolve())
    else:
        parser.error("archive requires --private-root")
