from summarize import *

rows, funnel = collect()
stats = load("github6_complexity_stats.json")
lines = [
    "# GitHub 六族离线盲测 · V3.2.6",
    "",
    f"严格层成题 **{funnel['strict']['pairs']}/6**。实际进入终端回退的族有 {funnel['terminal']['families']} 家，成题 {funnel['terminal']['pairs']} 家。step 2 只在严格池为空时回退，重复严格成功 {funnel['strict_repeat']['pairs']} 家，不累计。目标自身见证不计为独立下游。",
    "",
    "按登记顺序原件直入，种子 731，每族预算 8，至多 1 对。隔离网络中调用冻结 main，仅重定向输出目录。入口与裁判运行前后哈希一致，模型调用为零。署名许可随私有副本保存，外部模型输入和公开发布均暂缓。",
    "",
    "|族|步骤|候选|尝试|耗时（秒）|槽位|首拒或停止原因|",
    "|---|---:|---:|---:|---:|---:|---|",
]
terms = {
    "external or active content": "外部关系被读取器拒绝",
    "AssertionError": "规范化断言失败",
    "endpoint": "端点",
    "joint or exact parity failed": "联合门禁或精确一致性失败",
    "unsupported dependency or protected error": "依赖不支持或受保护位置有错误",
}
for t in rows:
    reason = t["first_rejection"]
    lines.append(
        f"|{t['id']}|{t['step']}|{t['eligible'] if t['eligible'] is not None else '未筛选'}|{t['attempts']}|{t['elapsed_s']:.3f}|{t['slots']}|{terms.get(reason,reason)}|"
    )
lines += ["", "首拒记录首次被拒的尝试，后续尝试仍可成功。耗时含版本检查与等待锁。"]
for t in rows[:6]:
    if t["slots"]:
        lines += [
            "",
            f"{t['id']} 有 {t['downstream']} 个独立下游。两布局均通过 K/U 字节一致、K 只追加坐标、U/H 同题面、H 零报警、U 唯一命中及公式 XML 签名检查。完整错误映射契约通过，H/U 共 10 个情景的双布局最大绝对误差为 {t['max_error']}。从实物重组后再次通过冻结裁判。",
        ]
    elif t["attempts"]:
        lines += [
            "",
            t["id"]
            + " 的拒因分布为"
            + "、".join(
                f"{terms.get(k,k)} {v} 次" for k, v in t["rejection_counts"].items()
            )
            + f"。H 报警 {t['H_alarms']} 个。失败检查计数为 "
            + json.dumps(t["failed_checks"])
            + "。",
        ]
lines += [
    "",
    "## 构题前复杂度",
    "",
    "|族|表|公式|可解析|模板|深度|显式跨表引用|重算错误格|",
    "|---|---:|---:|---:|---:|---:|---:|---:|",
]
for x in stats:
    lines.append("|" + "|".join(str(x[k]) for k in list(x)[:1] + list(x)[2:-1]) + "|")
lines += [
    "",
    "深度按可解析公式子图最长链的公式格数计。模板按相对引用平移归一，无法平移时保留原式。跨表仅计显式跨表区域标记，不展开名称引用，零不代表表间独立。",
    "",
    "、".join(x["id"] for x in stats if x["source"] == "frozen")
    + " 使用冻结规范化结果。其余四族仅为统计而重存副本并移除外部超链接，未送回构题。数组公式按文本解析，数据表公式计入总数，单列为一类模板，不进入解析图。重存可能丢失不支持的扩展，统计副本重算错误数不代表冻结入口已通过。原件与统计副本哈希分列保留。",
]
Path("taskA_github6_v326_blind_report.md").write_text("\n".join(lines) + "\n")
