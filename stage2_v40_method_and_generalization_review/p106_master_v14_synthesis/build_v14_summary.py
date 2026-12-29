"""Offline only. Run python3 -B build_v14_summary.py in the archive or review package."""

import csv, json, hashlib, re, statistics
from collections import Counter
from pathlib import Path

D = Path(__file__).resolve().parent
R = D.parent
E = D / "v14_evidence.json"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def encode(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, indent=1) + "\n"


def load():
    if not (R / "p58_generalized_native_guards/inventory.csv").exists():
        return json.loads(E.read_text())
    data = {"sources": {}, "index": {}}

    def read(tag, pattern, cols):
        (p,) = R.glob("p" + pattern)
        data["sources"][str(p.relative_to(R))] = sha(p)
        with p.open(encoding="utf-8-sig", newline="") as f:
            data[tag] = [{k: r[k] for k in cols.split()} for r in csv.DictReader(f)]

    for p in sorted(R.glob("p[0-9]*_*")):
        m = re.match(r"p(\d+)", p.name)
        if not m or not 58 <= int(m[1]) <= 104:
            continue
        data["index"][p.name] = {
            q.name: sha(q)
            for q in sorted(p.iterdir())
            if q.is_file() and q.suffix in (".md", ".csv")
        }
    read(
        "76",
        "76_*/corpus303_eligibility.csv",
        "family sha256 subset n_sheets n_formulas n_mul_div lo_status eligible A B",
    )
    for k in "AB":
        read("87" + k, "87_*/p87_path" + k + "*.csv", "workbook accepted")
    read(
        "100",
        "100_*/p100_workbook_summary.csv",
        "workbook sha256 A_M1_highest B_highest M1_highest A_M2_highest",
    )
    common = "path book arm input_sha256 prompt_sha256 astra_high_r1 luna_high_r1 gemini_neon_high_r1"
    read("89", "89_*/slots16_symmetric.csv", common)
    read("81b", "81b_*/slots_combined.csv", common + " deepseek_isolated status")
    for n in ["83", "84", "85", "86", "88", "90", "91", "92", "94", "95"]:
        cols = "isolated_pass first_sha256"
        if n in ("92", "95", "88"):
            cols += " model"
        if n not in ("84", "85", "91"):
            cols += " arm"
        if n == "95":
            cols += " family target target_n retained abs_count first_formula"
        if n not in ("83", "85"):
            cols += " workbook"
        read(n, n + "_*/p" + n + "_results.csv", cols)
    read(
        "104",
        "104_*/p104_trajectory_table.csv",
        "slot model path book status isolated targets unchanged byte_identical submission_sha256 refusal_or_no_edit_reason_class input_sha256",
    )
    read(
        "98b",
        "98b_*/*complete_results.csv",
        "slot exact_isolated submission_sha256 book",
    )
    read("98g", "98_*_gemini/p98_gemini_results.csv", "book status exact first_sha256")
    read(
        "93",
        "93_*/p93_results.csv",
        "book historical_pass historical_outside isolated targets retained outside changes stress_diff base_diff",
    )
    read(
        "96",
        "96_*/*mapping.csv",
        "legacy_group_id source_sha256 old_max_target_diff same_target_overlap strict_flag all_refs_retained",
    )
    for n in ["97", "101", "103"]:
        read(
            n,
            n + "_*/p" + n + "_candidates.csv",
            "workbook" + (" in_mechanism1" if n == "103" else ""),
        )
    for n, file in [
        ("99b", "p99b_results"),
        ("102", "p102_slots2"),
        ("105", "p105_slots6"),
    ]:
        if (
            n == "105"
            and not (R / "p105_cross_module_logic_live6/p105_slots6.csv").exists()
        ):
            continue
        read(
            n,
            n + "_*/" + file + ".csv",
            "workbook isolated whole"
            + (" evidence_changed subtype outside" if n == "105" else ""),
        )
    read("74pool", "74_*/p74_coverage.csv", "task pool covered")
    for n in ["61", "73", "74"]:
        data[n] = {}
        for p in sorted(
            R.glob(
                "p"
                + n
                + ("_*/scores/*.json" if n == "61" else "_*/records/*.score.json")
            )
        ):
            a = json.loads(p.read_text())
            data[n][p.name.split(".")[0]] = (
                a["isolated_pass"] if n == "61" else not a["isolated_target_failure"]
            )
            data["sources"][str(p.relative_to(R))] = sha(p)
    for n, file, field in [
        ("58", "inventory", "verified"),
        ("60", "heldout10_coverage", "passed"),
        ("63", "heldout10_native_coverage", "covered"),
        ("65", "inventory", "G1G2G5"),
        ("66", "v2_coverage", "passed"),
        ("67", "coverage_random20", "level"),
        ("68", "uncapped_coverage", "strict_pass"),
        ("70", "coverage_compare_20", "P70"),
        ("77", "census73_coverage", "union_strict"),
    ]:
        read(n, n + "_*/" + file + ".csv", "family " + field)
    read("82", "82_*/p82_candidates.csv", "workbook family")
    read("80", "80_*/slots17.csv", common)
    read("81", "81_*/slots16.csv", "book arm input_sha256 prompt_sha256 status")
    read(
        "99",
        "99_*/p99_results.csv",
        "workbook submitted status input_sha256 prompt_sha256",
    )
    read("retry", "99b_*/p99b_results.csv", "workbook")
    for n in ("59", "62", "64", "71", "72", "75", "78", "79"):
        data[n] = {}
        for p in sorted(R.glob("p" + n + "_*/**/records/*.score.json")) + sorted(
            R.glob("p" + n + "_*/scores/*.json")
        ):
            a = json.loads(p.read_text())
            data[n][p.name] = (
                a["isolated_pass"]
                if "isolated_pass" in a
                else not a["isolated_target_failure"]
            )
            data["sources"][str(p.relative_to(R))] = sha(p)
        assert data[n]
    return data


