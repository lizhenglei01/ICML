import sys, os, json, re, math, shutil, tempfile
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor

if __name__ == "__main__" and sys.executable != "/usr/bin/python3":
    os.execv("/usr/bin/python3", ["/usr/bin/python3", *sys.argv])
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
D = ROOT / "v30_taskD_grader_calibration"
sys.path.extend(
    [
        str(D),
        str(ROOT / "v27_p0_preflight_and_comparator_fix"),
        "/home/lzl/anaconda3/lib/python3.13/site-packages",
    ]
)
import openpyxl as xl
from openpyxl.formula import Tokenizer
from openpyxl.utils import range_boundaries, get_column_letter


K = 4
METHODS = ("R_only", "Dual_union", "Dual_priority")
TOLS = {"business": 1e-10, "exact": 0}
FILL = {
    "Dell": ["B1", "C1"],
    "CG": ["B6", "B12"],
    "Amazon": ["S4", "C9"],
    "TCS": ["D7", "E7"],
    **{
        m: ["E3"]
        for m in (
            "aviation_mro",
            "regional_healthcare",
            "renewable_energy",
            "semiconductor",
        )
    },
}


def number(x):
    return type(x) in (float, int) and abs(x) <= sys.float_info.max and math.isfinite(x)


def extract_refs(formula, default_sheet):
    if not isinstance(formula, str):
        raise ValueError("formula")
    out = []
    for token in Tokenizer("=" + formula.removeprefix("=")).items:
        if (
            token.type == "FUNC"
            and token.subtype == "OPEN"
            and token.value.upper()
            not in ("SUM(", "MIN(", "MAX(", "IF(", "ABS(", "ROUND(")
        ):
            raise ValueError(token.value)
        if token.subtype == "ERROR":
            raise ValueError(token.value)
        if token.subtype != "RANGE":
            continue
        m = re.fullmatch(
            r"(?:(?P<s>'(?:[^']|'')+'|[\w.]+)!)?(?P<c>\$?[a-zA-Z]{1,3}\$?[1-9]\d*(?::\$?[a-zA-Z]{1,3}\$?[1-9]\d*)?)",
            token.value,
        )
        if not m:
            raise ValueError(token.value)
        sh = m["s"] or default_sheet
        if sh.startswith("'"):
            sh = sh[1:-1].replace("''", "'")
        if any(c in sh for c in "[]:!"):
            raise ValueError(sh)
        a, b, c, d = range_boundaries(m["c"].replace("$", "").upper())
        if not (
            1 <= a <= c <= 16384
            and 1 <= b <= d <= 1048576
            and (c - a + 1) * (d - b + 1) <= 10000
        ):
            raise ValueError(token.value)
        out.extend(
            f"{sh}!{get_column_letter(i)}{j}"
            for j in range(b, d + 1)
            for i in range(a, c + 1)
        )
    return list(dict.fromkeys(out))


def plan(o, mode):
    s = o["sheet"]
    r, c = [extract_refs(o[k], s) for k in ("reference", "candidate")]
    if not r or s + "!" + o["target"] in r + c:
        raise ValueError("invalid reference")
    if mode == "R_only":
        order = r
    elif mode == "Dual_union":
        order = r + c
    elif mode == "Dual_priority":
        missing = [a for a in r if a not in c]
        extra = [a for a in c if a not in r]
        order = [
            g[i]
            for i in range(max(len(missing), len(extra)))
            for g in (missing, extra)
            if i < len(g)
        ] + r
    else:
        raise ValueError(mode)
    return list(dict.fromkeys(order + [s + "!" + x for x in FILL[o["master"]]]))[:K]


def static(o, tol):
    return (
        o.get("type_ok") is True
        and number(o.get("base"))
        and number(o.get("ref"))
        and abs(o["base"] - o["ref"]) <= tol
        and o["strict"]["changes"] == []
    )


def judge(o, mode, tol=1e-10):
    def result(status):
        return dict(status=status, passed=status == "passed")

    stop = result("stopped_missing_evidence")
    if not static(o, tol):
        return result("failed_static")
    if mode == "static_only" or o["dynamic"] is False:
        return result("passed")
    try:
        expected = plan(o, mode)
        ps = o[mode]
        if (
            len(expected) != K
            or len({a.casefold() for a in expected}) != K
            or not isinstance(ps, list)
            or len(ps) != K
            or o.get("supported") is not True
        ):
            return stop
        match = True
        for i, p in enumerate(ps):
            if (
                p["addr"] != expected[i]
                or p["independent"] is not True
                or p["reset_ok"] is not True
            ):
                return stop
            if not all(
                number(p.get(k)) for k in ("before", "after", "candidate", "ref")
            ):
                return stop
            if p["before"] == p["after"] or p["after"] != p["before"] * 1.03:
                return stop
            match &= abs(p["candidate"] - p["ref"]) <= tol
        if not any(p["ref"] != o["ref"] for p in ps):
            return stop
        return result("passed" if match else "failed_response")
    except Exception:
        return stop


def valid_type(base, dynamic, data_type, value):
    return number(base) and (data_type == "f" if dynamic else number(value))


