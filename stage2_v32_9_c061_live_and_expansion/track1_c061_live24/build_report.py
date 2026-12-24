"""Generate a local report from sealed scores and telemetry only."""

from collections import Counter
from run_24n_coldstart_eval_v329 import W, read, stats, models, sha, inventory
from grade_and_report_24n_v329 import scores

root = W / "live_c061_24slots"
records = {r["slot_id"]: r for r in stats.read(root / "live_records.jsonl")}
rows = stats.read(root / "deidentified_24n_slots.jsonl")
tables = read(root / "stats.json")["results"]
lines = []
add = lines.append


def frac(m):
    return str(m["sum"]) + "/" + str(m["evaluable"]) if m["evaluable"] else "NA"


def val(m):
    return "NA" if m["estimate"] is None else str(m["estimate"])


def why(x):
    r = records[x["slot"]]
    if x["adjudication"] == "infra":
        return "环境故障（" + r["error_type"] + "）"
    if x[scores[0]]:
        return "通过"
    if r["error_type"] != "none":
        return dict(timeout="超时", turn_limit="轮次用尽", missing_submission="未交齐")[
            r["error_type"]
        ]
    if x["arm"] == "H":
        if x[scores[1]]:
            return "另存尾差"
        if x["changed_count"]:
            return "误改"
        if not x["decision_correct"]:
            return "保持决策错误"
    return x["failure_type"] or x["primary_status"]


add("# C061 首次陌生底稿三系统实测")
add(
    "单家族，每系统仅有 2 对同布局 U/H。结果只作首次陌生底稿流程与先导证据，与开发集 96 槽及 C033 开发回放分开。公开发布状态为 hold。"
)
add("## 分系统与布局的严格主分")
add(
    "1 表示通过，0 表示失败，NA 表示环境异常不可评。K−U 按布局相减，交互差为 B 减 Astar。PSR 要求同布局 U、H 同时通过。分母为可评数。"
)
add("|系统|布局|C|K|U|H|K−U|PSR|\n|---|---|---:|---:|---:|---:|---:|---:|")
for s, m in tables[scores[0]]["systems"].items():
    for l in ("B", "Astar"):
        v = m["versions"][l]
        lines[-1] += (
            "\n|"
            + s
            + "|"
            + l
            + "|"
            + "|".join(val(v[k]) for k in ["C", "K", "U", "H", "K_minus_U", "PSR"])
            + "|"
        )
add("## 四口径复核")
add("|系统|口径|通过|PSR|K−U 交互差|\n|---|---|---:|---:|---:|")
for s in models:
    for name, k in zip(["严格", "另存敏感性", "K4", "K6"], scores):
        m = tables[k]["systems"][s]
        lines[
            -1
        ] += f"\n|{s}|{name}|{frac(m['total'])}|{frac(m['paired_safe'])}|{val(m['KminusU_layout_interaction'])}|"
add(
    "严格主分采用冻结 StaticStrict 与反事实响应联合判定，绝对容差为 1e-10。敏感性仅对 H 的正确保持决策复核无编辑另存、变更集合、数值尾差与复位后完整性。K4、K6 经静态判定后另用冻结选择器的前 4 和全部 6 个扰动及基准情景复核。四列均用 main24n.py 计算并独立打乱名册与结果复算。"
)
add("## 逐槽首交与失败归因")
add(
    "|系统|布局|状态|严格|另存|K4|K6|主分归因|型号核验|耗时秒|\n|---|---|---|---:|---:|---:|---:|---|---|---:|"
)
for x in sorted(
    rows, key=lambda x: (x["system"], x["source"] != "B", "CKUH".index(x["arm"]))
):
    r = records[x["slot"]]
    lines[-1] += (
        "\n|"
        + "|".join(
            [
                x["system"],
                x["source"],
                x["arm"],
                *[
                    "NA" if x["adjudication"] == "infra" else str(int(x[k]))
                    for k in scores
                ],
                why(x),
                r["model_verification_status"],
                str(round(r["elapsed_s"], 1)),
            ]
        )
        + "|"
    )
counts = Counter(why(x).split("（")[0] for x in rows if x["arm"] == "H")
add(
    "H 槽分解为"
    + "、".join(
        k + " " + str(counts[k])
        for k in dict.fromkeys(
            [
                "通过",
                "误改",
                "另存尾差",
                "未交齐",
                "轮次用尽",
                "超时",
                "环境故障",
                *counts,
            ]
        )
    )
    + "。"
)
add("DeepSeek 的 6 个环境异常槽均有一次请求未形成可用轮次。Astar-C 在异常前已有两份文件，保留首交及离线判分，但与其余环境异常一样不进入可评分母。其余 5 槽未交齐。摘要未留 HTTP 状态，无法据此确定具体故障原因。OpenAI Astar-U 未交两份文件，按零分计。")
add("## 授权、运行与复验")
add(
    "主人于 2026-12-24T19:47:33+08:00 仅批准 external_model_input。f013726 公开提交提供 C061 八槽核验结论，未发布逐件哈希。逐件基准来自同次本地 step1 冻结题包，由 V3.2.8 清单锁定。16 个非空文件逐一匹配。授权加载器对八槽核验表返回 approved，绑定的 SHA-256 为 "
    + sha(inventory)
    + "。Schema 禁止额外字段，hold 写在绑定对象中。"
)
add(
    "三槽离线冒烟未调用模型。连通检查返回 ChatGPT 200、DeepSeek 401（未带凭据）、Google 404（根路径），均完成 TLS。沿用 bwrap 隔离适配器，每家最多 3 路，共 9 路，单槽 900 秒。每槽一次，无按成绩重试。首交原件仅留本地 private，脱敏摘要见 telemetry 和 live_records.jsonl。submission_sha256 对应工作簿，decision_sha256 对应决策，完整交件要求两者齐全。"
)
for s, model in models.items():
    t = [r for r in records.values() if r["system"] == s]
    add(
        f"- {s} 请求 {model}"
        + ("，medium 推理强度" if s == "openai" else "")
        + "，完整交件 "
        + str(sum(r["submission_present"] for r in t))
        + "/8，"
        + "、".join(
            f"{k} {v}"
            for k, v in Counter(r["model_verification_status"] for r in t).items()
        )
        + "。"
    )
add(
    "实际型号缺失时保留 null，未核验槽按系统报告。DeepSeek HTTPS 无进程退出码，Codex 工具数按命令执行事件统计，接口未提供的请求数记为 null。"
)
add(
    "本目录运行 `python -B test_track1_c061_live24.py` 可离线复验首交、哈希、乱序统计和导出扫描。原始材料和私有清单不得公开。"
)
(W / "track1_c061_live24_report.md").write_text("\n\n".join(lines) + "\n")
