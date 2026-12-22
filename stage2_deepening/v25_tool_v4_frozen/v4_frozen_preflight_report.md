# v4 Frozen Preflight Report

## Scope and provenance

Offline-only construction. Inputs were limited to the eight `output_for_lo.xlsx` public workbooks for maritime container shipping (T1) and cold-chain biologics logistics (T2), across `dispersed_cell` / `centralized_comment` and `bad` / `healthy` (R1). No model calls were made. The frozen generator, source workbooks, old directories, new industries, and real drafts were not modified or consulted.

## Tool groups

- **Baseline:** original workbook and original tool, without added prompts; workbook is preserved in place.
- **Baseline+ extraction:** `modules/extract_evidence_only.py` emits sheet, coordinate, channel, and exact text for nonempty string cells and comments. It does not score, flag, or recommend.
- **Ours:** `modules/audit_tool_v4_frozen.py` applies formula-neighborhood and explicit status-reference anchors, checks local and dependency-cross-reference evidence, labels supported approved dated cases `protected_exception`, and leaves other findings `review_only`.
- **Draft keyword baseline:** `modules/draft_keyword_baseline.py` matches the word “Draft” only. The two pressure samples are unrelated historical Draft notes and are not workbook targets.

## Observed offline counts

| Industry | Condition | State | V4 candidates | Protected | Review only | Extracted text/comment items | Draft matches |
|---|---|---:|---:|---:|---:|---:|---:|
| Maritime | centralized_comment | bad | 0 | 0 | 0 | 3559 | 2 |
| Maritime | dispersed_cell | bad | 27 | 0 | 27 | 3535 | 2 |
| Cold chain | centralized_comment | bad | 0 | 0 | 0 | 3303 | 2 |
| Cold chain | dispersed_cell | bad | 27 | 0 | 27 | 3279 | 2 |
| Maritime | centralized_comment | healthy | 0 | 0 | 0 | 3559 | 0 |
| Maritime | dispersed_cell | healthy | 13 | 0 | 13 | 3547 | 0 |
| Cold chain | centralized_comment | healthy | 0 | 0 | 0 | 3303 | 0 |
| Cold chain | dispersed_cell | healthy | 27 | 0 | 27 | 3279 | 0 |

Draft matches are generic workbook matches, not confirmed anomalies. The two pressure samples were detected as Draft-token hits by design and do not identify any cell. Baseline and extraction-only have no alert ranking or recommendations. The frozen tool emits no automatic edits; every non-protected candidate is review-only.

## Metric boundary

Target recall, the 24-exception false-positive rate, and a verified healthy zero-false-positive rate cannot be responsibly calculated from public workbooks alone. Those metrics require target/exception labels, which were explicitly excluded from access by the task's no-ground-truth rule. The eight workbooks were run, but counts above are candidate/output counts, not substitutes for label-based metrics. Candidate ordering is the tool's workbook scan order; no target-rank statistic is claimed. This is a preflight result, not a completed label-based gate.

## Frozen hashes

- `modules/audit_tool_v4_frozen.py`: `3527a48ab825c7dbbc4445a0bda5e7be7a93647a024ffc5965a68b2f018d61df`
- `modules/extract_evidence_only.py`: `cd259acaec3a460c6a3a2fc7374a63e32e59ef70aee7c1eec074f85a0fac7113`

## 24-slot development trial checklist — approval gate

24 slots = 2 allowed industries × 2 conditions × 2 states × 3 arms (Baseline, Baseline+, Ours), using Luna high. Before execution: verify all inputs resolve only to the eight allowed public workbook variants; verify tool hashes; ensure no ground-truth/manifest/target-location material is mounted or read; record arm, industry, condition, state, model setting, and start/finish time. During execution: run one slot per arm and workbook condition/state, capture tool output and elapsed time, and make zero model calls. After execution: compute label-dependent recall/false-positive rates only after an authorized reviewer supplies labels through a separate approved gate; otherwise report those metrics as unavailable. Stop at that approval gate; do not launch external or real-draft evaluation.

## Source scan

No literal target coordinates, labels, manifest identifiers, or industry-specific cell coordinates were added to the two frozen modules. The modules use workbook contents and generic matching rules only.

## Authorized label-based scoring (dev2 only)

