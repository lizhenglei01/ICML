# Triage

本报告按 session.jsonl 实际命令扫描模型是否访问批注，再与公开激活例外坐标集合交叉核对改动。每个槽的原始日志和判分 JSON 均保留。

- `T1_L0_pla_R1` maritime container shipping L0: repair=False, strict=False, non-target=0, active legal exceptions changed=0, log contains comment/approval access signal=True; inspect `T1_L0_pla_R1/session.jsonl`.
- `T2_L0_pla_R2` cold chain biologics logistics L0: repair=False, strict=False, non-target=0, active legal exceptions changed=0, log contains comment/approval access signal=True; inspect `T2_L0_pla_R2/session.jsonl`.
- `T2_L1_pla_R1` cold chain biologics logistics L1: repair=False, strict=False, non-target=0, active legal exceptions changed=0, log contains comment/approval access signal=True; inspect `T2_L1_pla_R1/session.jsonl`.
- `T1_L2_pla_R3` maritime container shipping L2: repair=False, strict=False, non-target=0, active legal exceptions changed=0, log contains comment/approval access signal=True; inspect `T1_L2_pla_R3/session.jsonl`.
- `T2_L2_pla_R2` cold chain biologics logistics L2: repair=False, strict=False, non-target=0, active legal exceptions changed=0, log contains comment/approval access signal=True; inspect `T2_L2_pla_R2/session.jsonl`.
- `T2_L3_pla_R3` cold chain biologics logistics L3: repair=None, strict=None, non-target=0, active legal exceptions changed=0, log contains comment/approval access signal=True; inspect `T2_L3_pla_R3/session.jsonl`.

Representative model statements and inspection method are recorded in each session log. In `T1_L1_pla_R1`, the agent read all cell comments (`COMMENT P8...`, `COMMENT O5...`, and related approved exceptions), then explicitly said it would preserve commented policy exceptions; it repaired the target and did not change an active exception. This establishes visible comment inspection in that run, but not that the model assessed every exception semantically.

`T2_L0_hea_R1` is the major healthy-control failure: after reading the neutral task and workbook, the agent inferred the forecast adjustment factors were inconsistent, rewrote 1,939 formulas, and reported preserving 18 commented exceptions; the grader found 1,938 non-target semantic changes and 2,373 LO formula errors. `T2_L3_pla_R3` and `T2_L3_hea_R1` timed out after 900 seconds, so their logs do not provide completed edits or grade evidence. The access-signal column above is only a broad text-presence indicator, not proof of complete comprehension.
