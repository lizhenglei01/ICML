import tempfile
import csv, json, sys, re, ast
from collections import Counter
from pathlib import Path
import trackC_v326 as t

assert __debug__
seen = set()


def guard(event, args):
    if event in ("socket.connect", "socket.getaddrinfo", "os.system"):
        raise AssertionError(event)
    if event == "subprocess.Popen":
        assert args[0] == "libreoffice"
    if event == "open" and isinstance(args[0], str) and args[0].endswith(".xlsx"):
        p = Path(args[0]).resolve()
        if not p.is_relative_to(tempfile.gettempdir()) and not p.is_relative_to(t.OUT):
            assert p == t.SOURCE.resolve() and args[1] == "r"
            seen.add(p)


sys.addaudithook(guard)


def read(name):
    data = json.loads((t.OUT / (name + ".json")).read_text())
    if "rows" in data:
        with (t.OUT / (name + ".csv")).open() as fp:
            assert list(csv.DictReader(fp)) == [
                {k: str(v) for k, v in row.items()} for row in data["rows"]
            ]
    return data


b = t.SOURCE.read_bytes()
g = t.s.Graph(t.s.read(b))
combo = read("c063_unsupported_combos")
assert combo == t.combos(g) and len(g.bad) == 231
assert Counter(
    tuple(sorted(set(re.findall(r"([A-Z]+)\(", t.s.cell(g.w, k).value.upper()))))
    for k in g.bad
) == {("ABS",): 154, ("ABS", "IFERROR"): 77}
assert t.scan("=ROUND(ABS(A1)^2,0)+IF(B1,1,0)")[0] == "ABS+ROUND+^"
assert t.scan("=ABS(IF(A1,1,0))")[0] == "ABS"
a = read("abs_only_ablation")
assert a["original"] == t.build(b)
with t.patch.dict(
    t.s.Graph.__init__.__globals__, parse=t.abs_parse, evaluate=t.abs_eval
):
    assert t.abs_eval(ast.parse("ABS(-3)", mode="eval").body, []) == 3
    g2 = t.s.Graph(t.s.read(b))
    assert set(g2.nodes) - set(g.nodes) == {
        k for k in g.bad if t.scan(t.s.cell(g.w, k).value)[0] == "ABS"
    }
    assert a["abs_only"] == t.build(b)
assert a["recovered"] == combo["abs_only"] == 154
for z in (a["original"], a["abs_only"]):
    assert z["parsed"] + z["unsupported"] == 435
    assert sum(z["static_rejections"].values()) == z["parsed"]
    assert (
        z["attempted"] == z["strict_candidates"] == z["pairs"] == 0
        and not z["terminal_fallback"]
    )
d = read("c063_terminal32_single_factor")
assert d == t.terminals(b) and d["pool"] == 43 and d["interior"] == 32
rows = d["rows"]
assert len(rows) == 64 and len({r["injection_sha256"] for r in rows}) == 32
for i, (x, y) in enumerate(zip(rows[::2], rows[1::2]), 1):
    assert (
        x["point"] == y["point"] == "T%02d" % i
        and x["injection_sha256"] == y["injection_sha256"]
    )
    for r, rule, h, hit in [(x, "original", 0, 0), (y, "relaxed", 37, 1)]:
        assert (
            r["rule"],
            r["H_orig_alarms"],
            r["U_hits_target"],
            r["U_other_alarms"],
            r["unique_hit"],
            r["other_equals_H"],
        ) == (rule, h, hit, h, 0, 1)
assert seen == {t.SOURCE.resolve()} and a["new_unseal"] == a["model_calls"] == 0
assert not list(t.OUT.rglob("*.xlsx"))
public = "\n".join(
    p.read_text() for p in t.OUT.iterdir() if p.suffix in (".json", ".csv", ".md")
)
assert not re.search(
    r"(?i)/(media|home|tmp|mnt|root|users)/|[a-z]:\\|sk-[a-z0-9_-]{12,}|bearer\s|password|api[_-]?key|BEGIN .*PRIVATE KEY|\.xlsx",
    public,
)
for sh in g.w:
    for v in [sh.title] + [
        c.value for c in sh._cells.values() if c.data_type in ("s", "inlineStr")
    ]:
        if isinstance(v, str) and len(v.strip()) >= 5:
            assert v.strip().casefold() not in public.casefold()
print(
    "PASS 231 formulas, 154 recovered, 0 pairs, 32 paired injections, public artifact checks"
)