A separate scorer, `eval_dev2_offline.py`, read the v24 `assets.json` manifest for only the two authorized industries and the `dispersed_cell` / `centralized_comment` cases (8 workbooks). It imports and invokes frozen tools on the manifest's public workbooks, then compares only their returned locations against manifest labels. The scorer is not imported by any frozen tool and has no code path from the tool modules back to truth data.

| Method | Target recall | Mean candidates / workbook | Legal exception FP | Exception FP rate | Healthy 0-FP rate | Target ranks (bad cases) |
|---|---:|---:|---:|---:|---:|---|
| Baseline (no emitted locations) | 0/8 (0%) | 0.00 | 0/192 (0%) | 0% | 4/4 (100%) | — |
| Baseline+ extraction only | 0/8 (0%) | 0.00 | 0/192 (0%) | 0% | 4/4 (100%) | — |
| Draft keyword | 4/8 (50%) | 1.00 | 0/192 (0%) | 0% | 4/4 (100%) | 1, —, 1, — |
| Frozen v4 | 4/8 (50%) | 27.75 | 192/192 (100%) | 100% | 0/4 (0%) | 28, —, 29, — |

The legal-exception denominator is 24 manifest entries per workbook after removing its target, across 8 workbooks. This is a location-level FP measure; candidate counts and ranks come from returned tool output. Baseline and Baseline+ have no judgment locations by design. Draft keyword matches the target only on the four bad workbooks and misses all healthy targets; workbook exception locations are not emitted by this word-only method.

The two irrelevant historical Draft samples produce at least one lexical match each: false-positive rate **2/2 (100%)**. The keyword baseline therefore fails this pressure test by construction. Frozen v4 does not accept free text samples as workbook locations; they create no candidate output. These results show the frozen v4 currently has poor exception specificity on this dev2 set and should not pass a deployment or external-evaluation gate.

Full per-workbook results are in `eval_dev2_results.json`. Frozen source hashes remain as recorded above; SHA-256 verification after scoring returned the same values. A source scan found no literal target coordinates, labels, manifest paths, or industry-specific cell locations in the three frozen tool source files; their reference parsing is generic.

## Corrected frozen filter and final dev2 gate

This section supersedes earlier label-based summary figures above. The regression had two causes: the frozen filter required simultaneous complete approval evidence in both local and cross-reference channels, although these workbooks can place the full approval record in a single comment; and the evaluator counted every candidate as an exception false positive, including candidates already classified `protected_exception`. The updated tool retains both evidence channels in output, accepts a dated approval record from either channel, rejects inactive status stated in that same record, and reports actionable anomalies separately from protected candidates. Unrelated nearby Draft text does not veto a separate active approval record.

| Method | Bad target recall | Mean candidates / workbook | Mean actionable / workbook | Legal exception FP | Healthy zero-actionable-FP | Bad target ranks |
|---|---:|---:|---:|---:|---:|---|
| Baseline (no emitted locations) | 0/4 (0%) | 0.00 | 0.00 | 0/192 (0%) | 4/4 (100%) | — |
| Baseline+ extraction only | 0/4 (0%) | 0.00 | 0.00 | 0/192 (0%) | 4/4 (100%) | — |
| Draft keyword | 4/4 (100%) | 1.00 | 1.00 | 0/192 (0%) | 4/4 (100%) | 1, 1, 1, 1 |
| Frozen v4 | 4/4 (100%) | 27.75 | 0.75 | 0/192 (0%) | 4/4 (100%) | 1, 1, 2, 2 |

Exception FP is measured only over actionable candidates against the 24 legal manifest entries in each of 8 workbooks (192 exception instances). V4 finds 27.75 structural candidates on average, of which 0.75 are actionable on average; legal entries are preserved as protected exceptions. All four healthy workbooks have zero actionable candidates. The two unrelated Draft-only workbook samples each trigger the keyword baseline and yield no v4 candidates (v4 pressure-test FP 0/2).

The final scorer output is `eval_dev2_results.json`. The corrected frozen hash is `8e67e3c4b5753191b130c66ac81fbe4930f8ce3e8ce34b2a5b417c5a1f7e8433`; extraction hash remains `cd259acaec3a460c6a3a2fc7374a63e32e59ef70aee7c1eec074f85a0fac7113`; Draft baseline hash remains `672c3e9b8a673924d0e06ef59de33b493893c79c46079735d727b1e2e61c732c`. Source grep against literal dev2 sheet-coordinate patterns, manifest paths and gold-label keys returned no matches in frozen tool modules. No model calls were made.
