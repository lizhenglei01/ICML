"""Offline, template-separated holdouts. All paths below are local archive paths."""

from pathlib import Path as P
from lxml import etree as ET
from openpyxl.formula.translate import Translator
from openpyxl.utils import get_column_letter as col, coordinate_to_tuple
from cfbench.v31_confirmatory_6x3 import fixed_address, sha
from cfbench.v30_semisynthetic_bench import classify_s2_error
import re, json, math, zipfile, tempfile, random, subprocess, shutil, sys, traceback
from functools import lru_cache

ROOT = (
    P(__file__).resolve().parents[1]
    / "artifacts_research_archive/phase3_mechanism_local/data_v33"
)
SEED = 20261221
# Indices into a deterministic, manually checked list of percentages.
PICKS = dict(
    dbg03=0,
    dbg04=1,
    dbg05=1,
    dbg07=6,
    dbg08=1,
    dbg09=1,
    dbg10=0,
    fm03=0,
    fm05=0,
    fm06=3,
    fm08=3,
    fm11=7,
    fm13=3,
    fm14=54,
    fm16=3,
    fm18=3,
    fm19=8,
    fm20=1,
)
DRIVER = dict(
    dbg09=("Operating Cases", "G12"),
    fm08=("DCF Valuation", "C58"),
    fm11=("DCF", "C24"),
    fm13=("DCF", "C26"),
    fm19=("DCF", "C26"),
    fm16=("Assumptions", "I28"),
)
# Conservative exceptions for specific continuous operating amounts and ratios.
DRIVER.update(
    dbg09=("Financials", "F15"),
    fm18=("Ratio Analysis", "G15"),
    fm16=("Assumptions", "F39"),
    dbg08=("Operating Model + DCF", "C98"),
    fm05=("Dashboard", "H11"),
)
AMOUNTS = {("Financials", "F15"), ("Ratio Analysis", "G15")}
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def dump(p, x):
    p.write_text(json.dumps(x, indent=2, ensure_ascii=False, allow_nan=False))


def read(p):
    return json.loads(p.read_text())


def sheets(z):
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    links = {
        r.get("Id"): r.get("Target").replace("/xl/", "")
        for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    }
    return {
        s.get("name"): "xl/"
        + links[
            s.get(
                "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
            )
        ]
        for s in wb.find(NS + "sheets")
        if "worksheets/"
        in links[
            s.get(
                "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
            )
        ]
    }


def book(p, values=False):
    result = {}
    errors = []
    with zipfile.ZipFile(p) as z:
        for sn, name in sheets(z).items():
            root = ET.fromstring(z.read(name))
            for c in root.iter(NS + "c"):
                key = sn, c.get("r")
                f = c.find(NS + "f")
                v = c.findtext(NS + "v")
                typ = c.get("t", "n")
                if typ == "e":
                    errors.append([*key, v])
                if f is not None and not values:
                    val = "=" + (f.text or "")
                elif typ == "n" and v:
                    val = float(v)
                elif typ == "inlineStr":
                    val = "".join(c.itertext())
                else:
                    val = v
                if val is not None:
                    result[key] = val
            del root
    if errors:
        raise ValueError((p.name, len(errors), errors[:3]))
    return result


def patch(src, dest, changes):
    pending = set(changes)
    with zipfile.ZipFile(src) as z, zipfile.ZipFile(
        dest, "w", zipfile.ZIP_DEFLATED
    ) as out:
        targets = {
            name: sn
            for sn, name in sheets(z).items()
            if any(k[0] == sn for k in changes)
        }
        for name in z.namelist():
            raw = z.read(name)
            if name in targets:
                sn = targets[name]
                tree = ET.fromstring(raw)
                for c in tree.iter(NS + "c"):
                    k = sn, c.get("r")
                    if k not in pending:
                        continue
                    pending.remove(k)
                    v = changes[k]
                    for e in list(c):
                        c.remove(e)
                    c.set("t", "n")
                    if isinstance(v, str):
                        ET.SubElement(c, NS + "f").text = v[1:]
                    else:
                        ET.SubElement(c, NS + "v").text = str(v)
                raw = ET.tostring(tree)
            out.writestr(name, raw)
    assert not pending, pending


def recalc(t, files):
    out = t / "recalc"
    out.mkdir(exist_ok=True)
    assert shutil.disk_usage(ROOT).free > 2**30
    r = subprocess.run(
        [
            "libreoffice",
            "-env:UserInstallation=" + (t / "profile").as_uri(),
            "--headless",
            "--convert-to",
            "xlsx",
            "--outdir",
            str(out),
            *map(str, files),
        ],
        capture_output=True,
        timeout=360,
    )
    r.check_returncode()
    assert all((out / f.name).is_file() for f in files)
    return out


