from pathlib import Path
import sys, io, re, json, itertools, random

ROOT = Path(__file__).resolve().parent
P4 = ROOT.parent / "p4_difficulty_dial_autobench"
sys.path[:0] = [str(P4), str(ROOT.parent / "p1_auto_clean_dynamic_grader")]
from auto_grader import Analysis, closure
from engine import patch, calc, values, diff
from anti_shortcut_audit import signature, outliers
from openpyxl.utils import get_column_letter as col
from openpyxl.utils.cell import coordinate_to_tuple

FAMILIES = "B5_006 C030 G019 B4_012 B5_030 B7_023 B5_008 B4_004".split()


def source(f):
    return P4 / "private" / f / "gold_nocache.workbook"


def label(s, r):
    return next(
        (
            c.value.strip()
            for c in s[r]
            if c.data_type == "s" and c.value and re.search("[a-zA-Z]", c.value)
        ),
        "",
    )


def formulas(w):
    return {
        (s.title, c.coordinate): c.value
        for s in w
        for c in s._cells.values()
        if c.data_type == "f" and isinstance(c.value, str)
    }


def runs(w):
    fs = formulas(w)
    for s in w:
        for row in s.rows:
            for sig, g in itertools.groupby(
                row,
                lambda c: (
                    signature((s.title, c.coordinate), c.value)
                    if (s.title, c.coordinate) in fs
                    else None
                ),
            ):
                cells = list(g)
                if sig and len(cells) >= 3:
                    yield s, cells


OPS = ["BLK_TRUNCATE_RANGE", "BLK_DROP_TERM", "BLK_SIGN_FLIP", "BLK_WRONG_ROW_REF"]
# Restrict arithmetic edits to labelled accounting identities.
identity = re.compile(
    r"^(?:total |net revenue$|net debt$|gross profit$|net (?:profit|income|change in cash)$|free cash flow$|equity value$|ending cash$|EBIT(?:DA)?$|operating profit|operating income|net working capital$)",
    re.I,
)


def variants(s, c, n):
    f = c.value
    name = label(s, c.row)
    if not name:
        return

    def live(sh, x, y):
        return abs(n.get((sh.title, x + str(y)), 0)) > 1e-8

    m = re.fullmatch(r"=(SUM|AVERAGE)\(([A-Z]+)(\d+):\2(\d+)\)", f)
    if m and identity.search(name):
        fn, x, start, end = m.groups()
        y = int(end)
        if (
            int(start) < y == c.row - 1
            and live(s, x, y)
            and all(label(s, j) for j in range(int(start), y + 1))
        ):
            yield 0, f"={fn}({x}{start}:{x}{y-1})", label(
                s, y
            ), f"第{start}至{y}行是连续明细，{name} 的范围须包含紧邻的第{y}行。"
    if identity.search(name) and re.fullmatch(r"=\+?[A-Z]+\d+(?:[+-][A-Z]+\d+)+", f):
        m = re.search(r"([+-])([A-Z]+)(\d+)$", f)
        sign, x, y = m.groups()
        ref = label(s, int(y))
        if ref and live(s, x, y):
            for op in (1, 2):
                why = f'{name} 应{"扣除" if sign=="-" else "加上"}第{y}行 {ref}，当前公式{"漏掉该项" if op==1 else "方向相反"}。'
                yield op, f[: m.start()] + (
                    "" if op == 1 else ("+" if sign == "-" else "-") + x + y
                ), ref, why
    m = re.fullmatch(r"=\+?(?:'([^']+)'!)?([A-Z]+)(\d+)(?:/[A-Z]+\d+(?:-1)?)?", f)
    if m:
        sh, x, y = m.groups()
        t = s.parent[sh] if sh else s
        y = int(y)
        old = label(t, y)
        peg = name == "PEG Ratio" and old.startswith("P/E")
        if not (peg or sh or f.endswith("-1")):
            return
        if (
            not old
            or not (peg or name.casefold() == old.casefold())
            or not live(t, x, y)
        ):
            return
        for j in (y - 1, y + 1):
            if j < 1 or not live(t, x, j):
                continue
            wrong = label(t, j)
            if wrong and wrong.casefold() != old.casefold() and "%" not in wrong:
                why = (
                    "PEG 的分子应为市盈率" if peg else "目标指标与来源行同名"
                ) + f"，应取 {t.title} 第{y}行，而非第{j}行。"
                yield 3, f[: m.start(3)] + str(j) + f[
                    m.end(3) :
                ], old + " → " + wrong, why


def candidates(a, n):
    for s, cells in runs(a.w):
        keys = [(s.title, c.coordinate) for c in cells]
        if any(not n.get(k) for k in keys):
            continue
        choices = [list(variants(s, c, n)) for c in cells]
        for group in zip(*choices):
            op, _, ref, why = group[0]
            if any((i, r) != (op, ref) for i, _, r, _ in group):
                continue
            edits = {k: v[1] for k, v in zip(keys, group)}
            if len({signature(k, f) for k, f in edits.items()}) != 1:
                continue
            yield dict(
                sheet=s.title,
                cell_range=cells[0].coordinate + ":" + cells[-1].coordinate,
                L=len(keys),
                row_label=label(s, cells[0].row),
                operator=OPS[op],
                gold=cells[0].value,
                mutated=group[0][1],
                reference=ref,
                why=why,
                edits=edits,
            )


