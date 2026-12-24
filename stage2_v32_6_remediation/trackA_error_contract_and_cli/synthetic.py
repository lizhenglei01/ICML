from openpyxl import Workbook
from run_m2plus_v326 import *


def make():
    folder = P / "fixtures"
    folder.mkdir(exist_ok=True, parents=True)
    p = folder / "fixture.xlsx"
    w = openpyxl.Workbook()
    s = w.active
    s.title = "Fin"
    s.append(["Period"])
    s.append(["Revenue", 31, 33, 35, 38, 40])
    s.append(["Costs", 10, 12, 14, 16, 18])
    s["A4"] = "Total"
    s["A5"] = "After"
    for col in "BCDEF":
        s[col + "4"] = f"=SUM({col}2:{col}3)"
        s[col + "5"] = f"={col}4*2"
    w.save(p)
    with replace_attr.object(san, "SRC", folder), replace_attr.object(
        san, "clean", lambda s: s
    ):
        b = san.sanitize("fixture")
    x = dict(
        path=p.name,
        approved=True,
        raw_sha256=sha(p),
        canonical_sha256=sc.digest(b),
        redactions={},
    )
    path = folder / "approved.json"
    dump(path, dict(first=dict(x, raw_sha256="0" * 64), second=x))
    return path


if __name__ == "__main__":
    make()


def generate(d, mode):
    for prefix in ("", "A"):
        for arm in "CKUH":
            w = Workbook()
            inputs = w.active
            inputs.title = "Inputs" if prefix else "Fin"
            tab = w.create_sheet("Schedule") if prefix else inputs
            inputs.append(["Revenue", 31, 33, 35])
            inputs.append(["Costs", 10, 12, 14])
            tab["A3"] = "Net"
            tab["A4"] = "After"
            for col in "BCD":
                leaf = ("Inputs!" if prefix else "") + col
                f = "=" + leaf + "1-" + leaf + "2"
                if col == "C" and arm in "KU":
                    f = "=" + leaf + "1+" + leaf + "2"
                if col == "C" and arm == "C":
                    f = None
                tab[col + "3"] = f
                tab[col + "4"] = "=" + col + "3*2"
            if not prefix:
                # A side branch of the same driver, not downstream of the repaired cell.
                tab["J1"] = "=IF(C1=33,1/0,1)" if mode == "disappears" else "=1/0"
            (d / (prefix + arm + ".xlsx")).write_bytes(sc.pack(w))
