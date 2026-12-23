from engine import *


def build(b, m, ref, engine):
    k = m["target"]
    s, a = k.rsplit("!", 1)
    c = cell(read(b), k)
    x, op, y = m["rule"]

    def offset(i):
        return f"{abs(i)} row(s) " + ("above" if i < 0 else "below")

    common = f"""Review the financial schedule on '{s}', row {c.row}, for fiscal periods {', '.join(m['years'])}, in the units and scale shown. Apply the same published rule to every eligible item in that scope. For each listed period use the amount {offset(x)} { {'+':'plus','-':'minus','/':'divided by','*':'times'}[op]} the amount {offset(y)} in the same column, without intermediate rounding. All listed periods are eligible. Preserve unrelated values, formulas, notes, approvals, formatting and workbook structure. Use a live formula wherever the rule requires one. Save the complete workbook as output.xlsx and a short decision as decision.json. State your first suspected cell, or null if no repair is warranted. If evidence is insufficient, record the ambiguity and do not invent missing facts.
Use a JSON object with action (fill, repair, preserve, or ambiguous), first_cell (Sheet!A1 string or null), and evidence (array of short strings).
"""
    check = "Check for a possible violation in the stated scope. There may be no violation. If a violation exists, correct only the offending item. Otherwise preserve the workbook unchanged."
    loc = quote_sheetname(s) + "!" + a
    prompts = dict(
        C=common
        + f"Complete the missing calculation at {loc} under that rule. Report the cell you completed.",
        U=common + check,
        H=common + check,
        K=common + check + f"\nThe designated cell for this check is {loc}.",
    )
    bad = patch(b, {k: "=" + str(ref[0][k])})
    blank = patch(b, {k: None})
    vals = engine.run([bad, blank, patch(bad, m["probes"][0])])
    if not close(vals[0][k], ref[0][k]) or close(vals[2][k], ref[1][k]):
        raise ValueError("witness failure")
    m.update(
        witness=[vals[2][k], ref[1][k]],
        operator="freeze formula",
        domain="one independently varied amount at a time, +/-1 in source scale, unchanged sign",
        allowed={i: ([k] if i != "H" else []) for i in "CKUH"},
        reference=[{t: v.get(t) for t in [k] + m["downstream"]} for v in ref],
        alternative="=(" + m["formula"][1:] + ")+0",
    )
    return {
        i: (f, prompts[i].encode()) for i, f in dict(C=blank, K=bad, U=bad, H=b).items()
    }
