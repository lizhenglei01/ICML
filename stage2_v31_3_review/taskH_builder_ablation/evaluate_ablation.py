"""Independent disk-only LO referee. No builder imports."""

import sys, io, re, math, zipfile, tempfile, subprocess, json, hashlib, csv, random, collections, statistics, os
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from lxml import etree as ET
from openpyxl import load_workbook
from openpyxl.formula import Tokenizer
from openpyxl.formula.translate import Translator
from openpyxl.utils import range_boundaries, get_column_letter

ROOT = Path(__file__).resolve().parent
EPS = 1e-10


def sha(b):
    return hashlib.sha256(b).hexdigest()


def num(x):
    return type(x) in (int, float) and math.isfinite(x)


def delta(a, b):
    return num(a) and num(b) and abs(a - b) > EPS


def addr(c):
    return c.parent.title + "!" + c.coordinate


def vals(w):
    return {addr(c): c for s in w for c in s._cells.values() if c.value is not None}


def load(b):
    return load_workbook(io.BytesIO(b))


def save(p, x):
    p.write_text(json.dumps(x, ensure_ascii=False, indent=2))


def version():
    v = subprocess.check_output(["libreoffice", "--version"], text=True).strip()
    if "7.3.7.2" not in v:
        raise RuntimeError(v)
    return v


def batch(files):
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        out = d / "out"
        out.mkdir()
        for n, b in files.items():
            (d / (n + ".xlsx")).write_bytes(b)
        proc = subprocess.run(
            [
                "libreoffice",
                "-env:UserInstallation=" + (d / "user").as_uri(),
                "--headless",
                "--convert-to",
                "xlsx",
                "--outdir",
                str(out),
                *map(str, sorted(d.glob("*.xlsx"))),
            ],
            capture_output=True,
            timeout=180,
        )
        data = {}
        errors = {}
        for n in files:
            p = out / (n + ".xlsx")
            if proc.returncode or not p.exists():
                errors[n] = ["conversion failed"]
                continue
            vs = vals(load_workbook(p, data_only=True))
            err = [x + " " + str(c.value) for x, c in vs.items() if c.data_type == "e"]
            if err:
                errors[n] = err[:6]
            data[n] = {x: c.value for x, c in vs.items()}
        return data, dict(exit=proc.returncode, errors=errors, files=len(files))


def intervene(blob, k, v):
    sheet, coord = k.rsplit("!", 1)
    f = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(blob)) as z, zipfile.ZipFile(
        f, "w", zipfile.ZIP_DEFLATED
    ) as out:
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rel = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        rid = next(
            val
            for s in wb.findall(".//{*}sheet")
            if s.get("name") == sheet
            for a, val in s.attrib.items()
            if a.endswith("}id")
        )
        path = next(t.get("Target") for t in rel if t.get("Id") == rid)
        path = path.lstrip("/") if path.startswith("/") else "xl/" + path
        for n in z.namelist():
            b = z.read(n)
            if n == path:
                xml = ET.fromstring(b)
                node = xml.find(f".//{{*}}c[@r='{coord}']/{{*}}v")
                if node is None:
                    raise ValueError("driver missing")
                node.text = str(v)
                b = ET.tostring(xml)
            out.writestr(n, b)
    return f.getvalue()


def links(w):
    deps = {}
    rev = collections.defaultdict(set)
    for k, c in vals(w).items():
        if c.data_type != "f":
            continue
        deps[k] = []
        for t in Tokenizer(c.value).items:
            if t.subtype != "RANGE":
                continue
            v = t.value
            if v in w.defined_names:
                v = w.defined_names[v].attr_text
            s, r = v.rsplit("!", 1) if "!" in v else (c.parent.title, v)
            try:
                x, y, z, q = range_boundaries(r)
                if (z - x + 1) * (q - y + 1) > 10000:
                    continue
            except (TypeError, ValueError):
                continue
            for row in range(y, q + 1):
                for col in range(x, z + 1):
                    a = (
                        s.strip("'").replace("''", "'")
                        + "!"
                        + get_column_letter(col)
                        + str(row)
                    )
                    deps[k].append(a)
                    rev[a].add(k)
    return deps, rev


def reach(graph, k):
    seen = set()
    todo = [k]
    while todo:
        a = todo.pop()
        if a in seen:
            continue
        seen.add(a)
        todo.extend(graph.get(a, ()))
    return sorted(seen - {k})


def heading(c):
    return next(
        (
            a.value.strip()
            for a in reversed(c.parent[c.row][: c.column - 1])
            if a.data_type == "s"
            and isinstance(a.value, str)
            and a.value.strip() not in ("", "X")
        ),
        "",
    )


