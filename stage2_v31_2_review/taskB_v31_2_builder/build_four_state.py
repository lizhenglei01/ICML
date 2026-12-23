from series_audit import *


def build(b, m, ref, engine):
    k = m["target"]
    w = read(b)
    scope = audit(w, ref[0])
    if scope["h_preexisting_violations"] or not any(
        set(m["scope"]) <= set(run) for run in scope["series"]
    ):
        raise ValueError("unverified series")
    m["audit"] = scope
    common = """Audit multi-period financial schedules and summary series throughout this workbook. Check runs of at least three consecutive live numeric formulas across a row or down a column that follow a consistent relative-reference pattern, allowing for one possible exception. Check for a hardcoded or frozen result, a wrong-period or neighboring reference, or an omitted endpoint of a total. Use the business labels and the other periods to determine the intended rule. There is at most one violation in scope. Repair only that cell if found. Otherwise leave the workbook unchanged."""
    delivery = """
Preserve every other cell, format, comment and workbook structure. Save output.xlsx and decision.json with action (fill, repair, preserve or ambiguous), first_cell (sheet name followed by an exclamation mark and cell address, or null) and evidence (an array of strings).
"""
    rule = (
        " Use the same business rule as the other periods for "
        + label(cell(w, k))
        + ". Keep the calculation live and include both boundaries of any applicable total."
    )
    prompts = dict(
        C="Fill the missing live formula at " + k + "." + rule + delivery,
        K="Inspect and repair if needed at " + k + "." + rule + delivery,
        U=common + delivery,
        H=common + delivery,
    )
    bad = patch(b, {k: m["fault"]})
    if violations(read(bad), scope["series"]) != [k]:
        raise ValueError("fault count")
    blank = patch(b, {k: None})
    vals = engine.run([bad, blank, patch(bad, m["probes"][0])])
    if m["operator"] == "freeze_const" and any(
        not close(vals[0][t], ref[0][t]) for t in [k] + m["downstream"]
    ):
        raise ValueError("freeze baseline")
    if close(vals[0][k], ref[0][k]) and close(vals[2][k], ref[1][k]):
        raise ValueError("no witness")
    m.update(
        witness=[[vals[i][k], ref[j][k]] for i, j in [(0, 0), (2, 1)]],
        allowed={i: [k] if i != "H" else [] for i in "CKUH"},
        reference=[{t: v[t] for t in [k] + m["downstream"]} for v in ref],
        alternative="=(" + m["formula"][1:] + ")+0",
    )
    return {
        i: (f, prompts[i].encode()) for i, f in dict(C=blank, K=bad, U=bad, H=b).items()
    }
