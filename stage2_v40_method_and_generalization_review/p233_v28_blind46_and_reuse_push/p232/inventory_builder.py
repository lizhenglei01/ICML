"""Offline census. Only main writes the three derived files."""

import csv, json, hashlib, io, re, itertools
from pathlib import Path
from collections import Counter, defaultdict

D = Path(__file__).resolve().parent
P = D.parent


def sha(b):
    return hashlib.sha256(b).hexdigest()


def build():
    inputs = {}

    def read(pattern):
        (p,) = P.glob(pattern)
        assert not any(s.startswith("p217") for s in p.parts)
        b = p.read_bytes()
        inputs[pattern] = sha(b)
        return b.decode("utf-8-sig")

    def rows(g):
        return list(csv.DictReader(io.StringIO(read(g))))

    def js(g):
        return json.loads(read(g))

    ix = rows("p231_*/source_index.csv")
    base = rows("p231_*/five_source_base_inventory.csv")
    bysha = {x["sha256"]: x for x in ix}
    ids = {x["id"]: x for x in ix}
    books = {}

    def put(t, s, x):
        books[t] = (s, x["sha256"], x["signature"])

    for x in rows("p11_mit*/workbook_pool.csv"):
        put(x["family"], "GitHub/MIT", dict(x, signature=x["formula_signature"]))
    for t in ["B9_014", "C018", "G018"]:
        import openpyxl, warnings

        p = P.parents[1] / js("p11_mit*/private/" + t + ".json")["local_file"]
        assert "p217" not in str(p).lower()
        b = p.read_bytes()
        assert sha(b) == books[t][1]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            w = openpyxl.load_workbook(io.BytesIO(b), read_only=True, keep_links=False)
            fs = {
                (s.title, c.coordinate): c.value
                for s in w
                for row in s
                for c in row
                if c.data_type == "f"
            }
            w.close()
        books[t] = (*books[t][:2], sha(str(sorted(fs.items())).encode()))
    for x in rows("p146_*/p146_harvest_inventory.csv"):
        if x["new_id"] in ("N002", "N018", "N019", "N028"):
            put(x["new_id"], "SB2V", bysha[x["sha256"]])
    for k, x in ids.items():
        if re.fullmatch("X[0-9]{3}", k):
            put(k, "GitHub/External", x)
        if k.startswith("GOLD"):
            put(k.replace("GOLD", "SB2V"), "SB2V", x)
        if k.startswith("P214_"):
            put(k, "GitHub/P214", x)
    put("Enron315", "Enron", ids["Enron315"])
    aliases = {
        "S022": "SB2V021",
        "M_cbc1": "P214_cbc147b3c3bed5aa",
        "I_81ee": "P214_81eeccb6ecf04fe7",
    }
    alt = {}
    sb = js("p211_*/sb2v_247_mapping.json")["files"]
    for x in rows("p211_*/sb2v_247_mapping.csv"):
        if x["category"] == "Debugging":
            t = x["id"]
            put(t, "SB2V", sb[x["golden"]])
            alt[t] = sb[x["input"]]
    for x in js("p211_*/wtm_full_inventory.json")["rows"]:
        t = "Backward_EnronFuse." + str(x["task"])
        if x["role"] == "expected":
            put(t, "WTM", x)
        else:
            alt[t] = x
    legacy = defaultdict(dict)
    scores = {
        r["uid"]: r["AutoCleanDynamic-Full"]
        for r in rows("p1_auto*/auto_grader_ablation.csv")
    }
    suites = {
        "tierL2": "MIT L2",
        "p0b_r1": "MIT R1",
        "sb2v": "SB2V",
        "wtm_10clusters_40slots": "WTM",
    }
    for x in rows("p0_gpt88*/five_way_ablation.csv"):
        uid = x["uid"]
        _, m, s, t = uid.split("/")
        if s in suites:
            legacy[suites[s], t.rsplit("_", 1)[0]][m, x["state"]] = (
                scores.get(uid, "") or "-"
            )
    arms = "CKUH"
    totals = defaultdict(Counter)
    providers = defaultdict(list)
    detail = []
    for r in rows("p140b_*/*rq1_table1.csv"):
        if r["basis"] != "planned":
            continue
        s, m = r["source"], r["provider"]
        providers[s].append(m)
        for a in arms:
            v = [d.get((m, a), "-") for (su, t), d in legacy.items() if su == s]
            n = len(v) - v.count("-")
            assert n == int(r[a + "_eval"]) and len(v) == int(r["planned_groups"])
            c = dict(
                valid=n,
                planned=len(v),
                missing=len(v) - n,
                passed=v.count("1"),
                submitted=int(r[a + "_submitted"]),
            )
            totals[m, a].update(c)
            detail.append(dict(source=s, model=m, state=a, **c))
    out = []

    def add(pool, t, f, **kw):
        s, h, sig = books[f]
        assert sig, (t, f)
        a = alt.get(t, {})
        out.append(
            dict(
                pool=pool,
                task_id=t,
                family=f,
                source=s,
                sha256=h,
                signature=sig,
                benchmark_input_sha=a.get("sha256", ""),
                benchmark_input_signature=a.get("signature", ""),
                **kw,
            )
        )

    for (s, t), d in sorted(legacy.items()):
        f = t.rsplit("_", 2)[0] if s == "MIT R1" else t
        add(
            "four",
            t,
            f,
            suite=s,
            **{m: "".join(d.get((m, a), "-") for a in arms) for m in providers[s]},
        )
    hist = defaultdict(list)
    targets = {}
    stages = "162 165 170 172 176 179 185 189 190 192 194 195 201 204 209 209b 218 221 223 224".split()
    for p in stages:
        for x in rows(
            "p162_*/live*/*summary.csv" if p == "162" else "p" + p + "_*/*slots.csv"
        ):
            v = x["version"]
            if not v.startswith("V"):
                continue
            t = x.get("task", "N002")
            f = aliases.get(t, t)
            m = "Astra" if x["model"].startswith("gpt") else "Gemini"
            ok = x["status"] == "submitted"
            val = (
                x.get("target_4env_pass", x.get("target_all4env_pass"))
                + x["whole_book_ok"]
                if ok
                else "--"
            )
            assert val in ("00", "10", "11", "--", "01"), (p, t, val)
            hist[f].append(
                dict(stage=p, task=t, model=m, version=v, status=x["status"], score=val)
            )
            if p in ("172", "176", "179") and v == "V0_Hidden":
                targets[f] = json.loads(x["targets"])
    models = ["Astra", "Gemini"]
    full = []
    paired = []
    both = []
    for f, events in sorted(hist.items()):
        states = {}
        for m in models:
            vals = []
            for v in ("V0_Hidden", "V1_Math", "V2_Symptom"):
                z = [
                    x["score"] for x in events if x["model"] == m and x["version"] == v
                ]
                vals.append(
                    next((a for a in reversed(z) if a != "--"), "--" if z else "..")
                )
            states[m] = "|".join(vals)
        if all(
            any(x["version"].startswith(v) for x in events) for v in ["V0", "V1", "V2"]
        ):
            full.append(f)
            if all(
                any(x["model"] == m and x["score"] != "--" for x in events)
                for m in models
            ):
                both.append(f)
            if all(re.fullmatch("[01]{2}([|][01]{2}){2}", v) for v in states.values()):
                paired.append(f)
        add(
            "history" if f in full else "screen",
            events[0]["task"],
            f,
            **states,
            stages="|".join(dict.fromkeys(x["stage"] for x in events)),
        )
    credit = defaultdict(dict)
    for r in rows("p231_*/historical_reuse_and_budget.csv"):
        if r["view"] == "live" and r["tier2_credit"] == "1":
            (e,) = [
                x
                for x in hist[r["task"]]
                if "P" + x["stage"] == r["study"] and x["version"] == r["state"]
            ]
            assert e["status"] == "submitted"
            credit[r["task"], r["model"]][r["state"][:2]] = e["score"]
    delta = []
    for r in rows("p231_*/stealth_tier2_inventory.csv"):
        if r["pool"] != "main":
            continue
        t = r["id"]
        assert books[t][1] == r["book_sha"] and r["blank"] == "P230_pass"
        if r["V0"] == "counterfactual_v0":
            delta.append(t)
        add(
            "v10",
            t,
            t,
            block=r["block"],
            mechanism=r["V0"],
            **{
                m: "|".join(credit[t, m].get(v, "--") for v in ["V0", "V1", "V2"])
                for m in models
            },
        )
    abl = rows("p226_*/ablation_40_slots.csv")
    for f, p in zip(
        ["V01", "B4_020", "B5_027", "E16", "E17"], ["172", "176", "176", "179", "179"]
    ):
        z = [x for x in abl if x["task"] == f]
        assert len(z) == 8 and len({x["candidate"] for x in z}) >= 1
        for v in ["V0", "H0"]:
            hashes = {x["original"] for x in z if x["version"].startswith(v)}
            assert len(hashes) == 1
        add(
            "csg",
            f,
            f,
            stages=p,
            targets="|".join(targets[f]),
            **{
                v + "_sha": next(x["original"] for x in z if x["version"].startswith(v))
                for v in ["V0", "H0"]
            },
        )
    for p in ("188", "196", "216", "219"):
        a = rows("p" + p + "_*/*slots.csv")
        assert len(a) == 10 and all(x["status"] == "submitted" for x in a)
        assert len([x for x in abl if x["slot"].startswith("P" + p + "_")]) == 10
    comps = rows("p219_*/comparison*.csv") + rows("p216_*/comparison*.csv")
    assert (
        len(comps) == 60
        and sum(x["status"] == "submitted" for x in comps) == 53
        and sum(
            x["version"].startswith("H0") and x["status"] == "submitted"
            for x in rows("p221_*/*slots.csv")
        )
        == 5
    )
    for x in rows("p221_*/p221_slots.csv"):
        if x["version"].startswith("H0"):
            assert x["input_sha"] == next(
                r["H0_sha"]
                for r in out
                if r["pool"] == "csg" and r["family"] == x["task"]
            )
    for p in stages:
        if p in ["162", "165", "170", "194", "209"]:
            continue
        for path in sorted(P.glob("p" + p + "_*/records/*/record.json")):
            r = js("p" + p + "_*/records/" + path.parent.name + "/record.json")
            if r.get("status") != "submitted" or not r["version"].startswith("V"):
                continue
            f = aliases.get(r["task"], r["task"])
            (a,) = [
                x
                for x in hist[f]
                if x["stage"] == p
                and x["version"] == r["version"]
                and x["model"]
                == ("Astra" if r["model"].startswith("gpt") else "Gemini")
            ]
            a.update(input_sha=r["input_sha"], task_sha=r["task_sha"])
    matches = {}
    for f in both:
        matches[f] = []
        for v in ("V0_Hidden", "V1_Math", "V2_Symptom"):
            a, b = [
                {
                    (x["input_sha"], x["task_sha"])
                    for x in hist[f]
                    if x["model"] == m and x["version"] == v and "input_sha" in x
                }
                for m in models
            ]
            if a & b:
                matches[f].append(v[:2])
    audit = rows("p230_*/p225_17*csv")
    assert {
        (x["id"], x["package"]) for x in audit if x["blank_row_formula_leak"] == "0"
    } == {(x["family"], x["block"]) for x in out if x["pool"] == "v10"}
    for x in out:
        if x["pool"] == "csg":
            assert any(
                e.get("input_sha") == x["V0_sha"] and e["stage"] == x["stages"]
                for e in hist[x["family"]]
            )
    pools = ["four", "history", "v10", "csg"]
    overlap = {}
    counts = {}
    for k in ["sha256", "family", "signature"]:
        sets = {g: {x[k] for x in out if x["pool"] == g} for g in pools}
        counts[k] = {g: len(a) for g, a in sets.items()}
        overlap[k] = {}
        for n in (2, 3, 4):
            for gs in itertools.combinations(pools, n):
                common = set.intersection(*(sets[g] for g in gs))
                overlap[k]["+".join(gs)] = dict(
                    n=len(common),
                    keys=sorted(common),
                    families=sorted(
                        {x["family"] for x in out if x["pool"] in gs and x[k] in common}
                    ),
                )
        for x in out:
            x[k + "_pools"] = "|".join(g for g in pools if x[k] in sets[g])
    assert paired == [f for f in both if len(matches[f]) == 3]
    for t in ["E16", "E17"]:
        assert js("p178_*/manifest.json")["cases"][t]["source_sha256"] == books[t][1]
    for x in out:
        if x["pool"] == "v10":
            (a,) = [
                a for a in audit if (a["id"], a["package"]) == (x["family"], x["block"])
            ]
            x.update(
                V0_sha=a["input_sha256"],
                target_first=a["target_first"],
                target_length=a["target_length"],
            )
        x["same_sha_names"] = "|".join(
            sorted({y["family"] for y in out if y["sha256"] == x["sha256"]})
        )
        x["table1_sources"] = "|".join(
            sorted({z["source"] for z in ix if z["sha256"] == x["sha256"]})
        )

    def budget(a, g):
        return dict(Astra=a, Gemini=g, total=a + g)

    budgets = {}
    for label, n in [
        ("delta3", len(delta)),
        ("books14", counts["sha256"]["v10"]),
        ("packages17", len(audit)),
    ]:
        costs = [
            3 * n
            - sum(
                len(v)
                for (t, q), v in credit.items()
                if q == m and (label != "delta3" or t in delta)
            )
            for m in models
        ]
        for scheme, extra in [
            ("A", 0),
            ("B_U", 20),
            ("B_CKUH", 80),
            ("A+C5", 20),
            ("A+C14", 56),
        ]:
            budgets[scheme + "_" + label] = budget(*(v + extra for v in costs))
    for n in [5, 14]:
        budgets["C" + str(n)] = budget(4 * n, 4 * n)
    table1 = {
        r["source"]: {
            k: int(r[k])
            for k in (
                "positions",
                "unique_sha",
                "signatures",
                "independent",
                "raw_usable",
                "usable_after_strip",
            )
        }
        for r in base
    }
    coverage = {
        g: len({x["sha256"] for x in out if x["pool"] == g and x["table1_sources"]})
        for g in pools
    }

    def aggregate(g, m):
        z = [a for x in out if x["pool"] == g for a in x[m].split("|")]
        return dict(
            capacity=len(z),
            planned=len(z) - z.count(".."),
            submitted=sum(a.isdigit() for a in z),
            target=sum(a.startswith("1") for a in z),
            whole=z.count("11"),
            missing=z.count("--"),
            unplanned=z.count(".."),
        )

    unseen = sorted(
        x["family"]
        for x in out
        if x["pool"] == "v10" and "history" not in x["sha256_pools"]
    )
    submitted3 = {
        m: [
            x["family"]
            for x in out
            if x["pool"] == "history" and all(a.isdigit() for a in x[m].split("|"))
        ]
        for m in models
    }
    submitted_union = set().union(*submitted3.values())
    summary = dict(
        three_submitted=submitted3,
        three_submitted_union=sorted(submitted_union),
        new_calls=0,
        privacy_hits=0,
        inputs=inputs,
        table1=table1,
        table1_sha_coverage=coverage,
        counts=counts,
        overlap=overlap,
        legacy_by_source=detail,
        legacy={
            m: {a: totals[m, a] for a in arms}
            for m in sorted(set(m for m, a in totals))
        },
        history_events=hist,
        history_three_versions=full,
        paired_versions=matches,
        fully_paired=paired,
        aggregates={
            g: {m: aggregate(g, m) for m in models} for g in ("history", "v10")
        },
        v10_delta=delta,
        v10_unseen_by_sha=unseen,
        credit={m: dict(credit["SB2V014", m]) for m in models},
        csg=dict(replayed=len(abl), planned_comparisons=60, submitted=58, missing=2),
        budgets=budgets,
    )
    report = [
        "# P232　四表底稿与成绩复用核查",
        "",
        "四态 59 组对应 32 份干净原件。历史三级 32 个任务名对应 31 份原件，E17 与 X001 同卷。v10 的 14 簿中有 11 簿曾安排三级实验。历史三级、v10、防误改三方共享 E16/X005 和 E17/X001 两簿；加入四态后交集为空。",
        "",
        "## 表 1　五来源索引",
        "",
        "|来源|位置|独立 SHA|签名|跨库独立签名|原件可用|含清理副本|",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for s, d in table1.items():
        report.append("|" + s + "|" + "|".join(map(str, d.values())) + "|")
    report += [
        "",
        f'按 P231 source_index 精确命中四态 {coverage["four"]}/32、历史三级 {coverage["history"]}/31、v10 {coverage["v10"]}/14、防误改 {coverage["csg"]}/5。GitHub 索引只覆盖指定切片，未命中不代表来源不实。表 1 为可构建池，未冻结基础题。未打开 P217 原卷。',
        "",
        "## 表 2　有效数 / 计划数（缺测）",
        "",
        "|系统|C 补全|K 引导修复|U 盲查|H 健康保护|合计|",
        "|---|---|---|---|---|---|",
    ]
    for m, name in zip(
        ["deepseek", "gemini", "openai", "openai_astra", "openai_astra_high"],
        ["DeepSeek", "Gemini", "旧 OpenAI", "Astra 普通", "Astra High"],
    ):
        cs = [totals[m, a] for a in arms]
        report.append(
            "|"
            + name
            + "|"
            + "|".join(
                f"{d['valid']}/{d['planned']}（{d['missing']}）"
                for d in cs + [sum(cs, Counter())]
            )
            + "|"
        )
    report += [
        "",
        "P0 锁单连接 P1 AutoCleanDynamic-Full，逐态对照 P140b planned。有效含未通过。旧 openai 不据此认定全是 GPT-6-Luna。MIT L2 8、R1 26、SB2V 15、WTM 10。R1 同族两条件折叠，且两族与 L2 重合。SB2V 15 题共用 3 个 Golden，WTM 取 10 个 Expected，另列两库原始题面 SHA 与签名。CSV 四态列按 CKUH 排列，1 通过、0 未过、- 缺测、空列未计划。",
        "",
        "## 跨表交集",
        "",
        "|集合|原件 SHA|家族名|公式签名|",
        "|---|---:|---:|---:|",
    ]
    names = dict(four="四态", history="历史三级", v10="v10", csg="防误改")
    for key in overlap["family"]:
        report.append(
            "|"
            + " ∩ ".join(names[g] for g in key.split("+"))
            + "|"
            + "|".join(str(d[key]["n"]) for d in overlap.values())
            + "|"
        )
    report += [
        "",
        "四态与历史仅 B4_002（P195 回归，仅 Gemini V0 交件）。历史与 v10 同名为 "
        + "、".join(overlap["family"]["history+v10"]["keys"])
        + "，另有 X005 与 E16 同卷。按 SHA 未出现过的为 "
        + "、".join(unseen)
        + "。家族保留 SB2V 四态题号，S022 归 SB2V021，非财务缩写归 P214。模板按表名、坐标和展开共享公式后的公式排序摘要，沿用 P11、P211、P231，P11 三个空签名按原件补算。签名一致不能证明任务等价。",
        "",
        "## 表 3　历史配对与冻结版",
        "",
        "history 纳入安排过 V0/V1/V2 的任务，含失败；另列仅筛选的 screen，不计入交集。两家同输入和同任务说明的完整三版共 "
        + str(len(paired))
        + " 组，分别为 "
        + "、".join(paired)
        + "。部分配对为 E17 V0、X006 V0/V1、SB2V014 V0/V1、SB2V022 V1。E08 配 P190 与 P195。P192 的 E16/E17 补测计历史，不回填表 4 固定对照。X004 情景混杂，回归、消融、开发题需分层呈现。",
        "",
        f'至少一家交齐三版的任务名共 {len(submitted_union)} 个，Astra {len(submitted3["Astra"])}、Gemini {len(submitted3["Gemini"])}。仅排期未交齐的为 {"、".join(sorted(set(full)-submitted_union))}。因此若限定至少一家交齐三版，则为 30 份独立原件，与四态重合归零。若连 13 个仅做 V0 的筛选任务也计入，四态还重合 B5_001。未安排与已安排缺测分开。',
        "",
        "CSV 的 Astra、Gemini 按 V0/V1/V2 顺序，每格两位为目标四环境通过、严格整簿通过，00 仍为交件，-- 缺测，.. 未安排。历史展示同名同版最近交件，排除 Beacon，JSON 逐阶段保留重试及消融。v10 行仅计 P231 核定可抵扣交件，P230 核对 17 包。",
        "",
        "## 表 4　五家族考点",
        "",
        "|任务|历史盲查|目标|同原件 v10 考点|",
        "|---|---|---|---|",
        "|V01|P172|Model!I37:M37|无|",
        "|B4_020|P176|DCF!D13:M13|无|",
        "|B5_027|P176|CFS!F21:AS21|无|",
        "|E16|P179|Operating Model 第 14、20、26 行 D:H|X005 Cash Flow & Debt!D13 起 5 格|",
        "|E17|P179|Debt Schedule!B27:G27 和 Operating Model!B15:G15|X001 Debt Schedule!B8 起 6 格|",
        "",
        "逐簿原件、V0 与 H0 哈希见 CSV。P188、196、216、219 各 10 份，P226 对这 40 份固定交件回放。含 Blind 的三方法比较在 P204、221 补 H0 后为 58/60，Gemini P179 两份 V0 缺测。",
        "",
        "## 新增预算（槽）",
        "",
        "|方案|Astra High|Gemini Neon High|合计|",
        "|---|---:|---:|---:|",
    ]
    for k, v in budgets.items():
        report.append("|" + k + "|" + "|".join(map(str, v.values())) + "|")
    report += [
        "",
        "A 保留表 2 与表 4，各新增 0。delta3 仅补相对 v9 的反事实 V0 三簿（工资、SB2V021、X079），每簿重答三版。若改补历史 SHA 从未出现的 X025、X040、X079，仍为每家 9 槽，两套名单仅 X079 相同。两种增补均不能据此宣称统一覆盖 14 簿。books14 每簿一包，packages17 保留 X006 四包。严格沿用冻结输入、说明、目标、金标及判分协议，只有 SB2V014 可抵 Astra 3、Gemini 2。",
        "",
        "B_U 另加 EUSES 与 Enron 各 10 题，每家增加 20；B_CKUH 每家增加 80。需先清理 Enron 副本元数据并复核。C 单列放弃旧结果后每簿两方法 × V0/H0，A+C 为独立重跑相加，未假设共享 Blind。若表 3 新答 V0 与表 4 Blind 完全同协议且允许共用，每家每个共用交件再减一。均不含失败重试、造题或离线评分。",
        "",
        "离线复现使用 python -B inventory_builder.py，验收使用 python -B verify_p232.py。只读上游并比对输入摘要，未调用模型或启动办公软件。",
    ]
    buf = io.StringIO()
    w = csv.DictWriter(
        buf,
        fieldnames=list(dict.fromkeys(k for r in out for k in r)),
        lineterminator="\n",
    )
    w.writeheader()
    w.writerows(out)
    return {
        "workbook_reuse_matrix.csv": buf.getvalue(),
        "reuse_summary.json": json.dumps(
            summary, ensure_ascii=False, indent=2, sort_keys=True
        )
        + "\n",
        "p232_report.md": "\n".join(report) + "\n",
    }


if __name__ == "__main__":
    for name, data in build().items():
        (D / name).write_text(data, encoding="utf8")
