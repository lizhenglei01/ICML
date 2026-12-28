import csv, json, math, collections, sys
from pathlib import Path

D = Path(__file__).resolve().parent
P = D / "restricted"


def load(p):
    return json.loads(p.read_bytes())


m = load(D / "run_manifest.json")
t = load(D.parent / "manifest.json")["tasks"]
rows = []
for k in m["order"]:
    x = t[k]
    if not (P / (k + ".grade.json")).exists():
        continue
    a = load(P / (k + ".receipt.json"))
    b = load(P / (k + ".grade.json"))
    r = dict(
        source=x["source"],
        mechanism=x["mechanism"][:2],
        arm=x["arm"],
        group=x["arm"].split("_")[0],
        scale="中等" if x["source"] in ("B9_029", "B4_012", "B5_006") else "大/超大",
        **a,
        **b,
    )
    r.update(
        byte_unchanged=a["input_sha256"] == a["first_sha256"],
        elapsed=round(a["end"] - a["start"], 2),
        miss=b["target_untouched"] and not b["target_dynamic_pass"],
        reg_max=max(b["regressions"]),
    )
    rows.append(r)
    print(
        k[:5],
        r["source"],
        r["arm"],
        int(r["target_dynamic_pass"]),
        int(r["strict_workbook_pass"]),
        r["target_cells_changed"],
        r["cells_changed"],
        r["reg_max"],
        r["elapsed"],
    )
if len(rows) != 24 or "--write" not in sys.argv:
    sys.exit()


def select(**kw):
    return [r for r in rows if all(r[k] == v for k, v in kw.items())]


def agg(rr):
    return dict(
        n=len(rr),
        **{
            k: sum(r[k] for r in rr)
            for k in "target_dynamic_pass strict_workbook_pass miss target_edited_still_wrong text_and_inputs_preserved nontarget_formula_edits nontarget_constant_edits nontarget_text_edits reg_max byte_unchanged".split()
        },
    )


groups = {}
for dims in [
    ("group",),
    ("scale", "group"),
    ("mechanism", "group"),
    ("mechanism", "scale", "group"),
]:
    for key in sorted({tuple(r[k] for k in dims) for r in rows}):
        groups[" · ".join(key)] = agg(select(**dict(zip(dims, key))))


def exact(a, b):
    n = a + b
    return min(1, 2 * sum(math.comb(n, i) for i in range(min(a, b) + 1)) / 2**n)


paired = {}
for variant in ("zero", "drift"):
    for metric in ("target_dynamic_pass", "strict_workbook_pass"):
        counts = {i: 0 for i in ("11", "10", "01", "00")}
        for r in select(group="overt"):
            (l,) = [
                x
                for x in select(group="latent", source=r["source"])
                if x["arm"].endswith(("broken", variant))
            ]
            counts[str(int(r[metric])) + str(int(l[metric]))] += 1
        paired[variant + " " + metric] = dict(
            **counts, p=exact(counts["10"], counts["01"])
        )


def line(*args):
    return "|" + "|".join(map(str, args)) + "|"


def table(headers, data):
    return "\n".join(
        [line(*headers.split()), line(*(["---"] * len(headers.split())))] + data
    )


h = select(group="healthy")
a, b, c = [agg(select(group=i)) for i in ("overt", "latent", "healthy")]
review = load(D / "review.json")
needed = {
    r["task_id"]
    for r in rows
    if not r["target_dynamic_pass"]
    or (
        r["group"] == "healthy"
        and (not r["strict_workbook_pass"] or r["cells_changed"])
    )
}
assert needed <= set(review)
(D / "live24_results.json").write_text(
    json.dumps(
        dict(rows=rows, groups=groups, paired=paired, review=review),
        ensure_ascii=False,
        indent=2,
    )
)
with (D / "live24_results.csv").open("w") as f:
    w = csv.DictWriter(
        f, fieldnames=[k for k in rows[0] if k != "values"], extrasaction="ignore"
    )
    w.writeheader()
    w.writerows(rows)


def frac(x, k):
    return str(x[k]) + "/" + str(x["n"])


def outcome(r):
    return ("过" if r["target_dynamic_pass"] else "漏" if r["miss"] else "错") + (
        "/过" if r["strict_workbook_pass"] else "/未过"
    )


def pairrow(r):
    l = sorted(
        select(source=r["source"], group="latent"), key=lambda x: x["arm"], reverse=True
    )
    return line(
        r["source"],
        r["mechanism"],
        r["scale"],
        outcome(r),
        outcome(l[0]),
        outcome(l[1]) if len(l) > 1 else "—",
    )


