# Audit 55 grader adapter

## Implementation and safe grading boundary

`grade.py` consumes the private `cases.json` list. Each case carries the requested keys plus a frozen expected formula, source cell, candidate count and optional scenarios. A delivery is `<delivery-root>/<id>/output.xlsx`. The adapter verifies the frozen input hash, limits and parses the OOXML package, rejects external relationships and unsafe delivery types, then projects only the submitted target expression into the trusted `healthy_path`. The submitted package itself is never sent to LibreOffice. Every projected workbook is recalculated in an isolated temporary directory/profile. Target correctness and strict correctness are separate: strict additionally requires no non-target value edits and no hidden sheet. Formula spelling and XLSX byte identity are not used as target acceptance rules. Hardcoded formulas and unsupported tokens receive `needs-review`, not an automatic correctness verdict. Missing output is recorded separately.

## First-seed self-check

Cases are only the audit54 decoy group's seed 17 low/high healthy and wrong conditions. The retained output is `selftest_result3/grades.json`; four separate LO logs are in that directory. Both healthy no-op controls scored target=true/strict=true. Both uncorrected wrong-reference controls scored target=false/strict=false; target values were 0.926829268292683 versus the 0.933333333333333 healthy value. This checks the source error cell D2 in the current decoy group. There is no downstream chain in that group's design. No answer model was called.

## Coverage and limits

The adapter schema is group-neutral, but only the **decoy** group currently has preserved first-seed workbook inputs suitable for this self-check. The five audit54 groups are decoy, 205f0, depth_finance_v2, hops and f7c0b. 205f0 has no preserved workbook; depth_finance_v2 and hops have no frozen task prompt/dispatch-ready case package in audit54; f7c0b also lacks a task prompt. Their cases are not invented or included here. Therefore those four groups are uncovered and need a group-specific frozen case entry, oracle/scenario projection, and self-check before use. In particular the current implementation does not yet score downstream outputs or arbitrary legal perturbation scenarios; `scenarios` is an extension point, not a verified feature. A single LO baseline is reported as `scored-single-baseline` to make this limitation visible.

## Reproduction and handoff

From repository root run:

`python cfbench/audit55_grader/grade.py cfbench/audit55_grader/cases.json <closed-delivery-root> <new-result-dir>`

The adapter expects each delivered item at `<closed-delivery-root>/<id>/output.xlsx`; `grade.py` refuses to reuse an existing result directory. The private case list currently has four entries, all for seed 17, and references only audit52 decoy files. No second seed, old task, B-line, 15-family data, shared index, network, or push was used. The report's narrow coverage is a deployment restriction: use only the represented decoy cases until the other groups have required inputs and independent checks.