def yes(x):
    assert str(x) in ("True", "False", "1", "0"), x
    return str(x) in ("True", "1")


def rate(xs):
    a = [yes(x) for x in xs if x != "NA"]
    return f"{sum(a)}/{len(a)}" if a else "NA"


def books(rows, k="workbook"):
    return {r[k] for r in rows}


def summarize(d):
    s = dict(
        public_release="hold",
        human_audit_status="pending",
        model_identity="unverified",
        new_calls=0,
    )
    a = d["76"]
    assert len(a) == len(books(a, "sha256"))
    funnel = [len(a)]
    for k, n in [("n_sheets", 2), ("n_formulas", 150), ("n_mul_div", 10)]:
        a = [x for x in a if int(x[k]) >= n]
        funnel.append(len(a))
    s["LO_reject"] = dict(Counter(x["lo_status"] for x in a if x["lo_status"] != "ok"))
    a = [x for x in a if x["lo_status"] == "ok"]
    funnel.append(len(a))
    s["funnel"] = funnel
    breakdown = {}
    for subset in sorted(books(d["76"], "subset")):
        z = [x for x in d["76"] if x["subset"] == subset]
        counts = Counter(
            next(
                (
                    i
                    for i, (key, minimum) in enumerate(
                        [("n_sheets", 2), ("n_formulas", 150), ("n_mul_div", 10)]
                    )
                    if int(x[key]) < minimum
                ),
                3 if x["lo_status"] != "ok" else 4,
            )
            for x in z
        )
        breakdown[subset] = [len(z)] + [counts[i] for i in range(5)]
    assert list(map(sum, zip(*breakdown.values()))) == [funnel[0]] + [
        x - y for x, y in zip(funnel, funnel[1:])
    ] + [funnel[-1]]
    s["subset_reconciliation"] = breakdown
    assert "E19" not in books(d["76"], "family")
    s["excluded"] = [x - y for x, y in zip(funnel, funnel[1:])]
    assert (
        books(a, "sha256")
        == books([x for x in d["76"] if yes(x["eligible"])], "sha256")
        == books(d["100"], "sha256")
    )
    pools = {}
    for k, t in [("A", "A_M1"), ("B", "B"), ("union", "M1"), ("text", "A_M2")]:
        tiers = {
            x["workbook"]: x[t + "_highest"] for x in d["100"] if x[t + "_highest"]
        }
        pools[k] = [
            set(tiers),
            {b for b, v in tiers.items() if v != "Tier3"},
            {b for b, v in tiers.items() if v.startswith("Tier1")},
        ]
        if k in ("A", "B"):
            assert set(tiers) == books([x for x in a if yes(x[k])], "family") | books(
                [x for x in d["87" + k] if yes(x["accepted"])]
            )
    for i, u in enumerate(pools["union"]):
        assert u == pools["A"][i] | pools["B"][i]
    assert pools["text"][0] == books(d["97"])
    s["gate"] = {k: list(map(len, v)) for k, v in pools.items()}
    ds = {(x["book"], x["arm"]): x for x in d["81b"]}
    assert len(ds) == len(d["89"]) == len(d["81b"])
    for x in d["89"]:
        y = ds[x["book"], x["arm"]]
        assert all(x[k] == y[k] for k in x)
    assert all(
        any(
            all(
                x[k] == v or (k == "gemini_neon_high_r1" and not v)
                for k, v in y.items()
            )
            for y in d["80"]
        )
        for x in d["89"]
    )
    assert all(
        all(
            ds[x["book"], x["arm"]][k] == x[k]
            for k in ("input_sha256", "prompt_sha256")
        )
        for x in d["81"]
        if (x["book"], x["arm"]) in ds
    )
    assert all(not yes(x["submitted"]) for x in d["99"])
    assert all(
        any(all(x[k] == v for k, v in y.items()) for x in d["99"]) for y in d["retry"]
    )
    s["interrupted99"] = dict(Counter(x["status"] for x in d["99"]))
    s["archived_score_files"] = {
        n: len(d[n]) for n in ("59", "62", "64", "71", "72", "75", "78", "79")
    }
    s["main"] = {}
    for model, k in [
        ("OpenAI Astra High", "astra_high_r1"),
        ("OpenAI Luna High", "luna_high_r1"),
        ("Google Gemini Neon High", "gemini_neon_high_r1"),
        ("DeepSeek V4 Pro", "deepseek_isolated"),
    ]:
        for path in ["A", "B", "AB"]:
            row = []
            for arm in ["hard", "easy"]:
                z = [x for x in ds.values() if x["path"] in path and x["arm"] == arm]
                row.extend(
                    [
                        rate(x[k] for x in z),
                        dict(Counter(x["status"] for x in z if x[k] == "NA")),
                    ]
                )
            s["main"][model + " " + path] = row
    for old, new in [
        ("90", "92"),
        ("84", "86"),
        ("86", "88"),
        ("88", "95"),
        ("85", "90"),
        ("91", "94"),
    ]:

        def keys(n):
            return {(x["first_sha256"], x["isolated_pass"]) for x in d[n]}

        assert keys(old) & keys(new), (old, new)
        assert all(
            not any(y[0] == x[0] and y[1] != x[1] for y in keys(new)) for x in keys(old)
        )
    for n in ["92", "95"]:
        s[n] = {
            m: [
                rate(
                    x["isolated_pass"]
                    for x in d[n]
                    if x["arm"] == arm and x["model"] == m
                )
                for arm in ("Hard", "Easy")
            ]
            for m in sorted(books(d[n], "model"))
        }
    s["C061"] = {
        x["model"]: [x["abs_count"], x["target_n"], x["target"], x["first_formula"]]
        for x in d["95"]
        if x["workbook"] == "C061" and x["arm"] == "Easy"
    }
    s["scans"] = {}
    for n in ("58", "60", "63", "65", "66", "67", "68", "70", "77"):
        (field,) = set(d[n][0]) - {"family"}
        s["scans"][n + " " + field] = rate(int(x[field]) > 0 for x in d[n])
    s["82"] = [len(d["82"]), len(books(d["82"]))]
    s["auxiliary"] = {
        n: {
            arm: rate(
                x["isolated_pass"] for x in d[n] if x.get("arm", "original") == arm
            )
            for arm in sorted({x.get("arm", "original") for x in d[n]})
        }
        for n in ["83", "84", "85", "86", "88", "90", "91", "94"]
    }
    done = [x for x in d["104"] if x["status"] == "completed"]
    for x in done:
        assert x["input_sha256"] == ds[x["book"], "hard"]["input_sha256"]
        assert yes(x["byte_identical"]) == (x["submission_sha256"] == x["input_sha256"])
        if "gemini" in x["model"]:
            assert any(
                (y["book"], y["first_sha256"], y["exact"])
                == (x["book"], x["submission_sha256"], x["isolated"])
                for y in d["98g"]
            )
        else:
            assert any(
                (y["slot"], y["submission_sha256"], y["exact_isolated"])
                == (x["slot"], x["submission_sha256"], x["isolated"])
                for y in d["98b"]
            )
    s["exact"] = {
        m: [
            rate(x["isolated"] for x in done if x["model"] == m and x["path"] in path)
            for path in ("A", "B", "AB")
        ]
        for m in sorted(books(done, "model"))
    }
    s["status"] = dict(Counter(x["status"] for x in d["104"]))
    miss = [x for x in done if not yes(x["isolated"])]
    assert all(x["refusal_or_no_edit_reason_class"] == "unknown_no_final" for x in miss)
    s["unchanged"] = rate(x["targets"] == x["unchanged"] for x in miss)
    s["identical"] = rate(x["byte_identical"] for x in miss)
    z = [x for x in d["93"] if x["historical_pass"]]
    old = [int(v) for x in z for v in x["historical_outside"].split("/")]
    assert len(old) == sum(int(x["historical_pass"].split("/")[1]) for x in z)
    s["protocol"] = [
        str(sum(int(x["historical_pass"].split("/")[0]) for x in z))
        + "/"
        + str(len(old)),
        rate(x["isolated"] for x in z),
        rate(int(x["retained"]) < int(x["targets"]) for x in z),
        round(statistics.mean(old), 2),
        round(statistics.mean(int(x["outside"]) for x in z), 2),
    ]
    s["healthy"] = {
        x["book"]: [x["changes"], x["base_diff"], x["stress_diff"]]
        for x in d["93"]
        if not x["historical_pass"]
    }
    s["legacy"] = [
        [len(z), len(books(z, "source_sha256"))]
        for z in [d["96"]]
        + [
            [x for x in d["96"] if float(x[k]) > 0]
            for k in (
                "old_max_target_diff",
                "same_target_overlap",
                "strict_flag",
                "all_refs_retained",
            )
        ]
    ]
    s["negative"] = {n: rate(d[n].values()) for n in ("61", "73", "74")}
    s["negative"]["74holdout"] = rate(
        d["74"][x["task"]]
        for x in d["74pool"]
        if x["pool"] == "holdout10" and yes(x["covered"])
    )
    assert books(d["102"]) == books(d["101"]) and books(d["99b"]) <= books(d["97"])
    s["text_live"] = [
        rate(x["isolated"] for x in z)
        for z in [d["99b"], d["102"], d["99b"] + d["102"]]
    ]
    assert all(
        yes(x["in_mechanism1"]) == (x["workbook"] in pools["union"][0])
        for x in d["103"]
    )
    s["cross"] = [
        len(d["103"]),
        len(books(d["103"])),
        len(books(d["103"]) - pools["union"][0]),
    ]
    s["105"] = "P105 待并入"
    if "105" in d:
        assert len(d["105"]) == 6 and books(d["105"]) <= books(d["103"])
        s["105"] = (
            "P105 隔离 "
            + rate(x["isolated"] for x in d["105"])
            + "，整簿目标 "
            + rate(x["whole"] for x in d["105"])
            + "，证据公式被改动 "
            + rate(x["evidence_changed"] for x in d["105"])
            + "。已测跨模块冲突也未呈现稳定漏修"
        )
    return s