def eq(a, b):
    return a == b or (
        type(a) == type(b) == float and math.isclose(a, b, abs_tol=1e-8, rel_tol=1e-9)
    )


def guard(old, new, inputs):
    changed = {k for k in old if old[k] != new.get(k)}
    assert changed == set(inputs)
    for k in changed:
        a, b = old[k], new[k]
        assert type(a) == type(b) == float and (
            0 < a < 1 and 0 < b < 1 or k in AMOUNTS and a > 1 and 1 < b / a < 1.01
        )
    numbers = set()
    for k, v in old.items():
        if isinstance(v, str) and v.startswith("="):
            for n in re.findall(r"(?<![\w.])(?:\d*\.\d+)(?:[eE][-+]?\d+)?", v):
                numbers.add(float(n))
    assert not any(abs(old[k]) in numbers for k in changed), "embedded literal drift"
    return len(numbers)


def blind(t, before, after, formulas, v0, v1):
    # No arm or injected target is used. Test displaced adjacent formulas on copies.
    affected = {k for k in v0 if not eq(v0[k], v1.get(k))}
    assert len(affected) > 1, "inactive scenario"
    checks = []
    newzero = []
    for sn, addr in affected:
        f = formulas.get((sn, addr))
        if not str(f).startswith("="):
            continue
        if v0[sn, addr] == 0 and abs(v1[sn, addr]) > 1e-6:
            newzero.append((sn, addr))
        row, j = coordinate_to_tuple(addr)
        for side in (-1, 1):
            if j + side < 1:
                continue
            other = col(j + side) + str(row)
            g = formulas.get((sn, other))
            if not str(g).startswith("="):
                continue
            trans = Translator(g, origin=other).translate_formula(addr)
            if trans != f:
                checks.append((sn, addr, trans))
    assert not newzero, ("zero/identity changed", newzero[:5])
    # Also test unchanged destinations when a neighboring dependency changes.
    for sn, addr in list(affected):
        row, j = coordinate_to_tuple(addr)
        for h in (-1, 1):
            if j + h < 1:
                continue
            other = col(j + h) + str(row)
            g = formulas.get((sn, addr))
            f = formulas.get((sn, other))
            if (
                not str(f).startswith("=")
                or not str(g).startswith("=")
                or (sn, other) in affected
            ):
                continue
            trans = Translator(g, origin=addr).translate_formula(other)
            if trans != f:
                checks.append((sn, other, trans))
    # Append independent evaluations away from the used area. Their references retain original addresses.
    if checks:
        loc = {}
        for k in formulas:
            loc[k[0]] = max(loc.get(k[0], 0), coordinate_to_tuple(k[1])[0])
        from collections import defaultdict

        probes = defaultdict(dict)
        for sn, addr, expr in checks:
            loc[sn] += 1
            probes[sn]["A" + str(loc[sn])] = (addr, expr)
        copies = []
        for index, src in enumerate([before, after]):
            dst = t / f"blind{index}.xlsx"
            copies.append(dst)
            with zipfile.ZipFile(src) as z, zipfile.ZipFile(
                dst, "w", zipfile.ZIP_DEFLATED
            ) as out:
                names = {path: sn for sn, path in sheets(z).items() if sn in probes}
                for name in z.namelist():
                    raw = z.read(name)
                    if name in names:
                        tree = ET.fromstring(raw)
                        body = tree.find(NS + "sheetData")
                        for addr, (ref, expr) in probes[names[name]].items():
                            r = ET.SubElement(body, NS + "row", r=addr[1:])
                            c = ET.SubElement(r, NS + "c", r=addr)
                            ET.SubElement(c, NS + "f").text = (
                                "IFERROR(" + expr[1:] + ",-999999999987)"
                            )
                        raw = ET.tostring(tree)
                    out.writestr(name, raw)
        out = recalc(t, copies)
        a, b = [book(out / f.name, True) for f in copies]
        for sn in probes:
            for addr, (ref, expr) in probes[sn].items():
                assert (sn, addr) in a and (sn, addr) in b
                assert not (
                    eq(a[sn, addr], v0.get((sn, ref)))
                    and not eq(b[sn, addr], v1.get((sn, ref)))
                ), ("neighbor divergence", sn, ref, expr)
    return dict(changed=len(affected), translations=len(checks), zero_identity_breaks=0)


def grade(gold, sub, key, arm):
    delta = {
        k
        for k in gold.keys() | sub.keys()
        if fixed_address(gold.get(k)) != fixed_address(sub.get(k))
    }
    if delta - {key}:
        return "PROTECTED"
    if not delta:
        return "PASS"
    c = classify_s2_error(sub.get(key), gold[key])
    if c == "unknown" and "!" in str(sub.get(key)):
        c = "crossref"
    return c.upper()


