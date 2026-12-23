"""Independent disk-only LO referee. No builder imports."""

import sys, io, re, math, zipfile, tempfile, subprocess, json, hashlib, csv, random, collections, statistics, os
from pathlib import Path
import secrets, itertools

os.environ["MAX_CONCURRENCY"] = "1"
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


def blind_hits(w):
    # Derive every segment separately from this workbook alone.
    bad = set()
    for sheet in w:
        lanes = collections.defaultdict(dict)
        labels = collections.defaultdict(list)
        for c in sorted(sheet._cells.values(), key=lambda c: (c.row, c.column)):
            if (
                c.data_type in ("s", "inlineStr")
                and isinstance(c.value, str)
                and c.value.strip()
            ):
                labels[c.row].append(c.value.strip())
            if c.data_type == "f" or num(c.value):
                lanes["row", c.row][c.column] = c
                lanes["column", c.column, tuple(labels[c.row])][c.row] = c
        for lane in lanes.values():
            for _, segment in itertools.groupby(
                enumerate(sorted(lane)), lambda p: p[1] - p[0]
            ):
                row = [lane[i] for _, i in segment]
                if len(row) < 3:
                    continue
                # Walk each possible interruption independently. Never extrapolate endpoints.
                for j, c in enumerate(row[1:-1], 1):
                    if agrees(c, row[j - 1]) or agrees(c, row[j + 1]):
                        continue
                    for a in row[:j]:
                        if a.data_type != "f" or agrees(a, c):
                            continue
                        if not any(agrees(a, b) for b in row[j + 1 :]):
                            continue
                        if num(c.value) and c.value == 0:
                            try:
                                expected = (
                                    Translator(a.value, origin=a.coordinate)
                                    .translate_formula(c.coordinate)[1:]
                                    .replace("$", "")
                                )
                                name, pos = (
                                    expected.rsplit("!", 1)
                                    if "!" in expected
                                    else (sheet.title, expected)
                                )
                                if (
                                    re.fullmatch("[A-Za-z]+[0-9]+", pos)
                                    and w[name.strip("'").replace("''", "'")][pos].value
                                    == "."
                                ):
                                    continue
                            except Exception:
                                pass
                        bad.add(addr(c))
                        break
    return sorted(bad)


def scan(h, u, baseline=None):
    return [blind_hits(h), blind_hits(u)]


def xml_signature(blob):
    signature = {}
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        for n in z.namelist():
            if not re.fullmatch(r"xl/worksheets/[^/]+[.]xml", n):
                continue
            for c in ET.fromstring(z.read(n)).iterfind(".//{*}c"):
                if c.find("{*}f") is None:
                    continue
                vs = c.findall("{*}v")
                signature[n, c.get("r")] = (
                    c.get("t"),
                    tuple(ET.QName(ch).localname for ch in c),
                    tuple(bool(v.text) for v in vs),
                )
    return signature