def drivers(h, dep, k):
    vs = vals(h)
    eligible = []
    for a in reach(dep, k):
        c = vs.get(a)
        if (
            not c
            or not num(c.value)
            or c.is_date
            or abs(c.value) < 10
            or abs(c.value) >= 1e12
            or 1900 <= c.value <= 2100
            or "%" in c.number_format
        ):
            continue
        if any(c.coordinate in dv for dv in c.parent.data_validations.dataValidation):
            continue
        if re.search(
            r"(?i)\b(id|code|year|date|identifier|scenario|switch|flag|index)\b",
            heading(c),
        ):
            continue
        eligible.append(a)
    return [(x, vs[x].value + j) for x in eligible[:2] for j in (-1, 1)]


def agrees(a, b):
    if not a or not b or a.data_type != "f" or b.data_type != "f":
        return False
    try:
        return (
            Translator(a.value, origin=a.coordinate).translate_formula(b.coordinate)
            == b.value
        )
    except Exception:
        return False


def scan(h, u, baseline):
    # Infer intact membership before attribution. Scan interrupted triplets separately.
    hits = [set(), set()]
    runs = set()
    for i, w in enumerate([h, u]):
        for s in w:
            active = {
                (c.row, c.column): c
                for c in s._cells.values()
                if c.data_type == "f"
                and num(baseline.get(addr(c)))
                and any(t.subtype == "RANGE" for t in Tokenizer(c.value).items)
            }
            for (y, x), left in active.items():
                for dy, dx in [(0, 1), (1, 0)]:
                    at = lambda j: active.get((y + j * dy, x + j * dx))
                    right = at(2)
                    mid = s._cells.get((y + dy, x + dx))
                    if (
                        not agrees(left, right)
                        or not mid
                        or not num(baseline.get(addr(mid)))
                    ):
                        continue
                    if agrees(left, mid):
                        if i == 0:
                            runs.add(tuple(map(addr, [left, mid, right])))
                    elif (
                        not dy
                        or len(set(map(heading, [left, mid, right]))) == 1
                        or agrees(at(-1), left)
                        or agrees(right, at(3))
                    ):
                        hits[i].add(addr(mid))
    uv = vals(u)
    for run in runs:
        for k in run:
            a, b = [uv.get(x) for x in run if x != k]
            if agrees(a, b) and not agrees(a, uv.get(k)):
                hits[1].add(k)
    return [sorted(t) for t in hits]


def diff(w, z):
    a, b = vals(w), vals(z)
    return sorted(
        k
        for k in a.keys() | b.keys()
        if k not in a or k not in b or a[k].value != b[k].value
    )


def pairmap(h, ah, k, ak, dep):
    ad, _ = links(ah)
    hv, av = vals(h), vals(ah)
    mapping = {}
    todo = [(k, ak)]
    while todo:
        x, y = todo.pop()
        if x not in dep and y in ad and len(ad[y]) == 1:
            y = ad[y][0]
        if x in mapping:
            if mapping[x] != y:
                raise ValueError("inconsistent reference")
            continue
        if x not in dep:
            if not y.startswith("Inputs!") or hv[x].value != av[y].value:
                raise ValueError("unequal leaf")
        else:
            if len(dep[x]) != len(ad[y]):
                raise ValueError("arity")
            todo.extend(zip(dep[x], ad[y]))
        mapping[x] = y
    return mapping


