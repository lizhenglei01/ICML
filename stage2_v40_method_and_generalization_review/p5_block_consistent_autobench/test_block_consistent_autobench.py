import hashlib, csv, subprocess, zipfile
from concurrent.futures import ThreadPoolExecutor
from block_generator import *
from block_grader import compare, recalculate
from anti_shortcut_block_audit import scan
from engine import sheets, E, N

ARMS = ["A_single_outlier", "B_whole_block", "C_multi_block_crosssheet", "H_healthy"]


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def hygiene(f):
    path = source(f)
    w = Analysis(path, {}).w
    ((n, e),) = calc([patch(path.read_bytes())])
    evidence = {}
    if f == "B5_008":
        keys = (
            "DCF!A30 DCF!B30 Model!A12 Model!E4 Model!F4 Model!I4 Model!F12 Model!I12"
        )
        reason = "第五年应为 FY2030E，终值却取 FY2027E。"
    elif f == "B4_004":
        keys = "Assumptions!S6 Assumptions!T6 Assumptions!T7 Summary!D5 Summary!F5 Summary!A7 Cover!E7"
        reason = "两个情景开关不一致。封面 E7 仅显示日期，不能佐证情景。"
    else:
        keys = ""
        reason = "无重算错误，无已知排除项。未证明全部财务逻辑正确。"
    for key in keys.split():
        s, k = key.split("!")
        evidence[key] = w[s][k].value
    if f == "B5_008":
        assert (
            evidence["DCF!B30"] == "=Model!F12"
            and evidence["Model!F4"] == "FY2027E"
            and evidence["Model!I4"] == "FY2030E"
        )
        for k in ("F12", "I12"):
            evidence[k + "_value"] = n["Model", k]
    if f == "B4_004":
        assert (
            evidence["Assumptions!T6"] == 2
            and evidence["Summary!F5"] == 1
            and "TODAY()" in evidence["Cover!E7"]
        )
    return dict(
        included=not keys,
        sheets=len(w.sheetnames),
        errors=e,
        reason=reason,
        evidence=evidence,
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
    )


def check(f):
    ctx = prepare(source(f))
    g, a, n, d, bs = ctx
    fs = formulas(a.w)
    blocks = select(ctx, (2, 2), "whole_block", "cross_sheet", 42)["blocks"]
    assert len({b["sheet"] for b in blocks}) == 2
    folder = ROOT / "private" / f
    folder.mkdir(parents=True, exist_ok=True)
    books = {"gold": g}
    targets = {}
    # Use a live leaf outside the target dependency cone.
    allkeys = set(changes(blocks, "whole_block"))
    upstream = closure(a.edges, allkeys)
    used = set().union(*a.edges.values())
    live = next(
        k
        for k in sorted(fs.keys() - upstream - used)
        if n.get(k) and not closure(a.edges, [k]).intersection(allkeys)
    )
    blank = "Z9999"
    assert a.w[live[0]][blank].value is None
    books["collateral"] = patch(g, {live: "=" + blank})
    for i, arm in enumerate(ARMS):
        ed = changes(
            blocks[: [1, 1, 2, 0][i]], "single_outlier" if i == 0 else "whole_block"
        )
        targets[arm] = list(ed)
        book = books[arm] = patch(g, ed)
        with zipfile.ZipFile(io.BytesIO(book)) as z:
            for name, s in sheets(z):
                assert all(
                    c.find(N + "v") is None
                    for c in E.fromstring(z.read(name)).iter(N + "c")
                    if c.find(N + "f") is not None
                )
            assert all(
                b"/" + b"home/" not in z.read(name)
                and b"/" + b"media/" not in z.read(name)
                and b"file:" + b"///" not in z.read(name)
                and b"abs" + b"Path" not in z.read(name)
                and b"\\Users\\" not in z.read(name)
                and b"d.docs.live.net" not in z.read(name)
                for name in z.namelist()
            )
        assert formulas(Analysis(io.BytesIO(book), {}).w) == fs | ed
        (folder / (arm + ".workbook")).write_bytes(book)
        if ed:
            books[arm + "hard"] = patch(g, {k: n[k] for k in ed})
            eq = {k: "=(" + fs[k][1:] + ")+0" for k in ed}
            assert all(v != fs[k] for k, v in eq.items())
            books[arm + "eq"] = patch(g, eq)
            if i in (1, 2):
                left = [next(iter(ed))] if i == 1 else blocks[1]["edits"]
                books[arm + "partial"] = patch(g, {k: ed[k] for k in left})
    dump(
        folder / "key.json",
        dict(drivers=list(d.items()), targets=targets, collateral=live),
    )
    runs = recalculate(books, d)
    ref = runs["gold"]
    default = recalculate({"gold": g}, d, False)["gold"]
    assert compare(ref, default, [])["passed"] and not diff(n, ref[0][0])
    assert allkeys <= diff(n, ref[1][0]) & ref[1][0].keys()
    results = {}
    for i, arm in enumerate(ARMS):
        t = set(targets[arm])

        def test(key):
            return compare(ref, runs[key], t)

        audit = scan(books[arm], runs[arm][0], t, blocks[: [0, 1, 2, 0][i]])
        res = results[arm] = dict(audit=audit, untouched=test(arm))
        assert res["untouched"]["passed"] == (i == 3)
        for z in res["untouched"]["scenarios"]:
            assert z["targets"] == len(t) and not z["errors"]
        if not t:
            continue
        for key in ("hard", "eq"):
            res[key] = test(arm + key)
        hard = res["hard"]["scenarios"]
        assert (
            not any(hard[0].values())
            and hard[1]["targets"] == len(t)
            and not res["hard"]["passed"]
        ), (f, arm, hard)
        assert res["eq"]["passed"], (f, arm, res["eq"])
        res["collateral"] = test("collateral")
        assert all(
            not z["targets"] and z["collateral"] and not z["errors"]
            for z in res["collateral"]["scenarios"]
        )
        assert not res["collateral"]["passed"]
        if i in (1, 2):
            res["partial"] = test(arm + "partial")
            assert not res["partial"]["passed"] and all(
                z["targets"] and not z["errors"] for z in res["partial"]["scenarios"]
            )
    print(f, "PASS", flush=True)
    return results, blocks


