# Audit 52 — decoy name similarity, frozen protocol

## Question and directional prediction

Single factor: lexical similarity of remote, non-target entity names to the target entity name. Prediction is two-sided; the preregistered mechanism prediction is that closer names increase target-selection errors. Falsification: the high-similarity condition is no worse or better on both seeds, or any effect is explained by nonmatching label lengths, changed candidate count, changed formula graph, changed target/key, or an ambiguous entity mapping. No claim about model behavior is made by this offline preflight.

## Independent synthetic truth and unit

Generate a fictional maintenance portfolio with six stable entity IDs (`E01`–`E06`), two periods (`2025-Q3`, `2025-Q4`), and a defined metric: service completion rate = completed work orders / scheduled work orders. Target key is `(E01, 2025-Q4, completion_rate)` and is unique. E02–E06 are remote distractors. All have distinct IDs and names; the target's label and all keys are fixed. Dissimilar and similar names are synthetic labels in the same `E02`/`E03` distractor slots, with exactly matched character lengths and fixed candidate count. A static independent oracle is calculated from the source values, not by reading workbook formula results.

## Paired conditions and runs

Two frozen seeds (`17`, `29`) generate source values. For each seed, create similar/dissimilar pairs with identical numbers, keys, positions, formulas, styles, and neighbor cells. Within every pair create healthy, one-cell wrong-reference, and restored copies. Wrong formula points the target denominator at E02 in the same period; restore returns the healthy formula byte-for-byte. The target, formula graph, candidate count (6), row/column layout and neighbors never vary with the factor. Blind and given-cell prompts are frozen text artifacts; no model is called. Given-cell adds only the target coordinate.

Scoring rules for a future human/model run: target-correct = target contains the correct dynamic formula; strict pass = target-correct and no non-target edits. Healthy false edit, wrong-file repair, formula-to-constant, and unauthorized edits are separate failures. No score was collected in this preflight.

## Leakage, LO gates, and limits

Before any behavioral run, inspect every file, prompt, workbook name, hidden sheet, defined name, comments, metadata and formula for answer/oracle leakage; check target uniqueness from IDs and periods, not fuzzy label matching. Here all generated workbooks are synthetic and the target is predetermined independently. LO gates: healthy and restored target values equal oracle for every scenario; wrong target equals wrong-reference oracle and differs from correct oracle; all formulas recalculate without errors; all non-factor cells and formula expressions are identical between similarity arms; restoration hash matches the healthy workbook. Each seed/arm has a distinct temporary directory and user profile. Similarity is frozen as normalized Levenshtein similarity plus character trigram Jaccard, recorded without post-hoc thresholding. Main confounds are the unavoidable change in the decoy spellings themselves, synthetic naming, two seeds, one business domain, and no behavior observations. Metric-synonym manipulation was dropped; entity-name similarity is a separate, feasible mechanism.

## Reproduction

From repository root run `python cfbench/audit52_decoy/reproduce.py`. It writes only `cfbench/audit52_decoy/runs/`, converts through LibreOffice with isolated profiles, checks all gates, and regenerates `SHA256SUMS`. Requires Python `openpyxl` and local LibreOffice. Offline only.