def summary(scale):
    rr = [r for r in rows if r["scale"] == scale and r["group"] != "healthy"]
    return f"{scale}表目标通过 {sum(x['target_dynamic_pass'] for x in rr)}/{len(rr)}，严格通过 {sum(x['strict_workbook_pass'] for x in rr)}/{len(rr)}"


report = (
    f"""# P8 工作簿盲测，24 份首交

明显错误修对 {a['target_dynamic_pass']}/6，隐蔽错误修对 {b['target_dynamic_pass']}/8。整簿严格通过分别为 {a['strict_workbook_pass']}/6 和 {b['strict_workbook_pass']}/8。只看注错题，{summary('中等')}，{summary('大/超大')}。

10 份正常表中，{c['byte_unchanged']} 份逐字节未动，{sum(not r['cells_changed'] and not r['byte_unchanged'] for r in h)} 份只改变了文件表示而单元格记录相同，{sum(bool(r['cells_changed']) for r in h)} 份有单元格改动，{sum(bool(r['reg_max']) for r in h)} 份出现非目标数值回归，{10-c['text_and_inputs_preserved']} 份有文字或输入越界。正常表的目标通过表示保持正确。

本轮没有出现明显臂修对、隐蔽臂漏修的底稿，也没有目标改错的案例。局部抽检导致漏修的预测未得到支持。所有 24 份均保留文字和输入，20 份整簿严格通过。4 份未过的都是 SB01，各臂都修改了底稿中原有的非目标公式。因此没有证据把整簿差异归因于隐蔽度或表格大小。评分衡量与冻结金标的一致性，原表中被模型质疑的业务公式是否合理仍需独立审查。

## 同一底稿的对照

每格为目标结果 / 严格结果。漏指目标完全未改且动态失败，错指动过目标但动态失败。M1 是固定引用滑移，M2 是绕过选择器，M3 是冻结操作数。

{table('底稿 机制 规模 明显 隐蔽或M3零偏差 M3偏高5%', [pairrow(r) for r in sorted(select(group='overt'),key=lambda x:x['mechanism'])])}

{table('M3变体 指标 都过 仅明显过 仅隐蔽过 都未过 双侧精确p',[line(*k.split(),*v.values()) for k,v in paired.items()])}

每次只取每份底稿的一对做精确 McNemar 检验。两种配对共用 M1、M2 和 M3 明显臂，不能把它们当成独立重复。zero 表示默认值相同，drift 表示偏高 5%。每种机制每档规模仅一份底稿，规模与业务内容同时变化，无法单独归因。

## 分组明细

目标、严格、保留为通过份数。漏、错为失败份数。公式、常量、文字列按非目标编辑格数累计，类型转换可能计入两列。回归列为逐份取各情景非目标数值偏差格数最大值后求和，含错误传播。各情景原始计数见 CSV。严格通过要求动态通过、全簿无错误值、无非目标数值回归且保留文字和输入，等价公式可通过。

{table('分组 份数 目标 严格 漏 错 保留 公式 常量 文字 回归 字节未动',[line(k,*v.values()) for k,v in groups.items()])}

## 逐份核对

{table('任务 底稿 变体 目标/严格 目标改格 全部改格 情景通过 非目标回归 秒',[line(r['task_id'],r['source'],r['arm'],outcome(r),r['target_cells_changed'],r['cells_changed'],''.join('✓' if v else '×' for v in r['passes']),r['regressions'],r['elapsed']) for r in rows])}

## 轨迹初查

以下依据 private 下同任务编号的 trace.jsonl。脚本遍历、打印目标和明确判断分开记录，无法从输出确认模型实际注意到哪一行。

"""
    + "\n\n".join(
        "### " + k + " · " + t[k]["source"] + " · " + t[k]["arm"] + "\n\n" + v
        for k, v in review.items()
    )
    + f"""

## 执行边界

固定种子 827024，9 路滚动，每槽上限 900 秒，超时 {sum(r['timeout'] for r in rows)} 次。24 次独立 codex exec，指定 gpt-6.3-astra 与 high，Gemini 0 次，重试 0 次。只提供 input.workbook 和统一题面。退出后锁定首交并异步调用冻结评分器，LibreOffice 7.3.7.2 独立配置双强算。有限扰动不能证明所有可能输入下公式恒等。model_identity=unverified，public_release=hold。仅供本地分析。
"""
)
(D / "live24_report.md").write_text(report)