def build(a):
    r = ROOT
    src = r / "raw" / f"{a}.xlsx"
    d = r / "suite" / a
    d.mkdir(exist_ok=True, parents=True)
    gold = d / "gold.xlsx"
    rng = random.Random(str(SEED) + a)
    names, rows, drivers, _ = read(r / "pairs" / a)
    t, q = rows[PICKS[a]]
    k = names[t[0]], t[1]
    ref = names[q[0]], q[1]
    raw = book(src)
    base = book(r / "lo" / src.name, True)
    assert t[4] and q[4] and ref[0] != k[0] and type(raw[ref]) == float
    drv = DRIVER[a] if a in DRIVER else (names[drivers[0][0]], drivers[0][1])
    new = round(raw[drv] * (1 + rng.uniform(0.002, 0.009)), 9)
    patch(src, gold, {drv: new})
    healthy = book(gold)
    n = guard(raw, healthy, [drv])
    with tempfile.TemporaryDirectory(dir="/dev/shm") as tmp:
        tmp = P(tmp)
        out = recalc(tmp, [gold])
        v = book(out / gold.name, True)
        info = blind(tmp, src, gold, raw, base, v)
        fx = healthy[k]
        y = v[k]
        ratio = v[ref] / y
        assert 0.5 <= ratio <= 1.5 and not eq(y, v[ref])
        hard = float(f"{y:.4g}")
        if hard == y:
            hard = round(y * 1.001, 10)
        assert 0 < abs(hard / y - 1) <= 0.01
        changes = {
            "double": f"=({fx[1:]})+({fx[1:]})",
            "hardcode": hard,
            "crossref": "='" + ref[0].replace("'", "''") + "'!" + ref[1],
        }
        cases = {}
        for arm, bad in changes.items():
            pub = d / arm / "public"
            inp = pub / "input/model.xlsx"
            inp.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(
                ROOT.parent / "data_v31/fm02_double/public/TASK.md", pub / "TASK.md"
            )
            patch(gold, inp, {k: bad})
            shutil.copyfile(inp, tmp / (arm + ".xlsx"))
            obs = book(inp)
            assert grade(healthy, obs, k, arm) == arm.upper(), (
                arm,
                grade(healthy, obs, k, arm),
            )
            assert grade(healthy, book(gold), k, arm) == "PASS"
            restore = tmp / "restore.xlsx"
            damage = tmp / "damage.xlsx"
            patch(inp, restore, {k: fx})
            assert grade(healthy, book(restore), k, arm) == "PASS"
            patch(restore, damage, {drv: new * 1.01})
            assert grade(healthy, book(damage), k, arm) == "PROTECTED"
            patch(damage, restore, {drv: new})
            assert grade(healthy, book(restore), k, arm) == "PASS"
            cases[arm] = dict(
                path=str(inp.relative_to(ROOT)),
                sha=sha(inp),
                codes=[arm.upper(), "PASS", "PASS", "PROTECTED", "PASS"],
            )
        out = recalc(tmp, [tmp / (arm + ".xlsx") for arm in changes])
        for arm in changes:
            values = book(out / (arm + ".xlsx"), True)
            assert eq(
                values[k], dict(double=y * 2, hardcode=hard, crossref=v[ref])[arm]
            )
            cases[arm].update(errors=0, lo=values[k])
        dump(
            d / "audit.json",
            dict(
                id=a,
                seed=SEED,
                source=read(ROOT / "screen.json")[a],
                gold_sha=sha(gold),
                driver=[*drv, raw[drv], new],
                embedded=n,
                blind=info,
                target=[*k, t[3], fx, y],
                crossref=[*ref, q[3], v[ref]],
                unit="percentage",
                ratio=ratio,
                relative_error=abs(hard / y - 1),
                cases=cases,
            ),
        )


if __name__ == "__main__":
    for a in sys.argv[1:] or list(PICKS):
        try:
            build(a)
            print(a, "PASS", flush=True)
        except Exception as exc:
            print(a, "FAIL", str(exc)[:250], flush=True)
            traceback.print_exc()