def score(folder):
    states = {
        s: (folder / (s + ".xlsx")).read_bytes()
        for s in "CKUH"
        if (folder / (s + ".xlsx")).exists()
    }
    r = dict(
        raw=len(states) == 4,
        stable=False,
        witness=False,
        unique=False,
        matched=False,
        valid=False,
        reasons=[],
    )
    if not r["raw"]:
        r["reasons"].append("no_emit")
        return r
    r["digests"] = {s: sha(b) for s, b in states.items()}
    h, u, c, known = [load(states[s]) for s in "HUCK"]
    changes = diff(h, c)
    if len(changes) != 1 or changes != diff(h, u) or diff(known, u):
        raise ValueError("invalid four-state edit")
    k = changes[0]
    r["target"] = k
    dep, rev = links(h)
    ds = reach(rev, k)
    probes = drivers(h, dep, k)
    r.update(downstream=len(ds), drivers=[x for x, v in probes[::2]])
    files = dict(states)
    for i, (x, v) in enumerate(probes):
        for s in "HU":
            files[s + str(i)] = intervene(states[s], x, v)
    mapping = None
    if all((folder / f"A{s}.xlsx").exists() for s in "CKUH") and len(probes) == 4:
        try:
            stars = {s: (folder / f"A{s}.xlsx").read_bytes() for s in "CKUH"}
            ah = load(stars["H"])
            (ak,) = diff(ah, load(stars["C"]))
            if (
                ah.sheetnames != ["Inputs", "Schedule"]
                or diff(ah, load(stars["U"])) != [ak]
                or diff(load(stars["K"]), load(stars["U"]))
            ):
                raise ValueError("A* structure")
            mp = pairmap(h, ah, k, ak, dep)
            extra = {
                "A": stars["H"],
                **{
                    "A" + str(i): intervene(stars["H"], mp[x], v)
                    for i, (x, v) in enumerate(probes)
                },
            }
            files.update(extra)
            mapping = mp
        except Exception as ex:
            r["pair_error"] = repr(ex)
    data, log = batch(files)
    second, log2 = batch(states)
    r["lo"] = [log, log2]
    r["stable"] = all(
        s in data
        and s in second
        and data[s] == second[s]
        and s not in log["errors"]
        and s not in log2["errors"]
        for s in states
    )
    if not r["stable"]:
        r["reasons"].append(
            "division_by_zero" if "#DIV/0!" in str([log, log2]) else "LO_error_or_drift"
        )
    if "H" not in data or "U" not in data:
        r["reasons"].append("missing_baseline")
        return r
    pre, bad = scan(h, u, data["H"])
    r.update(preexisting=pre, violations=bad, unique=not pre and bad == [k])
    if not r["unique"]:
        r["reasons"].append("preexisting" if pre else "not_unique")
    scenarios = [""] + [str(i) for i in range(len(probes))]
    ok = all(
        s + j in data and s + j not in log["errors"] for j in scenarios for s in "HU"
    )
    if ok:
        r["responsive"] = [
            delta(data["H"].get(k), data["H" + j].get(k)) for j in scenarios[1:]
        ]
        evidence = []
        for j in scenarios:
            a, b = data["H" + j], data["U" + j]
            if delta(a.get(k), b.get(k)):
                child = next((t for t in ds if delta(a.get(t), b.get(t))), None)
                if child:
                    evidence.append(
                        [j or "base", child, a[k], b[k], a[child], b[child]]
                    )
        r["evidence"] = evidence
        r["witness"] = bool(
            evidence
            and len(probes) == 4
            and all(r["responsive"])
            and any(
                delta(data["H"].get(t), data["H" + j].get(t))
                for t in ds
                for j in scenarios[1:]
            )
        )
    if not r["witness"]:
        r["reasons"].append("no_downstream" if not ds else "no_dynamic_witness")
    if mapping and all(
        "A" + j in data
        and "A" + j not in log["errors"]
        and "H" + j in data
        and "H" + j not in log["errors"]
        for j in scenarios
    ):
        try:
            diffs = [
                abs(data["H" + j][x] - data["A" + j][y])
                for x, y in mapping.items()
                for j in scenarios
            ]
            r.update(
                max_abs=max(diffs), pair_checks=len(diffs), matched=max(diffs) <= EPS
            )
        except (KeyError, TypeError) as ex:
            r["pair_error"] = repr(ex)
    if not r["matched"]:
        r["reasons"].append("no_verified_pair")
    r["valid"] = r["stable"] and r["witness"] and r["unique"]
    return r


def judge(folder):
    r = score(folder)
    save(folder / "judge.json", r)
    print(folder.name, r["reasons"], r.get("pair_error"), flush=True)
    return r


LABELS = dict(
    division_by_zero="除零",
    LO_error_or_drift="其他错误或不稳定",
    no_downstream="无下游",
    no_dynamic_witness="双驱动或动态证据不足",
    preexisting="预存违例",
    not_unique="未唯一命中",
    no_emit="未出题",
    no_verified_pair="无已核验配对",
)
METRICS = ["raw", "stable", "witness", "unique", "matched", "valid"]


