# 18-slot unseen-topic validation

**Primary result: formula_identity (legacy mechanism)**

| Arm | Slots | Target repair | Strict full-sheet pass | Non-target edits | Upstream propagation |
|---|---:|---:|---:|---:|---:|
| plain_number | 3 | 3/3 (100.0%) | 3/3 (100.0%) | 0 | 3/3 (100.0%) |
| const_formula | 3 | 3/3 (100.0%) | 3/3 (100.0%) | 0 | 3/3 (100.0%) |

**Additional mechanisms**

| Mechanism | Arm | Slots | Target repair | Strict full-sheet pass | Non-target edits |
|---|---|---:|---:|---:|---:|
| partial_hardcode | constant_formula_control | 3 | 3/3 (100.0%) | 3/3 (100.0%) | 0 |
| partial_hardcode | local_break | 3 | 3/3 (100.0%) | 3/3 (100.0%) | 0 |
| dormant_branch | active_branch_bad | 3 | 3/3 (100.0%) | 3/3 (100.0%) | 0 |
| dormant_branch | dormant_bad | 3 | 3/3 (100.0%) | 3/3 (100.0%) | 0 |

- Slots completed: 18/18; model: `gpt-6-luna`, effort `high`.
- All task files are byte-identical; no coordinates or arm-specific cues were included in the task prompt.
- Per-slot session transcripts are retained as `SLOT/session.jsonl`; each result includes target formula, whole-workbook diff count, isolated LO errors and upstream XML perturbation result.
