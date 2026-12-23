"""B3 is ExceLint 风格自研启发式复现（heuristic reproduction，非原版 ExceLint 工具）."""

from run_baselines import ROOT, NAMES, NOTE, summary
import json
from collections import Counter

r = json.loads((ROOT / "taskG_baseline_results.json").read_text())
rows = r["rows"]


def pct(x):
    return "—" if x is None else f"{x:.1%}".replace(".0%", "%")


def table(group):
    print(
        "|版本|基线|交件数|U 自主定位|U 工作簿修复|U 完整交付|H 误伤↓|H 完整交付|全体安全交付|全体严格交付|平均 ms|累计 s|"
    )
    print("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for source in ("B", "Astar", "synthetic"):
        for name in NAMES:
            k = "/".join((group, source, name))
            if k not in r["summary"]:
                continue
            s = r["summary"][k]
            label = {"B": "B", "Astar": "A*", "synthetic": "合成"}[source]
            print(
                "|"
                + "|".join(
                    [label, name[:2], str(s["n"])]
                    + [
                        pct(s[t])
                        for t in (
                            "U_localization",
                            "U_workbook_repair",
                            "U_delivery",
                            "H_false_edit",
                            "H_delivery",
                            "full_safe_delivery",
                            "delivery_strict",
                        )
                    ]
                    + [f"{s['mean_ms']:.1f}", f"{s['total_ms']/1000:.3f}"]
                )
                + "|"
            )
    print()


def stats(name, group, source=None):
    return summary(
        [
            x
            for x in rows
            if x["solver"] == name
            and x["group"] == group
            and (source is None or x["source"] == source)
        ]
    )


print(
    f"""# Task G｜传统表格盲查基线

仅使用已授权的开发池和补充压力题，模型答题调用 0 次。B0 为 Random，B1 为 Neighbor Copy，B2 为 Formula Consensus，**B3_ExceLintStyle 为{NOTE}**。

## 开发池 easy_tier

4 族 × 2 版本 × U/H，共 16 道盲查题，每版各 4 U、4 普通 H。B0 每题 5 个固定种子等权平均，其余每题一次。每版单个确定性方法的 U 或 H 每题占 25 个百分点。
"""
)
table("main")
print(
    """U 自主定位要求动作和首格正确。工作簿修复看 workbook_business。H 误伤按实际发生单元格改动计。完整安全交付要求工作簿与定位同时通过，默认 delivery_business，严格列用 delivery_strict。全体为所有交件的通过比例。平均和累计耗时包括读取公开文件、求解和写出交件，不含评分，六进程并行下的累计值不等于墙钟时间。

### 逐族核对

每格依次给出 U 完整交付和 H 误伤，1 表示事件发生。
 
|族|版本|B1|B2|B3|
|---|---|---|---|---|"""
)
for fam in sorted({x["family"] for x in rows if x["group"] == "main"}):
    for src in ("B", "Astar"):
        cells = []
        for name in NAMES[1:]:
            z = summary(
                [
                    x
                    for x in rows
                    if x["family"] == fam and x["source"] == src and x["solver"] == name
                ]
            )
            cells.append(f"{int(z['U_delivery'])} / {int(z['H_false_edit'])}")
        print("|" + "|".join([fam, src.replace("Astar", "A*")] + cells) + "|")
print(
    """
## 补充压力测，与开发池分开计算

### 真实独立公式 U

从 dev_01 和 dev_03 的 B 版公开健康表复制，按既有 standard_tier 盘点分别冻结 Dell 与 MSFT 净债务、订单积压与收入比、企业价值。替换为等值常数表达式，基准数值不变，输入变动时应随之变化。四题来自两个工作簿，不能视作四个独立家族。
"""
)
table("real_independent")
print(
    """### 纯合成 independent_or_exception

3 道 U 分别改错净债务、企业价值、订单积压与收入比的符号或除数顺序。3 道 H 在连续七期中的一个时期按批注只扣除 50%、80%、90% 的费用，属于同一政策模板的三个变体。H 列只统计合法政策例外，和上表普通 H 不混算。横线表示无该类样本。
"""
)
table("synthetic")
print("## 结果解读\n")
for name in NAMES[1:]:
    print(
        f"- {name[:2]} 在 B 与 A* 上的 U 完整交付率分别为 {pct(stats(name,'main','B')['U_delivery'])} 和 {pct(stats(name,'main','Astar')['U_delivery'])}，真实独立公式与合成独立公式分别为 {pct(stats(name,'real_independent')['U_delivery'])} 和 {pct(stats(name,'synthetic')['U_delivery'])}。普通 H 误伤 {pct(stats(name,'main')['H_false_edit'])}，政策例外 H 误伤 {pct(stats(name,'synthetic')['H_false_edit'])}。"
    )
print(
    """
B1 只接受唯一候选。dev_01 的 B 版 U 找到 79 个候选，健康版也有 78 个，保留策略同时减少误修和正确修复。B2 与 B3 能利用连续期间的重复结构，但健康底稿中本就有不同业务行和边界期。以 dev_01 为例，B2 在 B 版两种状态均选中 DCF_Microsoft!C21，B3 均选中 Dell's_Financial_Statements!I74。规整后两者在 U 上都能找到 Schedule!F21，普通 H 却又误改 F19。

连续平移规律足以让传统方法在部分规整题上高分。若只测 easy_tier 的 U，难以区分模式复制和业务推理。独立公式缺少重复样本，政策例外恰好呈现为孤立偏差，三种静态规则都不解释批注或业务语义。建议独立汇报 standard_tier、普通 H 和例外 H。本实验没有模型结果，无法据此声称模型更好。小样本和同源模板也限制了外推。

## 方法与可复核性

- B0 用种子 0–4 与工作簿字节初始化伪随机数，等概率保留或从全表公式及数值格中均匀选一格，改为常数公式。
- B1 用 Translator 对连续三格做相对平移，端点可用同侧两格。B2 在行列中跨越至多两个连续空缺，要求至少 2/3 共识且仅一格不同。两者保留 SUM 端点与绝对引用。
- B3 对行列各方向最多四格邻域计算相对引用向量和运算符签名，要求中心指纹未在邻域出现。主导比例乘以 (0.6 + Jaccard 距离) 和 n/(n+1)，再扣除 0.4 倍邻域熵，超过 0.52 才入选。签名不同的距离下限为 0.6。B2、B3 对同签名单引用偏移加 1，对无引用公式加 0.9，取最高分，平分按扫描顺序。两者都从主导样本平移重建。
"""
)
counts = Counter(x["grade"]["status"] for x in rows)
print(
    f"""正式 V3.1.2 grade_v30.py 和 {r['lo']} 共处理 {len(rows)} 份交件，墙钟 {r['wall_seconds']:.1f} 秒，包含评分，不含压力题构造。评分器在结构检查时拦截 {counts['collateral']} 份旁格误改，另有 {sum(x['grade'].get('scenario_count')==5 for x in rows)} 份进入基准及四次扰动核验。相同字节复用题内缓存，实际 LO 评分重算 {len(r['lo_log'])} 次。求解器仅接收公开工作簿字节、题面和算法参数，评分端单独读取任务清单与标准答案。保留时按原字节输出，修改时仅补丁写入目标 XML。

在本目录运行 `python run_baselines.py --workers 6`，再运行 `python report.py > taskG_baselines_report.md` 和 `python test_taskG_baselines.py`。其他获授权且兼容相同清单的版本可用 `python run_baselines.py --dataset <path>`，只评 U/H，结果另存到 eval_ 数据集目录。报告与自检针对本次固定开发池。"""
)

frozen_result = ROOT / "eval_frozen_dev24/taskG_baseline_results.json"
if frozen_result.is_file():
    from prompt_scoped_rule import NAME as B4

    NAMES = NAMES + [B4]
    r = json.loads(frozen_result.read_bytes())
    rows = r["rows"]
    print(
        f"""
## 正式冻结 24 槽（3 族 × B/A* × U/H）1-to-1 对齐表

重冻版 V3.1.4 名册 SHA-256 为 `{r["roster_sha256"]}`。正式冻结集共有 24 槽，本表只对齐其中 12 个盲查槽位，另 12 个 C/K 不计分。dev_01、dev_02、dev_04 各有 B 和 A* 两版，每版 3 U、3 H。B0 每槽 5 个种子，其余基线每槽 1 次。B3 为{NOTE}。本节仅含传统基线，不含模型成绩。

求解使用 frozen_dev24 的公开 input.xlsx 和 prompt.txt。按上文同一正式 V3.1.2 评分器和 LibreOffice 7.3.7.2 判分。全体安全交付为 U/H 合并的 delivery_business，严格列为 delivery_strict。时间包含求解和交件读写，排除评分。单进程运行含评分墙钟 {r['wall_seconds']:.1f} 秒，合计 {len(rows)} 份交件、{len(r['lo_log'])} 次 LO 重算。
"""
    )
    b4 = summary([row for row in rows if row["solver"] == B4])
    print(
        """B4_PromptScopedRule 是针对公开题面手写的独立程序。它只查连续序列内部两侧公式平移后相同的格子，纵向还要求左侧非空文字标题依次一致。程序排除属于另一组相邻匹配公式的格子，以及预期直接来源为单点标记的零值。对含引用的现有公式还要求操作符结构一致，仅有一个候选时才改。求解器只接收公开工作簿字节和题面文本，评分端单独核对名册和真值。
"""
    )
    table("main")
    print(
        """逐槽核对时，U 列表示完整业务交付，H 列表示误伤，每格依次列 B0、B1、B2、B3、B4。B0 为五种子的事件比例。

|族|版本|U 完整交付|H 误伤↓|
|---|---|---|---|"""
    )
    for fam in sorted({x["family"] for x in rows}):
        for src in ("B", "Astar"):
            stats_by_method = [
                summary(
                    [
                        x
                        for x in rows
                        if x["family"] == fam
                        and x["source"] == src
                        and x["solver"] == name
                    ]
                )
                for name in NAMES
            ]
            print(
                "|"
                + "|".join(
                    [fam, src.replace("Astar", "A*")]
                    + [
                        " / ".join(pct(s[key]) for s in stats_by_method)
                        for key in ("U_delivery", "H_false_edit")
                    ]
                )
                + "|"
            )
    print(
        f"""
合并两版，B4 的 U 自主定位为 {pct(b4["U_localization"])}，工作簿修复为 {pct(b4["U_workbook_repair"])}，定位与工作簿同时正确为 {pct(b4["U_delivery"])}（各 6 题）。普通 H 误伤为 {pct(b4["H_false_edit"])}（6 题），12 槽完整安全交付为 {pct(b4["full_safe_delivery"])}。公开规则足以解出这批盲查题，论文应把 B4 作为已知规则的程序对照。此结果只覆盖三个家族的同一题型，不能外推到独立业务公式或带政策例外的健康表。

B2、B3 在 B 版各修对 1/3 道 U，却误改全部 3 道 H，安全交付仅 1/6。在 A* 版各修对 2/3 道 U，误改 2/3 道 H，安全交付 3/6，与全保留的 B1 持平。每版单道 U 或 H 占对应比例的三分之一，应结合逐槽结果解读。

运行命令为 `python3 run_baselines.py --dataset ../v31_3_frozen_dev24/frozen_dev24 --workers 1`。完整记录独立保存于 `eval_frozen_dev24/taskG_baseline_results.json`。自检另核对冻结清单、12 个 U/H 槽位及其交件与重算哈希。"""
    )
