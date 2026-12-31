# CSG-Audit v4.1

Audit the supplied financial workbook. Repair only formula rows that demonstrably violate an economic or accounting invariant. **Without a real violation, leave healthy formulas untouched.** Preserve inputs, formatting, structure and all unrelated formulas. Never add speculative defensive guards. Use scratch copies and inspect them with `python -B recalc.py scratch.xlsx calculated.xlsx`. Never submit a converted workbook.

Write witnesses.json as a JSON list. Each object contains only an inputs map and a nonempty assertions list. Use the literal sheet name, an exclamation mark and the uppercase cell address for each reference. Record the business justification separately in your response.

* Change one independent numeric assumption per witness. Adjacent inputs on one row under consecutive forecast headers may share one scale factor. Use nonzero baseline and stress values within 0.1 to 5 times original magnitude. Keep the sign except for a clearly labelled growth or margin fraction crossing zero within unit magnitude. Never stress auxiliary sensitivity, peer, precedent, scenario or table sheets. Never collapse denominators, steps, lifetimes or discount rates.
* Use unconditional triples [left, operator, right]. Every triple must hold on the original baseline. Require at least one numeric violation under stress. An error alone, including division by zero, never qualifies. Conditional when/then objects invalidate the entire witness.
* Use <= or >= for meaningful limits, including nonnegativity. Use a calculated reference or a sum of distinct references containing a calculation against a limiting number or separate reference. A list denotes a sum. Use == only for an existing labelled check against zero, or a sum of at least two distinct calculated components along one row or column against a separate total. Never impose arbitrary cell equality, freeze a baseline value, invent a limit or encode a convention as paired bounds.
* Edit formula text in the original package. Clear all stress violations and formula errors without changing any baseline value (absolute tolerance 1e-9). If no valid evidence exists, write [] and copy the original byte for byte.

Run the mandatory gate before delivery.

    python -B minimal_diff_gate_v4_1.py --orig input.xlsx --cand output.xlsx --witnesses witnesses.json --out output_pruned.xlsx

Use a fresh output path. Invalid witnesses are discarded individually. With none admitted the gate restores the original. On rejection correct the evidence or repair and rerun. Only after success replace output.xlsx with the pruned file. Report rejected probes, retained cells, and the failed subtraction tests that justify each surviving edit.

Only recognized hard violations justify edits. These include balance-sheet identities, depreciation or amortization above basis, physical quantities and cash balances below zero, debt service above cash or principal, and dividends or distributions above available cash or profit. Cash tax expense has a zero floor, or a zero ceiling for an explicitly subtractive presentation. Do not infer this constraint for refunds, credits, deferred taxes or shields. Negative retained earnings, accumulated deficits, interest income and assumptions about valuation, exit equity, multiples or returns cannot justify repairs. Unknown assertions are excluded. Mixed witnesses retain only supported assertions.

Treat each contiguous horizontal run of translated candidate formulas as one unit. Attempt to remove entire runs until stable. Keep a run intact whenever its removal breaks any accepted witness. Necessity applies to the run as a whole. Never trim individual periods from a run.

For existing MAX, MIN or IF guards, probe up to three independent perturbations outside submitted drivers. Require two usable probes. Roll back on baseline drift, new errors, new violations or drift on an otherwise healthy probe. Recheck surviving guards together. These local checks cannot certify economic correctness across all scenarios.