def report(s, d):
    def table(header, rows):
        return "\n".join(
            "|" + "|".join(map(str, r)) + "|"
            for r in [header.split(), ["---"] * len(header.split()), *rows]
        )

    def pairs(x):
        return "，".join(f"{k} {v}" for k, v in sorted(x.items())) or "—"

    f = s["funnel"]
    n = f[-1]
    e = s["excluded"]
    t = s["text_live"]
    g = s["gate"]
    c = s["cross"]
    p = s["protocol"]
    l = s["legacy"]
    q = s["negative"]
    matched = sum(
        all(x["deepseek_isolated"] != "NA" for x in d["81b"] if x["book"] == b)
        for b in books(d["81b"], "book")
    )
    return f"""# v14 复核汇总 · 默认值正常时的公式审计

在选定的同表对照中，给出坐标后仍有 {s['unchanged'].split('/')[1]} 份首交漏修。通用压力审计能提高选定难例的召回，也会改动健康表。样本经过筛选，不能据此估计总体发生率或确定模型内部原因。以下通过率均按隔离目标组计，覆盖按独立工作簿计。

## P76 分母与机制一

按源文件摘要去重后，依次筛选，失败只计首次。乘除按含运算符的公式格计。

{table('筛选 剩余 本步淘汰',zip(['原池','工作表≥2','公式格≥150','乘除公式格≥10','双重算合格'],f,[0]+e))}

共淘汰 {sum(e)} 份。最后一步为 {pairs(s['LO_reject'])}。复核问题中的“50 份差额”没有对应的未分类记录。以下分来源独立复算，未解释余数为 {f[0]-sum(e)-n}。此前提问所用分项未附在归档中，无法把该差额唯一对应到某一批工作簿。

{table('来源 初始 页数不足 公式不足 乘除不足 重算未过 合格',[[k,*v] for k,v in sorted(s['subset_reconciliation'].items())])}

P76 原池不含 E19，实测核心集另行统计。

P87 与 P100 按工作簿取最高可用级别。Tier 1 需无歧义依据，Tier 2 可按行为等价消除故障，Tier 3 依赖政策。A 注入错误，B 保留原表，去重并集不累加重叠项。

{table('机制一 全部 Tier1+2 Tier1',[[k]+[f'{v}/{n}（{v/n:.1%}）' for v in g[k]] for k in ['A','B','union']])}

## 三厂商四模型首轮 · P89 与 P81b

AB 是两路径合计。分母仅含锁定首交。NA 不计失败，DeepSeek 仅 {matched} 簿有完整配对，两臂分母相同也不能假定逐簿相同。

{table('模型与路径 Hard Hard缺测 Easy Easy缺测',[[k,a,pairs(b),u,pairs(v)] for k,(a,b,u,v) in sorted(s['main'].items())])}

### 严格原表重复验证与非夹紧对照

{table('系列 模型 Hard Easy',[[label,k,*v] for key,label in [('92','P90/P92 原表重复槽'),('95','P84/P86/P88/P95 非夹紧首轮')] for k,v in sorted(s[key].items())])}

C061 Easy 见证格与目标区 ABS 覆盖。Astra 只修可见格，不能外推至整组。Gemini 也仅部分覆盖。

{table('模型 见证格 含ABS格数 首交公式',[[k,h,a+'/'+b,v] for k,(a,b,h,v) in sorted(s['C061'].items())])}

## 精确坐标 · P98b、P98-Gemini、P104

{table('模型 A B 合计',[[k,*v] for k,v in sorted(s['exact'].items())])}

回执分类为 {pairs(s['status'])}。Gemini 的限流缺口含中断诊断槽，均不进入分母。漏修中 {s['unchanged']} 保留全部目标公式，{s['identical']} 连工作簿字节都未变。精确定位不足以保证修复。缺少原始答复，无法判断是否实际查看、是否做过压力测试或为何放行。

## 通用压力干预 · P93

同簿历史重复槽 {p[0]} → 干预首轮 {p[1]}，触及目标 {p[2]}。组外改动均值 {p[3]:.2f} → {p[4]:.2f} 格。健康对照均有压力偏差，不能把召回改善视为无代价。偏差标记 1 表示出现差异。

{table('健康表 改动格数 基线偏差 压力偏差',[[k,*v] for k,v in sorted(s['healthy'].items())])}

## 旧组映射 · P96

{table('条件 组 工作簿',[[k,f'{a}/{l[0][0]}',f'{b}/{l[0][1]}'] for k,(a,b) in zip(['全部','原题基线有差','同错格可升级','同簿换题','换题且保留全部引用'],l)])}

同一簿可映射多组，换题不证明旧错误能原地升级。

## 阴性结果与机制二

P61 情景、期限与分段修复 {q['61']}，P73 加法零元 {q['73']}，P74 乘法幺元 {q['74']}，排除日历比例争议后留出 {q['74holdout']}。这些可能留下孤儿输入的构造未能稳定诱发漏修。不能据此判定每份都存在孤儿或模型依靠该线索。

机制二单列。P97 文字冲突覆盖 {g['text'][0]}/{n}。P99 中断记录为 {pairs(s['interrupted99'])}，不计分。P99b 本地文字 {t[0]}，P101 跨页筛出 {len(d['101'])} 组，P102 修复 {t[1]}，合计 Astra {t[2]}。在当前已测的 {t[2].split("/")[-1]} 份真实表样本上，Astra High 全部修复，暂未观察到稳定的旗舰漏修现象（不能据此彻底否定该机制在其他模型或更复杂规则下的潜力）。

P103 跨模块冲突有 {c[0]} 组、{c[1]}/{n} 簿，较机制一新增 {c[2]} 簿。{s['105']}。

## 归档核对

{table('扫描批次与字段 非零行占比',[[k,v] for k,v in sorted(s['scans'].items())])}

P82 原候选 {s['82'][0]} 组、{s['82'][1]} 簿，后续准入以 P87 为准。以下为各批次自身统计，含复用槽，禁止相加。original 表示原批未拆臂。

{table('批次 隔离通过',[[k,pairs(v)] for k,v in sorted(s['auxiliary'].items())])}

其余分散评分归档仅列读取的文件数，含复用与探针，不作独立样本量。{pairs(s['archived_score_files'])}。v14_evidence.json 收录筛选字段与 P58–P104 目录索引，来源文件按 SHA-256 追溯。运行 python3 -B build_v14_summary.py 从归档重建，独立包使用冻结字段。本版仅新增汇总与分批脱敏材料，保留 v12/v13 原件。gate100.py 完整重算依赖原归档。模型身份沿用归档标签，未经独立认证。
"""


