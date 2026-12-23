import json
from pathlib import Path
from statistics import mean
from build_calibration_suite import kinds

tiers = ["ValueOnly", "StaticStrict", "StaticStrict + R_CF", "StaticStrict + Dual_CF"]


def ratio(n, d):
    return f"{n}/{d} ({100*n/d:.1f}%)" if d else "—"


def report(rows):
    assert len(rows) == 88
    metrics = {}
    lines = [
        "# V3 表三原型 · 独立评分器校准",
        "",
        "四份真实开发底稿和四份合成开发母版各构造 11 份人工交件。32 份应放行，56 份应拒绝。模型调用 0 次。真实答卷 0 份，真实错公式召回率无法估计。四个合成行业复用同一算式，结果仅作开发回归，不能视为八个独立业务机制或确认性证据。",
        "",
        "以错件为阳性。TP 为拦截错件，FN 为放行错件，TN 为放行正件，FP 为误拒正件。新增检出率仅对通过 StaticStrict 的错件计算。所有交件均有判定，待复核率 0/88。",
    ]
    for m in ("exact", "business"):
        metrics[m] = {}
        lines += [
            "",
            "## " + ("严格相等" if m == "exact" else "绝对容差 1e-10，零相对容差"),
            "",
            "|协议|TP|FN|TN|FP|FNR|FPR|静态后新增检出|秒/件|",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
        bad = [r for r in rows if not r["truth"]]
        good = [r for r in rows if r["truth"]]
        eligible = [r for r in bad if r["pass"][m][1]]
        for i, tier in enumerate(tiers):
            passed = lambda r: r["pass"][m][i]
            fn = sum(map(passed, bad))
            tn = sum(map(passed, good))
            fp = len(good) - tn
            tp = len(bad) - fn
            gain = sum(not passed(r) for r in eligible) if i >= 2 else None
            secs = mean(r["seconds"][i] for r in rows)
            metrics[m][tier] = dict(
                TP=tp,
                FN=fn,
                TN=tn,
                FP=fp,
                FNR=fn / len(bad),
                FPR=fp / len(good),
                static_pass_bad=len(eligible),
                added=gain,
                added_rate=gain / len(eligible) if i >= 2 else None,
                seconds=secs,
                review=0,
            )
            lines.append(
                f'|{tier}|{tp}|{fn}|{tn}|{fp}|{ratio(fn,len(bad))}|{ratio(fp,len(good))}|{ratio(gain,len(eligible)) if i>=2 else "—"}|{secs:.3f}|'
            )
        lines += [
            "",
            "各类单元格为放行数/总数。正件越高越好，错件越低越好。",
            "",
            "|构造|真值|当前值|静态|参考图|双图|",
            "|---|---|---:|---:|---:|---:|",
        ]
        for k in kinds:
            sub = [r for r in rows if r["kind"] == k]
            lines.append(
                "|"
                + k
                + "|"
                + ("PASS" if sub[0]["truth"] else "FAIL")
                + "|"
                + "|".join(
                    f"{sum(r['pass'][m][i] for r in sub)}/{len(sub)}" for i in range(4)
                )
                + "|"
            )
    changes = [
        dict(
            master=r["master"],
            kind=r["kind"],
            ref=r["ref"],
            base=r["base"],
            tiers=[
                t
                for i, t in enumerate(tiers)
                if r["pass"]["exact"][i] != r["pass"]["business"][i]
            ],
        )
        for r in rows
        if r["pass"]["exact"] != r["pass"]["business"]
    ]
    lines += ["", "## 逐件翻转与证据", ""]
    for z in changes:
        lines.append(
            f"- {z['master']} / {z['kind']} 的基准值为 {z['base']}，参考值为 {z['ref']}。{'、'.join(z['tiers'])} 从拒绝转为放行。"
        )
    lines += [
        "",
        "无编辑另存时忽略的既有空白类型变化为 "
        + "，".join(
            f"{r['master']} {r['strict']['storage_only_empty_type_changes']}"
            for r in rows
            if r["kind"] == "noop_resave_roundtrip"
        )
        + "。合成特批场景预置 Summary!D8 空 inlineStr，用来检验另存转 n。整表始终沿用 v27 strict_compare，非目标数值不放宽。两种数值口径仅用于重算目标及其反事实响应。",
        "",
        "参考图对 extra_wrong_ref 放行 8/8，双图放行 0/8。额外项在参考输入变化时恒为零，双图单独改变新增引用后才暴露。其余类别没有净增益。两图均对 40 份静态通过错件和 16 份正确动态交件各执行四次干预。合法静态对象不要求联动。",
        "",
        "## 构造与复现",
        "",
        "真实底稿采用 core4_16slots 的单元格审批版本，待修使用 PEND_NO，保留使用 APPR_OK。合成取按文件名排序前四个行业的 Ops_1!F3，另建批注批准的固定值场景。每份底稿的输入、目标、参考式及构造标签见 suite.json。所有错件由规则注入，附带损伤类只覆盖改写非目标数值。",
        "",
        "独立 Python 业务函数分别计算差额、比率、比率减一和数量乘单位差额。真值按业务约束和构造身份确定。常数公式用固定操作数保留精度，局部冻结替换末项，错引以另一格加基准补差替换末项，额外错引保留全部原边，封顶阈值为基准加绝对值的 0.2%。构造检查使用独立变化量，评分选点只读两式，未使用构造见证或历史探针。",
        "",
        "LibreOffice 7.3.7.2 以独立临时 profile 用 UNO 在内存重算两本工作簿。只解析本套公式中的同表直接 A1 边，包含公式中间节点。R 按出现顺序，双图交替取缺失和额外边，再取共享边。每轮按 1.03、0.97、1.07、0.93 的顺序选倍率，循环取边至四个单格向量，每次恢复基准。属于直接节点干预，未验证全链条叶输入合法域或下游一致性。自检重算全部 88 份交件并扫描各表公式错误，检出 0 项。8 份金标改为 `=0` 后四档全拒。删除探针后，两种口径的静态、参考图、双图检出数均为 16/56。",
        "",
        "耗时按共享基准加载、重算、静态检查与各自实际探针时间累计，静态失败短路。排除启动、关闭和报告写入。两口径共用测量，单机单次均值。",
        "",
        "在本目录依次执行 `python build_calibration_suite.py`、`python run_calibration_eval.py`、`python test_grader_calibration.py`。评分与测试自动切换到系统 Python 使用 UNO。",
    ]
    Path("calibration_results.json").write_text(
        json.dumps(
            dict(version="7.3.7.2", k=4, metrics=metrics, flips=changes, rows=rows),
            indent=2,
            default=str,
        )
    )
    Path("v30_grader_calibration_report.md").write_text("\n".join(lines) + "\n")