def main():
    version = subprocess.check_output(["libreoffice", "--version"], text=True).strip()
    assert "7.3.7.2" in version
    with ThreadPoolExecutor(6) as pool:
        h = dict(zip(FAMILIES, pool.map(hygiene, FAMILIES)))
        dump(ROOT / "baseline_hygiene_audit.json", h)
        clean = [f for f in h if h[f]["included"] and not h[f]["errors"]]
        assert len(clean) == 6
        data = dict(zip(clean, pool.map(check, clean)))
    publish(data, version)


def publish(data, version):
    rows = []
    md = [
        "# 逐块公平性核查",
        "",
        "每个家族第一行为 A、B 共用块，C 同时注入两行。样例均取块首格，A 实际只改中间一格。",
        "",
        "|家族|表|范围|格数|目标标签|操作|原公式|错误公式|引用标签|工作簿内的判断依据|",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for f, (results, blocks) in data.items():
        for b in blocks:
            md.append(
                "|"
                + "|".join(
                    str(x).replace("|", "\\|")
                    for x in [f, *[v for k, v in b.items() if k != "edits"]]
                )
                + "|"
            )
        for i, arm in enumerate(ARMS):
            selected = blocks[: [1, 1, 2, 0][i]]
            edits = changes(selected, "single_outlier" if not i else "whole_block")
            rows.append(
                dict(
                    family=f,
                    arm=arm,
                    blocks=len(selected),
                    ranges=";".join(
                        b["sheet"] + "!" + b["cell_range"] for b in selected
                    ),
                    operators=";".join(b["operator"] for b in selected),
                    k=len(edits),
                    addresses=";".join(s + "!" + k for s, k in edits),
                    **results[arm]["audit"],
                )
            )
    assert {b["operator"] for _, bs in data.values() for b in bs} == set(OPS)
    (ROOT / "block_fairness_audit.md").write_text("\n".join(md) + "\n")
    with (ROOT / "block_manifest.csv").open("w") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summary = dict(
        status="PASS",
        version=version,
        model_calls=0,
        network_calls=0,
        clean_gold_default_and_forced=len(data),
        arms={},
        families={f: v[0] for f, v in data.items()},
    )
    report = [
        "# 整行一致注错配对实验",
        "",
        f"离线运行 {version}。八本底稿中隔离两本，六本各生成四臂。原始表格及答案只保存在 private 下。",
        "",
        "|实验臂|题数|注错格|H1 命中|H2 命中|H3 命中|H3 召回|H3 非目标标记|",
        "|---|---|---|---|---|---|---|---|",
    ]
    for arm in ARMS:
        group = [r for r in rows if r["arm"] == arm]
        agg = {
            k: sum(r[k] for r in group)
            for k in ["k", "H1_hits", "H2_hits", "H3_hits", "H3_fp"]
        }
        summary["arms"][arm] = agg
        recall = f"{agg['H3_hits']/agg['k']:.1%}" if agg["k"] else "无目标"
        report.append(
            "|"
            + "|".join(
                map(
                    str,
                    [arm, len(group), *list(agg.values())[:-1], recall, agg["H3_fp"]],
                )
            )
            + "|"
        )
    report.extend(
        [
            "",
            "A 只改中间一格，B 改完整横行，C 在 B 上再加另一张表的一整块。H3 沿行列滑动五格窗口，四格同模板时标记异类。零命中仅指注错位置，原表其他位置可能被标记。结果只适用于本扫描器，模型的实际修复能力尚未测量。",
            "",
            "每本均清除公式缓存，在原值和业务输入联合扰动下进行全表数值与错误检查。六本原表默认及强制重算一致。18 份未修复题均失败，6 份健康题通过。12 份部分修复均失败。18 份硬编码骗过静态检查，扰动后均失败。每本另改一格无关公式指向空白，18 次目标检查均被绕过，全表均检出。18 份等价公式均通过。未比较文本输出，未排除未知原生语义错误。",
            "",
            "复现时用 Python 直接运行 test_block_consistent_autobench.py。生成接口返回 workbook 字节、blocks、edits 和 drivers。判分调用 block_grader.grade_frozen(family, arm, output_path)。",
        ]
    )
    dump(ROOT / "block_selftest_summary.json", summary)
    (ROOT / "block_consistent_report.md").write_text("\n".join(report) + "\n")
    files = sorted(
        p
        for p in ROOT.rglob("*")
        if p.is_file() and p.name != "SHA256SUMS" and "__pycache__" not in p.parts
    )
    for p in files:
        if p.suffix != ".workbook":
            assert not any(
                token in p.read_bytes()
                for token in (
                    b"/" + b"home/",
                    b"/" + b"media/",
                    b"orca_session_id" + b":",
                )
            )
    (ROOT / "SHA256SUMS").write_text(
        "".join(
            hashlib.sha256(p.read_bytes()).hexdigest()
            + "  "
            + str(p.relative_to(ROOT))
            + "\n"
            for p in files
        )
    )
    print("ALL PASS")


if __name__ == "__main__":
    main()