def read(cell):
    if (
        cell.Error
        or cell.FormulaResultType.value != "VALUE"
        or cell.NumberFormat % 10000 == 99
    ):
        raise ValueError((cell.Formula, cell.Error, cell.FormulaResultType.value))
    return cell.Value


def evaluate(d, r, tmp, control=None):
    from calc import book
    from strict_comparator import strict_compare

    s, t = r["sheet"], r["target"]
    src, dst = tmp / "a.xlsx", tmp / "b.xlsx"
    shutil.copyfile(D / r["input"], src)
    shutil.copyfile(D / r["file"], dst)
    if control:
        import zipfile

        with zipfile.ZipFile(dst) as z, zipfile.ZipFile(
            tmp / "control.xlsx", "w"
        ) as out:
            for item in z.infolist():
                data = z.read(item)
                if item.filename == r["part"]:
                    data = data.replace(
                        ("<f>" + r["reference"][1:] + "</f>").encode(),
                        ("<f>" + control[1:] + "</f>").encode(),
                        1,
                    )
                out.writestr(item, data)
        dst = tmp / "control.xlsx"
    cell = xl.load_workbook(dst)[s][t]
    if control:
        assert cell.value == control
    o = dict(
        r, candidate=cell.value, strict=strict_compare(src, dst, s, t), supported=False
    )

    def pair():
        with book(d, src, s) as (a, x), book(d, dst, s) as (b, y):
            if r["dynamic"]:
                x(t).Formula = r["reference"]
                a.calculateAll()
            yield a, b, x, y

    from contextlib import contextmanager

    fresh = contextmanager(pair)

    def at(doc, addr):
        sheet, pos = addr.rsplit("!", 1)
        return doc.Sheets.getByName(sheet).getCellRangeByName(pos)

    with fresh() as (a, b, x, y):
        o["ref"] = read(x(t))
        try:
            o["base"] = read(y(t))
        except ValueError:
            o["base"] = None
        o["type_ok"] = valid_type(o["base"], r["dynamic"], cell.data_type, cell.value)
        assert abs(o["ref"] - r["business_base"]) < 1e-10
        if r["dynamic"] and static(o, 1e-10):
            try:
                for addr in set(
                    extract_refs(r["reference"], s) + extract_refs(cell.value, s)
                ):
                    if read(at(a, addr)) != read(at(b, addr)):
                        raise ValueError(addr)
                o["supported"] = True
            except Exception as e:
                o["issue"] = str(e)
    for mode in METHODS:
        o[mode] = []
        if o["supported"]:
            try:
                for addr in plan(o, mode):
                    with fresh() as (a, b, x, y):
                        u, v = at(a, addr), at(b, addr)
                        seed = read(u)
                        if (
                            read(v) != seed
                            or read(x(t)) != o["ref"]
                            or read(y(t)) != o["base"]
                        ):
                            raise ValueError("dirty start")
                        new = seed * 1.03
                        u.Value = v.Value = new
                        a.calculateAll()
                        b.calculateAll()
                        if read(u) != new or read(v) != new:
                            raise ValueError("write")
                        p = dict(
                            addr=addr,
                            before=seed,
                            after=new,
                            ref=read(x(t)),
                            candidate=read(y(t)),
                            independent=True,
                        )
                    p["reset_ok"] = True
                    o[mode].append(p)
            except Exception as e:
                o.setdefault("issues", {})[mode] = str(e)
    o["scores"] = {
        k: {m: judge(o, m, tol) for m in ("static_only", *METHODS)}
        for k, tol in TOLS.items()
    }
    print(r["master"], r["kind"], o.get("issue"), o.get("issues"), flush=True)
    return o


def batch(group):
    from calc import office

    with office() as d, tempfile.TemporaryDirectory() as tmp:
        return [evaluate(d, r, Path(tmp), control) for r, control in group]


def main():
    suite = json.loads((D / "suite.json").read_text())
    jobs = [(r, None) for r in suite]
    for r in suite:
        if r["kind"] == "gold_exact":
            extra = next(
                q
                for q in suite
                if q["master"] == r["master"] and q["kind"] == "extra_wrong_ref"
            )
            sh = r["sheet"]
            x = next(
                a.split("!")[-1]
                for a in extract_refs(
                    xl.load_workbook(D / extra["file"])[sh][r["target"]].value, sh
                )
                if a not in extract_refs(r["reference"], sh)
            )
            jobs.append(
                (dict(r, kind="cancel_extra"), f'=({r["reference"][1:]})+({x}-{x})')
            )
    with ProcessPoolExecutor(8) as pool:
        groups = list(pool.map(batch, [jobs[i::8] for i in range(8)]))
    rows = [groups[i % 8][i // 8] for i in range(len(jobs))]
    baseline = json.loads((D / "calibration_results.json").read_text())["rows"]
    assert len(baseline) == len(suite) == 88
    for q, r in zip(baseline, rows):
        assert (q["master"], q["kind"]) == (r["master"], r["kind"])
        r["v30_pass"] = q["pass"]
    (HERE / "calibration_v31_results.json").write_text(
        json.dumps(
            dict(k=K, rows=rows[:88], controls=rows[88:]),
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
            default=str,
        )
    )


if __name__ == "__main__":
    main()
