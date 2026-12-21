from .headers import *
from cfbench.audit34.protect import examine, legacy, semantic, norm
from concurrent.futures import ProcessPoolExecutor
from openpyxl import Workbook


def run(f):
    g = gold(f)
    b = book(g)
    k = target(f)
    ref = b, legacy(g, k), semantic(g)
    rows = []
    for r in read(O / "labelled36.json"):
        if r["family"] != f:
            continue
        name = r["type"]
        path = (
            O
            / "samples"
            / f
            / (("amount_labelled" if name == "amount" else name) + ".xlsx")
        )
        assert sha(path) == r["sha"]
        d = examine(ref, path, k)
        assert d["current"] == r["current"] and d["fp"] == r["fp"]
        modified = bool(d["changes"] or d["properties"])
        assert modified == (name not in ["unchanged", "resave"])
        rows.append(
            [
                f,
                name,
                d["current"],
                bool(d["fp"]),
                modified,
                "reject" if modified else "pass",
            ]
        )
    for arm in arms:
        path = V / (f + "_" + arm) / "public/input/model.xlsx"
        v = hb.grade(b, book(path), k, arm)
        assert v == arm.upper()
        rows.append([f, arm, v, bool(legacy(path, k) != ref[1]), True, "reject"])
    print(f, len(rows), flush=True)
    return rows


def small():
    # Minimal typed copies using a numeric value from each development family.
    tests = [
        ("positive", "=Data!A1", "=+Data!A1", "pass"),
        ("quote", "=Data!A1", "='Data'!A1", "pass"),
        ("absolute", "=Data!A1", "=Data!$A$1", "pass"),
        ("space", '="A B"', '="AB"', "reject"),
        ("case", '="A"', '="a"', "reject"),
        ("dollar", '="A$1"', '="A1"', "reject"),
        ("escaped", '="a""b"', '="ab"', "reject"),
        ("sameRange", "=SUM(Data!A1:A1)", "=SUM(Data!A1)", "pass"),
        ("blank", "=Data!A1", "=Data!A1+Data!B1", "pending"),
        ("alias", "=Data!A1", "=Data!A2", "pending"),
    ]
    rows = []
    with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
        p = P(t) / "test.xlsx"
        q = P(t) / "edit.xlsx"
        for f in F:
            w = Workbook()
            w.active.title = "Data"
            w.active["A1"] = read(O / "registration_v2.json")["families"][f]["anchor"][
                0
            ]
            w.active["A2"] = "=A1"
            w.create_sheet("Result")["A1"] = "=Data!A1"
            w.save(p)
            for name, before, after, expected in tests:
                w["Result"]["A1"] = before
                w.save(p)
                w["Result"]["A1"] = after
                w.save(q)
                key = ("Result", "A1")
                a = book(p)
                b = book(q)
                raw = hb.grade(a, b, key, "double")
                alert = legacy(p, None) != legacy(q, None)
                assert alert and a[key] == before and b[key] == after
                if before.startswith('="'):
                    decision = "reject" if before != after else "pass"
                elif norm(before) == norm(after) or (before, after) == (
                    "=SUM(Data!A1:A1)",
                    "=SUM(Data!A1)",
                ):
                    decision = "pass"
                else:
                    decision = "pending"
                assert decision == expected
                rows.append([f, name, raw, alert, decision != "pass", decision])
    return rows


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as pool:
        rows = sum(pool.map(run, F), [])
    rows += small()
    with (Z / "regression.json").open("x") as h:
        json.dump(rows, h)
