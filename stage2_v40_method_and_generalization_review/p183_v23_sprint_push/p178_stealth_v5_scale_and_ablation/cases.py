from engine import *

S = "Sources & Assumptions!"
R = "4.1 Revenue & Cost Breakdown!"
C = "2. Control Panel!"
O = "Operating Model!"


def line(sheet, letters, *rows):
    return [sheet + x + str(j) for j in rows for x in letters]


cases = {
    "B4_017": (
        line("Schedules!", "FGHIJ", 45),
        {
            S + "I81": [1691, 10593.01, 16000, 12000],
            S + "J81": [1454, 0, 2600, 500],
            S + "H81": [1923, 1923, 1923, 11000],
        },
        "Statements!J37",
    ),
    "E14": (
        line("Returns!", "BCDEF", 11),
        {"Inputs!C69": [12, 9.84, 6, 5]},
        "Returns!F14",
    ),
    "B10_008": (
        line(R, "FGHIJKLM", 46),
        {
            C + "L23": [0.15, (187 / 101.25) ** (1 / 3) - 1 + 0.0001, 0.6, 0.43],
            C + "L24": [0, -0.05, 0.5, 0.2],
        },
        "4. Financial Projection Summary!N48",
    ),
    "E16": (
        line(O, "DEFGH", 14, 20, 26),
        {
            "Initiatives!E21": [1, 2, 4, 3],
            "Initiatives!K21": [0.25, 0.005, 0.25, 0.15],
            "Initiatives!E7": [1, 1, 3, 2],
            "Initiatives!E14": [1, 1, 3, 4],
        },
        O + "H35",
    ),
    "E19": (
        line("Income Statement!", "FGHIJ", 19),
        {
            "Assumptions!I20": [0.147, 0.147, 0.27, 0.253],
            "Assumptions!H20": [0.148, 0.237, 0.265, 0.148],
            "Assumptions!J20": [0.146, 0.146, 0.146, 0.26],
            **{"Assumptions!" + c + "27": [47, 47, 18, 30] for c in "HIJ"},
        },
        "Balance Sheet!J5",
    ),
    "E17": (
        line(O, "BCDEFG", 15) + line("Debt Schedule!", "BCDEFG", 27),
        {
            O + "E10": [0.04, 0.04, 0.45, 0.5],
            O + "D10": [0.04, 0.19052, 0.43, 0.04],
            O + "F10": [0.04, 0.04, 0.04, 0.425],
        },
        "Returns!G14",
    ),
}


def strip(i, f):
    patterns = {
        "B4_017": r"""=IF\('Sources & Assumptions'!\$E\$125="Complete",MIN\(Statements![A-Z]35,('Sources & Assumptions'![A-Z]81)\),""\)""",
        "E14": r"=-MIP_Pct\*MAX\(0,([A-Z]10-SU_Total_Equity)\)",
        "B10_008": r"=IF\([^,]+,[^,]+,([^,]+)\)",
        "E16": r"=IF\(.+?>=INDEX\(.+?\),((?:INDEX)\(.+\)),0\)",
        "E19": r"=MAX\(0,([A-Z]18)\)(\*Assumptions![A-Z]32)",
        "E17": r"=MAX\(0,([A-Z](?:12\*|26\*'Operating Model'!)[A-Z]14)\)",
    }
    m = re.fullmatch(patterns[i], f)
    assert m, f
    if i == "E14":
        return "=-MIP_Pct*(" + m[1] + ")"
    return "=" + "".join(m.groups())


def old(i):
    return next(P.glob("p171*" if i == "V01" else "p175*"))


def prior(i, v, fg):
    p = old(i) / ("frozen_inputs" if fg == "G" and v < 3 else "private") / i / VER[v]
    return p / ("gold.xlsx" if fg == "F" else "input.xlsx")
