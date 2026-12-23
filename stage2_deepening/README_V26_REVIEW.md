# Stage 2 review index

Selected source code, small manifests, and core reports for GPT review. Binary workbooks, databases, raw logs, credentials, and files over 2 MB are excluded.

## Entry points

- Frozen heterogeneous DAG generator: `dag_operator_fusion_v2_heterogeneous/v3_realistic/hetero_dag_v3_realistic.py` (SHA-256 `594c34f0ea448982b24f7281b95ffca22ee22dd72715fdc5aec42c977149cd1c`).
- Scoring and evaluation scripts: Python files under `v25_p0_v4_confirm72/`, `v25_p0_v4_dev24/`, `v25_p0_astra_24/`, and `v25_p0_deepseek_48/`.
- 120-slot unified regrade: `v26_unified_regrade/unified_6ind_3model_summary.md` and its small JSON ledger.
- Frozen v4 confirm72: `v25_p0_v4_confirm72/summary_v4_confirm72.md`.
- B-line preflight: `v25_gpt_audits/b_line_carrier_preflight_report.md`.
- DocOps report: `v25_docops_clean_contract/docops_clean_preflight_report.md`.

## Key findings

- Unified offline regrade: 120 existing slots, zero model calls. After numeric formula-literal normalization, strict passes were Luna 13/48, Astra 24/24, and DeepSeek 27/48. The pre-registered centralized-comment minus centralized-cell contrast averaged -75 percentage points for Luna (sign test p=0.0312), 0 for Astra, and -50 for DeepSeek (p=0.125); interpret with the per-industry results and non-target change counts in the report.
- B-line pool: eight deduplicated company-specific workbook families passed the recorded LibreOffice formula-error gate, but zero currently satisfy the carrier-pair eligibility gate; no slots are approved to run yet.
- DocOps clean contract: zero gates passed. Eight mapped negative controls still cascade into unhandled missing/corrupt-file exceptions; eight more cases remain excluded due to baseline verifier exceptions.

## V2.6.1 offline checks (2026-12-22)

- Task 1 counterfactual execution coverage: see `v26_1_task1_cf_audit/cf_execution_coverage_report.md` and the 192-slot JSON/CSV manifests. The source directory contained no Python or shell check script.
- Task 2 B-line carrier gate: see `v26_1_task2_bline_gate/bline_carrier_gate_report.md` and `bline_carrier_eligibility_8.json`. No Python or shell check script was present; workbook copies and LibreOffice baselines are excluded.
- Task 3 counterfactual prototype: `v26_1_task3_cf_prototype/prototype.py`, `tests.py`, `task3_ablation_report.md`, and the two small result JSON files. Generated workbooks are excluded.
- Snapshot limitations and security status: `v26_1_backup_report.md`.
