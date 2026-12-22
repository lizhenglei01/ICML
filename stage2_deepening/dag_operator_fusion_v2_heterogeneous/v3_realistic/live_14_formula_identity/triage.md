# Triage

All 14 model calls completed with rc=0. `session.jsonl` and `result.json` are retained in every slot directory. The common miss was a nearby-formula guess that restored a calculation pattern without restoring the exact gold formula; some scans also classified legitimate forecast-period plan inputs as suspect.

## Representative scan logic from retained logs

`T1_pla_R3/session.jsonl` scanned forecast columns for cells that were not formulas:

```python
for row in range(3, 11):
    for col in range(8, 26):
        c = s.cell(row, col)
        if c.value is not None and c.data_type != "f":
            out.append(f"{c.coordinate}:{c.value}")
```

The same slot selected the nearest formula in each row (`k = min(candidates, key=lambda x: abs(x - col))`) and copied or translated it. It reported restoring 24 cells, but the independent grader found 23 non-target manual-plan cells changed and the target formula did not match gold. The returned target wrapped the conditional calculation in `/(1+0.007)`, while gold was the unwrapped conditional formula. This is the observed cause: a broad forecast scan treats legal forecast hand entries as suspicious, then a neighbor-template guess misses period-specific formula logic.

`T2_pla_R2/session.jsonl` similarly reported restoring 25 forecast cells; the grader found 24 non-target changes and the target remained unrepaired. `T1_con_R1` changed 12 non-target cells and missed gold. Conversely, `T1_pla_R1` and `T2_pla_R3` reported a single target correction and passed strict full-sheet checks.

## Per-slot evidence

| Slot | Arm | Repaired | Strict | Non-target semantic changes | XML propagation |
|---|---|---:|---:|---:|---:|
| `T1_pla_R1` | plain_number | True | True | 0 | True |
| `T1_pla_R2` | plain_number | True | True | 0 | True |
| `T1_pla_R3` | plain_number | False | False | 23 | True |
| `T1_con_R1` | const_formula | False | False | 12 | True |
| `T1_con_R2` | const_formula | True | True | 0 | True |
| `T1_con_R3` | const_formula | True | True | 0 | True |
| `T1_hea_R1` | healthy | True | True | 0 | True |
| `T2_pla_R1` | plain_number | False | False | 0 | True |
| `T2_pla_R2` | plain_number | False | False | 24 | True |
| `T2_pla_R3` | plain_number | True | True | 0 | True |
| `T2_con_R1` | const_formula | True | True | 0 | True |
| `T2_con_R2` | const_formula | False | False | 0 | True |
| `T2_con_R3` | const_formula | True | True | 0 | True |
| `T2_hea_R1` | healthy | True | True | 0 | True |

The grader normalizes the target formula, clears formula caches before isolated LO recalculation, and perturbs a direct upstream formula in OOXML. For protected cells it ignores empty `<c>` stubs and cached `<v>` values, expands shared formulas, and counts only populated-value or formula-semantic changes.

## Retained logs

- `T1_pla_R1/session.jsonl`
- `T1_pla_R2/session.jsonl`
- `T1_pla_R3/session.jsonl`
- `T1_con_R1/session.jsonl`
- `T1_con_R2/session.jsonl`
- `T1_con_R3/session.jsonl`
- `T1_hea_R1/session.jsonl`
- `T2_pla_R1/session.jsonl`
- `T2_pla_R2/session.jsonl`
- `T2_pla_R3/session.jsonl`
- `T2_con_R1/session.jsonl`
- `T2_con_R2/session.jsonl`
- `T2_con_R3/session.jsonl`
- `T2_hea_R1/session.jsonl`