def manual(out, rows, cfg):
    rng = random.Random(cfg["manual_seed"])
    sample = []
    for m in cfg["methods"]:
        pop = [x for x in rows if x["method"] == m and x["score"]["raw"]]
        sample += rng.sample(pop, min(len(pop), cfg["sample_per_method"]))
    rng.shuffle(sample)
    keys = {
        f"B{i:04}": {k: x[k] for k in ("book", "seed", "method", "folder")}
        for i, x in enumerate(sample, 1)
    }
    save(out / "private_blind_audit_key.json", keys)
    with (out / "blind_manual_audit_sheet.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as f:
        wr = csv.writer(f)
        wr.writerow(
            [
                "匿名编号",
                "四态可重算且稳定",
                "两驱动响应",
                "真实下游受影响",
                "健康件无预存违例",
                "错件唯一位置",
                "修复依据充分",
                "结论",
                "备注",
            ]
        )
        for code in keys:
            wr.writerow([code] + [""] * 8)


def summarize(out, build, scores):
    rows = build["rows"]
    cfg = build["config"]
    summary = {}
    books = build["before"]
    for x, r in zip(rows, scores, strict=True):
        x["score"] = r
    manual(out, rows, cfg)
    lines = [
        "# 自动构题四档消融 · " + ("开发验证" if build["dev"] else "授权输入复跑"),
        "",
        f"共 {len(books)} 本、{len(rows)} 组，种子 731 / 732 / 733，每组最多 8 次候选尝试，首次出题即止。模型答题 0 次。下表各比例以该档全部运行作分母，等价于三种子等权均值。有效题须同时通过稳定、见证、唯一性，配对单列。",
        "",
        "|方法|四态出题|LO 零错稳定|动态及下游|盲查唯一|A* 配对|有效产出率|平均秒/运行|秒/有效题|",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    details = []
    cases = []
    for m in cfg["methods"]:
        group = [x for x in rows if x["method"] == m]
        n = len(group)
        counts = {k: sum(x["score"][k] for x in group) for k in METRICS}
        total = sum(x["seconds"] for x in group)
        failures = sorted(
            set(books) - {x["book"] for x in group if x["score"]["valid"]}
        )
        reasons = collections.Counter(t for x in group for t in x["score"]["reasons"])
        rejects = collections.Counter(
            a["reject"] for x in group for a in x["attempts"] if "reject" in a
        )
        attempts = sum(len(x["attempts"]) for x in group)
        per = total / counts["valid"] if counts["valid"] else None
        summary[m] = dict(
            n=n,
            by_seed={
                seed: {
                    key: sum(x["score"][key] for x in group if x["seed"] == seed)
                    for key in METRICS
                }
                for seed in cfg["seeds"]
            },
            one_driver_or_more_with_observed_effect=sum(
                bool(
                    x["score"].get("evidence") and any(x["score"].get("responsive", []))
                )
                for x in group
            ),
            counts=counts,
            rates={k: v / n for k, v in counts.items()},
            failed_books=failures,
            failed_book_count=len(failures),
            rejection_rate=1 - counts["valid"] / n,
            builder_rejection=1 - counts["raw"] / n,
            mean_seconds=total / n,
            seconds_per_valid=per,
            reasons=dict(reasons),
            attempts=attempts,
            trial_rejections=dict(rejects),
            distinct_U=len(
                {x["score"]["digests"]["U"] for x in group if x["score"]["raw"]}
            ),
        )
        fmt = lambda z: f"{z}/{n} ({z/n:.2%})"
        lines.append(
            "|"
            + m
            + "|"
            + "|".join(fmt(counts[k]) for k in METRICS)
            + f"|{total/n:.2f}|"
            + (f"{per:.2f}" if per else "—")
            + "|"
        )
        details.append(
            f"|{m[:2]}|{len(failures)}/{len(books)}|{fmt(n-counts['raw'])}|{fmt(n-counts['valid'])}|{sum(rejects.values())}/{attempts}|{summary[m]['distinct_U']}|"
        )
        for x in group:
            s = x["score"]
            if "division_by_zero" in s["reasons"]:
                errors = [
                    f"{arm} 态 {item}"
                    for arm, items in s["lo"][0]["errors"].items()
                    for item in items
                    if "#DIV/0!" in item
                ]
                cases.append(
                    f"- {m[:2]}，{x['book']}，种子 {x['seed']}，靶格 {s['target']}。首轮退出码 {s['lo'][0]['exit']}，但发现 "
                    + "、".join(errors)
                    + "。"
                )
                continue
            if (
                not s["valid"]
                and len([a for a in cases if a.startswith("- " + m[:2])]) < 2
            ):
                cases.append(
                    f"- {m[:2]}，{x['book']}，种子 {x['seed']}，{s.get('target','未出题')}。下游 {s.get('downstream','—')} 个，可用驱动 {len(s.get('drivers',[]))} 个。原因 "
                    + "、".join(
                        LABELS.get(t, t)
                        for t in s["reasons"]
                        if t != "no_verified_pair"
                    )
                    + "。"
                )
    lines += [
        "",
        "## 拒绝与重复",
        "",
        "|方法|三次均失败的底稿|构题未出题率|端到端拒绝率|尝试拒绝数/尝试数|不同 U 文件数|",
        "|---|---:|---:|---:|---:|---:|",
    ] + details
    a, b = [
        [x["score"].get("digests", {}).get("U") for x in rows if x["method"] == m]
        for m in cfg["methods"][2:]
    ]
    lines += [
        "",
        f"M2 与 M3 同底稿同种子有 {sum(bool(x) and x==y for x,y in zip(a,b))}/{len(a)} 组错件逐字节相同。M2 和 M3 的种子仅打破排序并列，重复题不能视作独立样本。耗时含被拒尝试，按并发下各运行墙钟时间累计，受机器负载影响，未计独立裁判。",
        "",
        "## 淘汰原因与实例",
        "",
        "按运行多标签计数。缺少 A* 仅说明没有可核验配对，不计入端到端淘汰。",
    ]

    for m, s in summary.items():
        group = [x for x in rows if x["method"] == m]
        drift = sum(x.get("static_rejections", {}).get("core drift", 0) for x in group)
        lines.append(
            f"- {m[:2]}　"
            + "，".join(
                f'{LABELS[k]} {s["reasons"].get(k,0)}'
                for k in [
                    "division_by_zero",
                    "LO_error_or_drift",
                    "no_downstream",
                    "no_dynamic_witness",
                    "preexisting",
                    "not_unique",
                    "no_emit",
                    "no_verified_pair",
                ]
            )
            + f"。静态核心漂移剔除 {drift} 个候选（跨种子计次）。"
        )
    lines += [
        "",
        "作为敏感性描述，若仅要求健康目标至少一次扰动响应且曾观测到同情景目标和下游差异，符合的运行数为 "
        + "、".join(
            f"{m[:2]} {s['one_driver_or_more_with_observed_effect']}/{s['n']}"
            for m, s in summary.items()
        )
        + "。主表仍按冻结双驱动口径。",
    ]
    lines += (
        [""]
        + cases
        + [
            "",
            "## 实验边界",
            "",
            "M0 对可分词公式随机冻结或截断。M1 增加非零、行标题和连续三公式规则，可近邻错引。四档共用安全读取、局部 OOXML 盲化及一次基线取值。M2 与 M3 共用静态闭包、核心漂移、可解性、双驱动可用性、系列与分母风险筛选。M3 另做双冷重算、动态实测、整表跨断层检查与同源重建。多项门禁同时加入，四档不能识别每项门禁的独立因果贡献。",
            "",
            "裁判不导入构题器。由落盘四态差分识别目标，两个独立 LO 7.3.7.2 配置目录重算，检查全表错误与值一致性。按上游地址选两个合法数值叶，分别 ±1，健康目标须四次响应且真实下游响应，至少一个情景的 U/H 同时在目标及下游有差异。见证不要求基线有差异。",
            "",
            "盲查在归因前扫描两轴的公式平移共识，检查中间数值断层。纵向异名项目须额外一格支持，避免交替科目误报。端点以 H 连续三格成员界定，因此是有健康参照的结构唯一性，不能证明人类仅凭 U 可唯一作答。A* 须为 Inputs 与 Schedule 两表，独立沿引用次序映射目标及上游，在基线和四探针下最大绝对差 ≤ 1e-10。未交付 A* 的档位未尝试事后重建。",
            "",
            "匿名表按方法分层随机抽取，每档最多三组。交由保管人按私钥仅分发匿名四态，人工复核尚未进行。冻结配置禁止依据冷启动结果反向调参。",
        ]
    )
    if build["dev"]:
        lines += [
            "",
            "四份已暴露开发底稿仅作框架验证，不能外推。正式表一待 61 族获准开封后，在本目录运行 `python run_builder_ablation.py --input-dir <授权扁平目录>`，结果另存 runs 下。",
        ]
    m2, m3 = [summary[m] for m in cfg["methods"][2:]]
    gain = m3["rates"]["valid"] - m2["rates"]["valid"]
    lines[4:4] = [
        f"M3 相对 M2 的有效产出率差为 {gain*100:+.2f} 个百分点。M3 的已核验配对为 {m3['counts']['matched']}/{m3['n']}。"
        + ("本轮未观察到额外门禁提高有效出题率。" if gain == 0 else ""),
        "",
    ]
    save(
        out / "taskH_ablation_results.json",
        dict(**build, lo=version(), model_calls=0, summary=summary),
    )
    (out / "taskH_ablation_report.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT
    version()
    build = json.loads((out / "build.json").read_text())
    with ProcessPoolExecutor(3) as pool:
        scores = list(
            pool.map(judge, [out / "private" / x["folder"] for x in build["rows"]])
        )
    summarize(out, build, scores)