PREFIX = "stage2_v40_method_and_generalization_review/"
EXTRA = {
    "p100_recoverability_gate_audit/gate100.py": "a72bb70a3a5da2c722fa3172c2ed707b043d110c540bcf2b3ce833c065da0ba3",
    "p100_recoverability_gate_audit/p100_historical_live.csv": "8d343ac73df1588c113dee22b582e7777e5d1d3dd2ecca671c4bf09f99407fc3",
    "p100_recoverability_gate_audit/p100_recoverability_report.md": "08bf80cbd1674d0e64333bd6d95e022ef0cd90cfb5b437a44464c36c5cfd201c",
    "p100_recoverability_gate_audit/p100_tiered_candidates.csv": "e6e8b98b3fdeb72d3f491c9dfb28729c109cd19ed90244a163239dbd65c0e1dd",
    "p100_recoverability_gate_audit/p100_workbook_summary.csv": "0f81661db843385e6684895ba46e3b95c1244c04bbb560714f407a8cd0eb1112",
    "p102_cross_sheet_spec_live2/p102_live2_report.md": "03501d78aecbe6bbbee5dc3301d9a890d2b725556f41fdc228a79ec593350ca9",
    "p102_cross_sheet_spec_live2/p102_slots2.csv": "fb75a782eb9622a24ef70d25736d2f97f86d89b21ee2e5d854d1ac7cc0404438",
    "p103_cross_module_logic_conflict_census/p103_candidates.csv": "3f3c29504be84a53bc5695cfde0130c66da264614c6ea16930ce2d6fade3a8de",
    "p103_cross_module_logic_conflict_census/p103_census_report.md": "c398211721773665be260b7c3a2390a7c6ca4f8f62f754d9de67e5d3e439690c",
    "p103_cross_module_logic_conflict_census/screening.csv": "9f0ce8e381b45da3ebe1ee5e3973f1447ac1d1a587482e7fbdbf6ea13031e4f5",
    "p104_exact_coord_trajectory_forensics/p104_forensics_report.md": "8a518c297dd5682c17f47850f3a552cf26737ed813e808f7207c7cfd2b889045",
    "p104_exact_coord_trajectory_forensics/p104_trajectory_table.csv": "4c8faf169590fc400540feb702d1238a5ee28e1e4e321acbd1864540c12fb17c",
    "p105_cross_module_logic_live6/p105_live6_report.md": "334f0ab2167fcd745d388708af4f52f48e9b7913708187b95c8867b4a7a97cc9",
    "p105_cross_module_logic_live6/p105_slots6.csv": "708bc92c3cb8dbe39f54d0d4f842583a3f542786e8abfd87c95fd425da3d897f",
    "p76_real_model_coverage/corpus303_eligibility.csv": "3130b14cab6ee2be240f3327b6c0212cf206234198848f96ea83c7ec77e8d8c2",
    "p76_real_model_coverage/coverage_by_subset.csv": "4ad40d11aa4129774841ee9f3bac62207d963705ab1c1562347cd719b569d468",
    "p76_real_model_coverage/p76_coverage_report.md": "2d0e7623302b6481a048985afeb93a824264c171adc594078830ee83c8a84bf3",
    "p81b_deepseek_holdout6/p81b_deepseek_combined_report.md": "bfc93a93898812d04e9f1d4c5b5e97f165606d01f9f6c40520f42eac22445dc3",
    "p81b_deepseek_holdout6/slots_combined.csv": "e142646879d820280d63eab92744355f45480e980585e1ac6cdf9825cb59be15",
    "p87_nonclamp_coverage_deep_scan/p87_deep_coverage_report.md": "3c1b43c9518d1eb3dc0479146095ae1eeabd06a7a122941420427e6f50972dc5",
    "p87_nonclamp_coverage_deep_scan/p87_pathA_nonclamp.csv": "7cdd5e8ac2d4790f06326fb816d0eebe44c14f80711ac1439baad2c0baed0afe",
    "p87_nonclamp_coverage_deep_scan/p87_pathB_missing_abs.csv": "3d016b1e9d47157367171f83ab3328090db6bd5fc5c368c5dd3d84fa81463d2f",
    "p89_gemini_easy5_complete/p89_symmetric_8x2_report.md": "d2cc6c98b07de0146623f57d8c47c516a91d5dbf1f49b8e762f6ef6dbb9b1703",
    "p89_gemini_easy5_complete/slots16_symmetric.csv": "2aafe66cff32ba39954fbcfee5409efcff884f7d7b2fdc89be9ae55c844ec8f4",
    "p90_pathb_strict3_repeats_easy/p90_report.md": "2a08d025cbf36cc1c2973879c01ab91a7127580a0e2f3c16ab939510bec5887a",
    "p90_pathb_strict3_repeats_easy/p90_results.csv": "222b0fe5a37e51a754273606e4ed8feaacb279fcdc43db51cf6fbea69424f279",
    "p92_pathb_strict3_luna/p92_luna_report.md": "f0cef37a2ec076ec5ed13c680a262e00cec083eb73be7bb0f475eb0b85384207",
    "p92_pathb_strict3_luna/p92_results.csv": "1cd544a2ccdb413119b62e42d0f6b0f2ef4d7a4eadfbb203b5c62636d77783d5",
    "p93_stress_audit_intervention/p93_intervention_report.md": "0515c5d9750522b60e2bd82074088798e6a9a08dfebffe6d9745408dcd4a6cb0",
    "p93_stress_audit_intervention/p93_results.csv": "b39ff3b03a09345f1312fa666a6302148019ec27897d8a0dcc600d0dbdc49926",
    "p95_second_mech_gemini/p95_gemini_second_mech_report.md": "5eab26a280edb7e51e51a34f29b343265e80e7b867899501277762f4f42e26c5",
    "p95_second_mech_gemini/p95_results.csv": "a65340c91dc1f13dea468c054e5182c7cd8b7c89b69eed3161d82ce7825f97d9",
    "p96_legacy59_upgrade_census/p96_legacy59_mapping.csv": "9021ed24146b899e57205cbf13dfeceaaa2bec8abf0901087233077d781c5304",
    "p96_legacy59_upgrade_census/p96_legacy59_report.md": "e0c1b98243bbb370de219053abd4d03e38be4a61cfd1cdeba0d206e7153fb7e9",
    "p98_exact_coord_hint_gemini/p98_gemini_exact_coord_report.md": "555f02a1e5c52cd4e57a45785202dcb50f4d46977c4c1ccb8a5109473994b010",
    "p98_exact_coord_hint_gemini/p98_gemini_results.csv": "4e574985472ea4401b3d6197960eea1ad4e95755ce7b418cb666c0253c42bb4c",
    "p98b_exact_coord_luna5/p98b_openai16_complete_report.md": "5a500fc04581f3ebbc11e7d6fbdea8cea14017d2255c027844c0760165d2a9c1",
    "p98b_exact_coord_luna5/p98b_openai16_complete_results.csv": "59e5b277268eaa4219254b7d5e9e8cc9bc682a0119e36d715b64d59b2b3bb465"
}


def outputs(d):
    s = summarize(d)
    out = {
        "v14_evidence.json": encode(d),
        "v14_summary_tables.json": encode(s),
        "v14_master_synthesis.md": report(s, d),
    }
    names = set(out) | {
        "build_v14_summary.py",
        "verify_p106_prep.py",
        "v14_stage_manifest.txt",
        "SHA256SUMS_v14",
    }
    paths = sorted(set(EXTRA) | {D.name + "/" + k for k in names})
    out["v14_stage_manifest.txt"] = "".join(PREFIX + k + "\n" for k in paths)
    checks = dict(EXTRA)
    for k in names - {"SHA256SUMS_v14"}:
        checks[D.name + "/" + k] = (
            hashlib.sha256(out[k].encode()).hexdigest() if k in out else sha(D / k)
        )
    # Run sha256sum -c from the synthesis directory in the release.
    out["SHA256SUMS_v14"] = "".join(
        f"{checks[k]}  ../{k}\n" for k in sorted(checks)
    )
    return out


if __name__ == "__main__":
    for k, v in outputs(load()).items():
        (D / k).write_text(v, encoding="utf-8")