def xml_equal(u, h):
    sig = xml_signature(u)
    return bool(sig) and sig == xml_signature(h)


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
        shared_astar_control=dict(
            emitted=False, xml=False, numeric=False, matched=False, max_abs=None
        ),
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
    ctrl = r["shared_astar_control"]
    star_dir = folder / "shared" if (folder / "shared").exists() else folder
    if all((star_dir / f"A{s}.xlsx").exists() for s in "CKUH"):
        try:
            stars = {s: (star_dir / f"A{s}.xlsx").read_bytes() for s in "CKUH"}
            ctrl.update(
                emitted=True,
                xml=xml_equal(stars["U"], stars["H"]),
                digests={"A" + s: sha(z) for s, z in stars.items()},
                formula_cells=len(xml_signature(stars["H"])),
            )
            if len(probes) != 4:
                raise ValueError("four probes required")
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
            ctrl.update(
                max_abs=max(diffs), pair_checks=len(diffs), numeric=max(diffs) <= EPS
            )
            ctrl["matched"] = ctrl["numeric"] and ctrl["xml"]
            if star_dir == folder:
                r.update(
                    max_abs=max(diffs),
                    pair_checks=len(diffs),
                    matched=ctrl["matched"],
                    xml=ctrl["xml"],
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
    keyfile = out / "private_blind_audit_key.json"
    seed = (
        json.loads(keyfile.read_text())["manual_seed"]
        if keyfile.exists()
        else secrets.randbits(128)
    )
    rng = random.Random(seed)
    sample = []
    for m in cfg["methods"]:
        pop = [x for x in rows if x["method"] == m and x["score"]["raw"]]
        sample += rng.sample(pop, min(len(pop), cfg["sample_per_method"]))
    rng.shuffle(sample)
    keys = {
        f"B{i:04}": {k: x[k] for k in ("book", "seed", "method", "folder")}
        for i, x in enumerate(sample, 1)
    }
    save(keyfile, dict(manual_seed=seed, assignments=keys))
    keyfile.chmod(0o600)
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
        "# V3.1.4 自动构题四档消融 · "
        + ("开发验证" if build["dev"] else "授权输入复跑"),
        "",
        f"共 {len(books)} 份独立底稿、{len(rows)} 组重复测量，统计单位为底稿，种子 731 / 732 / 733，每组最多 8 次候选尝试，首次出题即止。模型答题 0 次。下表各比例以该档全部运行作分母，等价于三种子等权均值。有效题须同时通过稳定、见证、唯一性，配对单列。",
        "",
        "|方法|四态出题|LO 零错稳定|动态及下游|盲查唯一|A* 配对|有效产出率|平均秒/运行|秒/有效题|",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    details = []
    cases = []
    controls = []
    costs = []
    breakdown = []
    individual = []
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
        post = [x["shared_astar_control"] for x in group]
        checks = [x["score"]["shared_astar_control"] for x in group]
        calls = sum(x["lo_runs"] for x in group)
        extra = sum(c["lo_runs"] for c in post)
        seconds = sum(c["seconds"] for c in post)
        control = {
            k: sum(c[k] for c in checks)
            for k in ("emitted", "numeric", "xml", "matched")
        }
        errors = collections.Counter(
            c["stage"] + " " + c["reject"] for c in post if "reject" in c
        )
        control.update(
            attempted=sum(c["attempted"] for c in post),
            rebuild_called=sum(c["rebuild_called"] for c in post),
            reused=sum(c["stage"] == "reused_primary" for c in post),
            added_lo_calls=extra,
            added_seconds=seconds,
            rejections=dict(errors),
            joint_rate=control["matched"] / n,
            max_abs=max(
                (c["max_abs"] for c in checks if c["max_abs"] is not None), default=None
            ),
        )
        summary[m].update(
            shared_astar_control=control,
            builder_lo_calls=calls,
            mean_lo_calls=calls / n,
            mean_seconds_per_emit=total / counts["raw"] if counts["raw"] else None,
        )

        def value(x):
            return "—" if x is None else f"{x:.3g}"

        costs.append(
            f"|{m[:2]}|{calls}|{calls/n:.2f}|{total/n:.2f}|{value(summary[m]['mean_seconds_per_emit'])}|{extra}|{seconds/n:.2f}|"
        )
        controls.append(
            f"|{m[:2]}|{control['attempted']}|{control['rebuild_called']}|{control['reused']}|{control['emitted']}|{control['numeric']}|{control['xml']}|{control['matched']}/{n} ({control['joint_rate']:.2%})|{value(control['max_abs'])}|"
        )
        if errors:
            breakdown.append(
                "- "
                + m[:2]
                + "　"
                + "，".join(f"`{a}` × {v}" for a, v in errors.items())
            )
        for x, c, z in zip(group, post, checks):
            vals_row = [
                m[:2],
                x["book"],
                x["seed"],
                *(int(x["score"][k]) for k in METRICS),
                x["lo_runs"],
                round(x["seconds"], 2),
                c["lo_runs"],
                round(c["seconds"], 2),
                c["stage"],
                value(z["max_abs"]),
                int(z["xml"]) if z["emitted"] else "—",
                int(z["matched"]),
            ]
            individual.append("|" + "|".join(map(str, vals_row)) + "|")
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
        "## 共享 A* 对照",
        "",
        "主表 M0–M2 未调用 A*，其配对为零属于设计结果。对照使用同一冻结重建器，对已出题的原靶格、原错误直接尝试，不重抽。由 H 还原同型连续区间、依赖闭包和两驱动，保留错引新增引用。准备失败或原件参考情景重算失败均单列。M3 复用主流程配对，不重复计费。数值和 XML 分别计数，联合率分母为全档运行。最大差仅汇总可计算项。准备失败的候选不具备重建输入条件，计入全流程分母。",
        "",
        "|方法|送入对照|新增进入 rebuild|复用|交付|数值通过|XML 通过|联合率|最大绝对差|",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        *controls,
        "",
        *breakdown,
        "",
        "prepare 表示驱动或闭包准备失败，reference 表示参考值获取失败，rebuild 表示进入冻结重建器后失败。unverified series 后的空列表表示未发现预存违例，但靶格未通过同型序列内部位置检查。emitted 表示交付四态，reused_primary 表示复用 M3 配对。",
        "",
        "共享对照仍包含候选筛选造成的差异。M3 在出题前已通过重建门禁，其他三档首次交付后不再重抽，因此联合率衡量各方法产物对同一重建流程的适配程度。",
        "",
        "## 构题端真实成本",
        "",
        "LO 7.3.7.2 单路。每次实际 cold 转换计一次，包含失败尝试，不含缓存命中与版本查询。主流程和共享对照分开计时，均摊至每档全部运行。秒/出题按主流程总秒数除以四态交付数。",
        "",
        "|方法|主 LO 总次数|主 LO 次/运行|主秒/运行|秒/出题|共享新增 LO 总次数|共享新增秒/运行|",
        "|---|---:|---:|---:|---:|---:|---:|",
        *costs,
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
        f"M2 与 M3 同底稿同种子有 {sum(bool(x) and x==y for x,y in zip(a,b))}/{len(a)} 组错件逐字节相同。M2 和 M3 的种子仅打破排序并列，重复题不能视作独立样本。耗时含被拒尝试，单路串行累计墙钟时间，受机器负载影响，未计独立裁判和事后共享对照。",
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
            "H、U 各自独立扫描连续至少三格的数值或公式。纵向按左侧全体文本标题分段，只审查两侧平移一致公式之间的孤立断层，排除邻接同型组与直接来源为点号的零占位。纯内部一致性无业务先验，无法判定端点或缺乏同型邻居的业务错误。A* 须为 Inputs 与 Schedule 两表，独立沿引用次序映射目标及上游，在基线和四探针下最大绝对差 ≤ 1e-10，且 U/H 的公式坐标、单元格类型、子元素序列及 `<v>` 存在性与空值状态一致。配对判定只读落盘文件。",
            "",
            "匿名表按方法分层随机抽取，每档最多三组。交由保管人按私钥仅分发匿名四态，人工复核尚未进行。冻结配置禁止依据冷启动结果反向调参。公开复核仅使用白名单包 `taskH_public_review.zip`，不含私钥、原件、历史归档和抽样种子值。本地文件系统可能不支持按文件限制权限。",
        ]
    )
    if build["dev"]:
        lines += [
            "",
            "四份已暴露开发底稿仅作框架验证，不能外推。正式表一待 61 族获准开封后，在本目录运行 `python run_builder_ablation.py --input-dir <授权扁平目录>`，结果另存 runs 下。",
        ]
    lines += [
        "",
        "## 分底稿与种子的重复测量",
        "",
        "1 表示通过，0 表示未通过，— 表示无可核验文件或数值。每档三次种子重复不增加独立底稿数。",
        "",
        "|方法|底稿|种子|出题|稳定|见证|唯一|主配对|有效|主 LO|主秒|新增 LO|新增秒|共享阶段|最大差|XML|共享配对|",
        "|" + "---|" * 17,
        *individual,
        "",
        "## 冻结构题库 SHA-256",
        "",
        "源目录 `v31_3_frozen_dev24/`，运行前后及自检逐文件核对。",
        "",
        *(f"- `{f}`　`{d}`" for f, d in cfg["modules"].items()),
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
    scores = [judge(out / "private" / x["folder"]) for x in build["rows"]]
    summarize(out, build, scores)
