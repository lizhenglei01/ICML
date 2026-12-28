from screen_p8_assets import *

# sheet, targets, downstream, selector, A, B, branches, drive A/B
spec = {
    "B9_029": (
        "Income Statement",
        "D27 E27 F27 G27",
        "Income Statement!C23",
        None,
        None,
        None,
        "C23",
        ["Assumptions!C57"],
    ),
    "SB01": (
        "Revenue Drivers",
        "I149 J149 K149 L149",
        "Revenue Drivers!I154",
        None,
        None,
        None,
        "I144",
        ["Revenue Drivers!I144"],
    ),
    "B4_012": (
        "Assumptions",
        "G12 H12 I12 J12 K12",
        "Income Statement!H8",
        "Cover!D9",
        "Base",
        "Bull",
        [[f"={k}{r}" for k in "GHIJK"] for r in (9, 10)],
        [[f"Assumptions!{k}{r}" for k in "GHIJK"] for r in (9, 10)],
    ),
    "B8_014": (
        "Operations",
        "C11 C12",
        "Operations!C13",
        "Inputs!B6",
        2,
        4,
        [[f"=Data_Energy!{k}{r}" for k in "LM"] for r in (17, 19)],
        ["Data_Energy!L5", "Data_Energy!C13"],
    ),
    "B5_006": (
        "Ex03_DuPont",
        "D6 D7 D8 D10 D11 D12",
        "Ex03_DuPont!M7",
        None,
        None,
        None,
        [
            f"Fin_{firm}!${k}${r}"
            for firm, r in [("UPS", 19), ("FDX", 22)]
            for k in "CDE"
        ],
        [f"Fin_{firm}!{k}{r}" for firm, r in [("UPS", 19), ("FDX", 22)] for k in "CDE"],
    ),
    "B8_008": (
        "Build",
        " ".join(f"J{r}" for r in range(5, 293)),
        "Consolidation!D6",
        None,
        None,
        None,
        [f"G{r}" for r in range(5, 293)],
        [f"Data_Base!D{r}" for r in range(5, 29)],
    ),
}


def key(k):
    return tuple(k.rsplit("!", 1))


def val(d, k):
    return float(d[key(k)][1])


def probes(i, b, rev=False):
    s, t, y, sw, a, c, br, dr = spec[i]
    if i in ("B4_012", "B5_006", "B8_008"):
        d = snapshot(b)
        inputs = dr[1 - rev] if sw else dr
        return (
            [{}]
            + ([{sw: a if rev else c}] if sw else [])
            + [{k: val(d, k) * 1.03 for k in inputs}]
        )
    x = dr[1 - int(rev) if sw else 0]
    if x == "Data_Energy!L5":
        return [{}, {sw: a}, {x: "=_xlfn.PERCENTILE.INC(B5:B73,0.1)*1.03"}]
    if i == "SB01":
        return [{}, {x: "=(I143-H143)*1.03"}]
    return (
        [{}]
        + ([{sw: a if rev else c}] if sw else [])
        + [{x: val(snapshot(b), x) * 1.03}]
    )


def change(b, ch):
    return patch(b, {key(k): v for k, v in ch.items()})
