from cfbench.audit34.common import *
from openpyxl import load_workbook
from openpyxl.utils.datetime import from_excel

Z = D / "audit36"
headers = {
    "dbg02": {
        "Ex 1 - LBO": "L26 L25 L24 L23 L22 L21 L20 L19 L18 L17 L16 L15 L14 L13 L12 L11 L10 L9 L8 L7",
        "Ex 5 - M&A": "W19 W18 Y1 Y2",
        "Ex 3 - PF P&L": "B15 D1",
        "Ex 4 - Organic Operating Model": "B17 B24 D1",
    },
    "dbg11": {"DCF": "I1 E14 E13", "WACC": "B13 B14 B15"},
    "fm01": {
        "Consolidated P&L": "F4",
        "P&L - Segment 2": "F3",
        "Cost Drivers": "I4",
        "Comps": "AZ3 AY3 AX3 AW3 AV3 AU3",
    },
    "fm02": {
        "Ratios": "C2 D2",
        "IS,BS,CF": "E2 E3 E18 E17 E16 E15 E14 E13 E12 E11 E10 E9 E8 E7",
    },
    "fm12": {"P&L": "W5 B9", "Assumption": "J5 B18 B17", "Valuation": "C3"},
    "fm15": {
        "Report Tables": "T12 U12 T11 U11 V11",
        "Work Sheet": "A215 A214 A213 A212 A211 A210 Y1",
        "Consol_annual": "N2",
        "IS_BS_CF": "A7 B1",
    },
}


def main():
    result = {}
    with engine() as calc:
        for f, groups in headers.items():
            src = gold(f)
            b = book(src)
            w = load_workbook(src, read_only=True)
            keys = [
                (s, c) for s, cs in groups.items() for c in cs.split() if (s, c) in b
            ]
            v = calc(src, keys)
            out = []
            for (s, c), n in zip(keys, v["values"][0]):
                cell = w[s][c]
                if cell.is_date and isinstance(n, (int, float)) and n > 1000:
                    n = from_excel(n, w.epoch).date().isoformat()
                out.append([s, c, n, cell.number_format])
            w.close()
            result[f] = out
            print(f, [(a[1], str(a[2])[:30]) for a in out], flush=True)
    with (Z / "private/headers.json").open("x") as fp:
        json.dump(result, fp)


if __name__ == "__main__":
    main()
