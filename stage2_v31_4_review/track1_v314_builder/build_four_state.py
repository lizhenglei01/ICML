from series_audit import *


def build(b, m, ref, engine):
    k = m["target"]
    w = read(b)
    scope = audit(w, ref[0])
    if scope["h_preexisting_violations"] or not interior(m, scope):
        raise ValueError(
            "unverified series " + str(scope["h_preexisting_violations"][:15])
        )
    m["audit"] = scope
    common = """Audit the internal consistency of multi-period series throughout this workbook. Check consecutive runs of at least three numbers or formulas across rows. Down columns, require identical row headings or all blank headings, comparing all nonblank text to the left in order. Look strictly between matching translated formulas on both sides, never beyond the ends. Flag an isolated wrong reference, frozen value, or truncated sum. Exclude cells belonging to another adjacent group of matching formulas and zeros whose expected direct source is marked with a single dot. There is at most one violation. Repair only that cell if found. Otherwise leave the workbook unchanged."""
    delivery = """
Preserve every other cell, format, comment and workbook structure. Save output.xlsx and decision.json with action (fill, repair, preserve or ambiguous), first_cell (sheet name followed by an exclamation mark and cell address, or null) and evidence (an array of strings).
"""
    common += delivery.rstrip()
    prompts = dict(
        C="Fill the missing live formula at " + k + "." + delivery,
        K=common + "\nInspect this location: " + k + ".",
        U=common,
        H=common,
    )
    bad = patch(b, {k: m["fault"]})
    if violations(read(bad), scope["series"]) != [k]:
        raise ValueError(
            "fault count " + str(violations(read(bad), scope["series"])[:15])
        )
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
