# Stage 2 Deepening Review Package

Offline V2.6.3 and V2.7 remediation artifacts staged for review:

- `v26_3_p0_real_cf_ablation/` — real counterfactual ablation code, results, self test, and report.
- `v26_3_p0_coverage_fix/` — coverage verifier, reconciled data, and report.
- `v26_3_p0_bline_strict_gate/` — independent parser and recalculation results, manifest, and report.
- `v27_p0_preflight_and_comparator_fix/` — strict comparator and preflight gates, self test, and report.
- `v27_p0_raw_replay_192/` — raw replay and audit scripts, CSV, and report; eligible JSON outputs included when under 2 MB.
- `v27_p1_1_history_reconciliation/` — text and machine-readable reconciliation artifacts.
- `v27_p1_2_shortcut_free_builder/` — builder and public parser audit artifacts.
- `v27_p0_1_backup_proof/` — text verification reports and credential scan result.

All included files are offline artifacts; spreadsheets, databases, bundles, and model session logs are excluded.

`v27_p0_raw_replay_192/raw_replay_192.csv` was omitted because the source file is 2,061,645 bytes and exceeds the strict per-file limit. Its path contains a short explanatory placeholder.
- `v27_a3_graph_probe_selector/` — dependency graph probe selector, ablation outputs, mutation self test, and report.
- `v27_p0_raw_replay_192/raw_replay_192_compact.csv` — compact slot-level replay evidence for independent review.
