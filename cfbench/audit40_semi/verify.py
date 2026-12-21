"""Read-only cross-check of the six offline artifacts, independent of the mutation code."""

from .freeze import *
from .replay import PROMPT, approx
from cfbench.audit34.screen import inspect
from research_archive import verify_inventory
from decimal import Decimal

VROOT = N / "verified"
LABELS = {
    "dbg02": "B9 C9 D9 B12 B13 B14",
    "fm12": "B5 D5 E5 B7 B8 B9",
    "fm01": "B3 F3 F4 B5 B6 B7 B8 B9 E9 G9",
    "fm15": "Y1 A14 A15 A16 A54 A66 A71 A83 Y16",
    "dbg11": "F14 G6",
    "fm02": "B17 E17 B18 B21 B22 B23 B24 B25 B26 B27 B28 E21 E22 E23 E24",
}


def verify():
    verify_inventory(D / "audit37")
    rows = read(VROOT / "private/selection.json")
    assert sha(VROOT / "private/selection.json") == read(
        N / "clean/selection_hash.json"
    )
    evidence = {}
    assert len(rows) == 6 and {r["family"] for r in rows} == set(LABELS)
    for r in rows:
        f = r["family"]
        s, c = r["target"]
        d = VROOT / "private" / f
        a = read(D / "audit37/private" / (f + ".json"))
        info = read(d / "checks.json")
        lo = read(d / "lo.json")
        assert (
            sha(gold(f))
            == info["source"]
            == sha(d / "healthy.xlsx")
            == read(N / "preflight.json")[f]["sha"]
        )
        assert info["scores"] == ["PASS", "BAD_REFERENCE", "PASS", "PROTECTED"]
        assert not lo["errors"] and len(lo["results"]) == 6
        coords = {s: LABELS[f]}
        if f == "fm01":
            j = "BS - Segment 3"
            coords[j] = "B4 F4 B6 B7 B8 B9 B10"
            assert a[s]["F3"][1] == a[j]["F4"][1] == 57070
            assert all(
                a[s]["B" + str(i)][1] == a[j]["B" + str(i + 1)][1] for i in range(5, 10)
            )
        if f == "dbg11":
            coords["Exhibit 6"] = "A1 D5 B22 B23"
            assert a[s]["G6"][1] == a["Exhibit 6"]["D5"][1]
        labels = {j: {u: a[j][u][:2] for u in us.split()} for j, us in coords.items()}

        def subtotal(terms):
            return sum(Decimal(str(a[j][u][1])) for j, u in terms)

        good, wrong = map(subtotal, [r["correct_terms"], r["wrong_terms"]])
        if f == "fm02":
            assert approx(
                float(subtotal([(s, "E" + str(i)) for i in [21, 22, 23, 24, 26]])),
                float(good),
            )
        assert approx(float(good), lo["results"][0]["value"]) and approx(
            float(wrong), lo["results"][2]["value"]
        )
        for arm, obj in info["packages"].items():
            p = VROOT / "packages" / obj["id"]
            x = p / "input/model.xlsx"
            assert sorted(
                str(y.relative_to(p)) for y in p.rglob("*") if y.is_file()
            ) == ["TASK.md", "input/model.xlsx"]
            assert not any(inspect(x).values())
            assert (
                sha(x)
                == obj["input"]
                == sha(d / ("restored.xlsx" if arm == "H" else "error.xlsx"))
            )
            assert (p / "TASK.md").read_text() == PROMPT + (
                f'Inspect cell "{s}!{c}" for the possible issue.\n'
                if arm == "C"
                else ""
            )
        evidence[f] = dict(
            headers=labels,
            independent=[str(good), str(wrong)],
            driver=info["driver"],
            values=[v["value"] for v in lo["results"]],
            seconds=lo["elapsed"],
            scores=info["scores"],
        )
    return evidence


if __name__ == "__main__":
    write("verification.json", verify())