def inventory():
    from research_archive import verify_inventory

    screen = read(ROOT / "screen.json")
    extra = read(ROOT / "extra.json")
    kin = read(ROOT / "kinship.json")
    # Conservative named-sheet similarity screen, plus exact and normalized formula fingerprints.
    drop = {
        "fm11": "与 fm13 同一估值模板簇",
        "fm19": "与 fm13 同一估值模板簇",
        "fm20": "与 fm06 有相似报表布局，保守排除",
    }
    candidates = []
    families = {}
    receipt = {}
    excluded = {}

    def include(p):
        h = sha(p)
        receipt[str(p.relative_to(ROOT))] = dict(bytes=p.stat().st_size, sha256=h)
        return h

    for a, r in screen.items():
        if a in drop:
            excluded[a] = drop[a]
            continue
        if a.startswith("t"):
            excluded[a] = "教学模板，非企业模型"
            continue
        if r.get("skip") == "dev":
            excluded[a] = "开发集来源"
            continue
        if r.get("errors", extra.get(r["source"])) != 0:
            excluded[a] = "源重算错误或不合格"
            continue
        d = ROOT / "suite" / a
        if not (d / "audit.json").exists():
            excluded[a] = "离线验收未通过"
            continue
        audit = read(d / "audit.json")
        assert audit["source"]["structure"] == r["structure"] and audit[
            "gold_sha"
        ] == include(d / "gold.xlsx")
        assert (
            audit["blind"]["changed"] > 1 and not audit["blind"]["zero_identity_breaks"]
        )
        assert (
            0.5 <= audit["ratio"] <= 1.5
            and audit["ratio"] != 1
            and 0 < audit["relative_error"] < 0.01
        )
        assert set(audit["cases"]) == {"crossref", "hardcode", "double"}
        include(d / "audit.json")
        for arm, row in audit["cases"].items():
            path = ROOT / row["path"]
            assert include(path) == row["sha"]
            assert include(path.parents[1] / "TASK.md") == sha(
                ROOT.parent / "data_v31/fm02_double/public/TASK.md"
            )
            assert (
                row["codes"] == [arm.upper(), "PASS", "PASS", "PROTECTED", "PASS"]
                and row["errors"] == 0
            )
        candidates.append(a)
        families[a] = audit
    for k in ("source_hash", "structure"):
        assert len({screen[a][k] for a in candidates}) == len(candidates)
    old = ["dbg01", "dbg02", "fm01", "fm02", "fm12", "fm15"]
    for a, b, x, y, z in kin:
        if a in candidates + old and b in candidates + old:
            assert x < 0.3 and y < 0.45 and z < 0.3, (a, b, x, y, z)
    n = len(candidates)
    assert n <= 24
    result = dict(
        families=families,
        excluded=excluded,
        template_folders=len(screen),
        preliminary=19,
        n=n,
        cases=n * 3,
        seed=SEED,
        comparison=kin,
    )
    dump(ROOT / "v33_holdout_inventory.json", result)
    for f in [
        "screen.json",
        "extra.json",
        "kinship.json",
        "v33_holdout_inventory.json",
    ]:
        include(ROOT / f)
    dump(ROOT / "inventory.json", receipt)
    verify_inventory(ROOT)
    lines = [
        "# v33 企业底稿留出库",
        f"共 {len(screen)} 个来源目录。初筛 19 个多表零错候选，最终纳入 {n} 族、{3*n} 题。目标为 24 族。Hard80 与 ZIP 同源的底稿只计一次。ZIP 编号 dbg01、dbg02 分别对应旧 dbg02、dbg11。",
        "",
        "每族按种子仅调整一个选定连续业务假设，保留其他数值、结构零和开关。与原件仍有数值重叠。比较基准和新场景，阻止原为零的公式出现实质偏离。对发生响应的格及其相邻格，通过同表附加探针复算相邻平移公式，拦截从相等变为分歧的情形。对原本已不等的公式不作正确性推断。内嵌小数匹配是字面量筛查。上述方法不能保证全部会计恒等式成立。",
        "",
        "同一模板目录只取一份。公式坐标交集按较小集合归一，含表名和忽略表名两种阈值均为 0.30，含公式表名集合 Jaccard 阈值 0.45。阈值为筛选阶段规则，未预注册。独立性仅指来源和可见结构。源件经 openpyxl 清缓存，部分绘图和验证扩展有丢失警告，保护范围以重新保存的基线为准。",
        "",
        "所有目标与干扰值是百分率。独立 LibreOffice 重算金标及三臂，记录目标数值并检查整簿公式错误。单错、金标、定点恢复、非目标改值、恢复依次判分。每题公开目录只含中性 TASK 与 model.xlsx。",
        "",
        "|族|目标|干扰源|比值|硬编码相对偏差|响应格|平移探针|",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for a, t in families.items():
        lines.append(
            f"|{a}|{'!'.join(t['target'][:2])} {t['target'][2]}|{'!'.join(t['crossref'][:2])} {t['crossref'][2]}|{t['ratio']:.4f}|{t['relative_error']:.4%}|{t['blind']['changed']}|{t['blind']['translations']}|"
        )
    lines += ["", "## 排除记录", ""] + [
        f"- {a}　{reason}" for a, reason in excluded.items()
    ]
    (ROOT / "v33_holdout_inventory.md").write_text("\n".join(lines) + "\n")
    print(n, 3 * n, len(receipt), sha(ROOT / "inventory.json"))
