from openpyxl import Workbook
from pathlib import Path
from unittest.mock import patch
import io, tempfile, json
import evaluate_ablation_v32 as j


def toy(star, arm, wrong="=70", filled=False, swap=False):
    w = Workbook()
    z = w.active
    z.title = "Inputs" if star else "Main"
    s = w.create_sheet("Schedule") if star else z
    for row, label in enumerate(["Volume", "Cost", "Sum", "Downstream"], 1):
        s["A" + str(row)] = label
    for col in "BCD":
        for row, x in [(1, 30), (2, 40)]:
            c = col + str(row)
            z[c] = x
            if star:
                s[c] = "=Inputs!" + col + str(3 - row if swap else row)
        s[col + "3"] = "=" + col + "1+" + col + "2"
        s[col + "4"] = "=" + col + "3*2"
    if arm in "KU":
        s["C3"] = wrong
    if arm == "C":
        s["C3"] = 99 if filled else None
    f = io.BytesIO()
    w.save(f)
    return f.getvalue()


def run():
    assert "7.3.7.2" in j.version()
    results = {}
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)

        def case(name, wrong="=70", base="=70", filled=False, swap=False, drop=False):
            for prefix in ["", "A"]:
                for tag in "CUH":
                    b = toy(
                        bool(prefix),
                        tag,
                        wrong if prefix else base,
                        filled,
                        swap and bool(prefix),
                    )
                    (d / (prefix + tag + ".xlsx")).write_bytes(b)
                    if tag == "U":
                        (d / (prefix + "K.xlsx")).write_bytes(b)
            original = j.calculate

            def calc(*args):
                data = original(*args)
                if drop:
                    del data[0]["AU3"]
                return data

            with patch.object(j, "calculate", calc):
                r = j.score(d)
            results[name] = r
            print(name, r["valid"], r["matched"], r.get("error"), flush=True)
            assert r["joint"] == r["matched"] == (name == "freeze_const"), r
            return r

        r = case("second", "=70+(C2-40)")
        assert r["checks"]["U"][-1][:2] == [70, 71] and r["valid"]
        case("equivalent", "=C1+C2+0")
        assert not case("filled", filled=True)["blank"]
        assert "complete" in case("truncated", drop=True)["error"]
        assert "leaf" in case("misaligned", swap=True)["error"]
        assert not case("vanished", "=C1+C2+0", "=C1+C2+0")["witness"]
        assert case("freeze_const")["valid"]
    j.save(j.ROOT / "judge_tests.json", results)


if __name__ == "__main__":
    run()