def prepare(path):
    gold = patch(anonymize(Path(path).read_bytes()))
    a = Analysis(io.BytesIO(gold), {})
    ((n, e),) = calc([gold])
    if e:
        raise ValueError("baseline errors")
    blocks = list(candidates(a, n))
    roots = set().union(*(b["edits"] for b in blocks))
    inputs = sorted(
        k
        for k in closure(a.edges, roots) - a.edges.keys()
        if n.get(k) and not a.guard(k)
    )
    drivers = {k: n[k] * (1.03 + i % 17 * 0.002) for i, k in enumerate(inputs)}
    ((v, errors),) = calc([patch(gold, drivers)])
    if errors:
        raise ValueError("perturbation errors")
    changed = diff(n, v) & v.keys()
    return gold, a, n, drivers, [b for b in blocks if b["edits"].keys() <= changed]


def find_uniform_blocks(workbook_path):
    """Maximal horizontal runs with dynamic witnesses, before joint mutation screening."""
    return prepare(workbook_path)[-1]


def changes(blocks, mode):
    d = {}
    for b in blocks:
        items = list(b["edits"].items())
        if mode == "single_outlier":
            items = [items[len(items) // 2]]
        d.update(items)
    return d


def select(ctx, num_blocks, mode, layout, seed):
    gold, a, n, drivers, bs = ctx
    if mode not in ("single_outlier", "whole_block") or layout not in (
        "any",
        "same_sheet",
        "cross_sheet",
    ):
        raise ValueError("invalid mode/layout")
    lo, hi = (num_blocks, num_blocks) if type(num_blocks) == int else num_blocks
    if type(lo) != int or type(hi) != int or not 1 <= lo <= hi:
        raise ValueError("invalid count")
    rng = random.Random(seed)

    def rank(b):
        op = OPS.index(b["operator"])
        return (
            b["L"] < 5,
            (
                1
                if op == 2 and b["gold"].count("+") + b["gold"].count("-") == 1
                else (
                    2
                    if op == 1 and b["gold"].count("+") + b["gold"].count("-") == 1
                    else op
                )
            ),
            -b["L"],
            rng.random(),
        )

    pool = sorted(bs, key=rank)
    fs = formulas(a.w)
    counts = list(range(lo, min(hi, len(pool)) + 1))
    rng.shuffle(counts)

    def search(start, left, chosen):
        if not left:
            yield chosen
            return
        for j in range(start, len(pool) - left + 1):
            b = pool[j]
            if any(b["edits"].keys() & z["edits"].keys() for z in chosen):
                continue
            if layout == "cross_sheet" and any(
                z["sheet"] == b["sheet"] for z in chosen
            ):
                continue
            if layout == "same_sheet" and chosen and chosen[0]["sheet"] != b["sheet"]:
                continue
            yield from search(j + 1, left - 1, chosen + [b])

    for count in counts:
        if layout == "cross_sheet" and not 2 <= count <= len(
            {b["sheet"] for b in pool}
        ):
            continue
        for blocks in search(0, count, []):
            edits = changes(blocks, mode)
            hits = outliers(fs | edits) & edits.keys()
            if mode == "whole_block" and hits:
                continue
            if mode == "single_outlier" and any(
                b["L"] >= 5 and not hits.intersection(b["edits"]) for b in blocks
            ):
                continue
            broken = patch(gold, edits)
            base, mut, stress, hard = calc(
                [
                    patch(gold, drivers),
                    broken,
                    patch(broken, drivers),
                    patch(gold, {k: n[k] for k in edits}),
                ]
            )
            if (
                not hard[1]
                and not diff(n, hard[0])
                and all(
                    not e and edits.keys() <= diff(ref, v) & v.keys()
                    for ref, (v, e) in [(n, mut), (base[0], stress)]
                )
            ):
                return dict(
                    workbook=broken, blocks=blocks, drivers=drivers, edits=edits
                )
    raise ValueError("no verified layout")


def generate_block_parameterized(
    workbook_path, num_blocks, mode="whole_block", layout="any", seed=42
):
    return select(prepare(workbook_path), num_blocks, mode, layout, seed)


def anonymize(book):
    """Strip author and absolute-path metadata without reserializing worksheet formulas."""
    import zipfile
    from engine import E

    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(book)) as src, zipfile.ZipFile(out, "w") as dst:
        for part in src.namelist():
            raw = src.read(part)
            if part in (
                "xl/workbook.xml",
                "docProps/core.xml",
                "docProps/app.xml",
            ) or part.startswith("xl/comments"):
                xml = E.fromstring(raw)
                for node in xml.xpath('//*[local-name()="abs' + 'Path"]'):
                    wrapper = node.getparent().getparent()
                    if E.QName(wrapper).localname == "AlternateContent":
                        wrapper.getparent().remove(wrapper)
                    else:
                        node.getparent().remove(node)
                for node in xml.iter():
                    if isinstance(node.tag, str) and E.QName(node).localname in (
                        "creator",
                        "lastModifiedBy",
                        "author",
                        "Company",
                        "Manager",
                    ):
                        node.text = "Anonymous"
                raw = E.tostring(xml)
            dst.writestr(zipfile.ZipInfo(part), raw, compress_type=8, compresslevel=1)
    return out.getvalue()
