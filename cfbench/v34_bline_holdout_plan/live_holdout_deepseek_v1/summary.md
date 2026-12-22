# DeepSeek B-line holdout summary

The initial pass tripped the authorized breaker; this report reflects the latest per-slot outcome after the approved resume. 44/44 slots have recorded results; 0 remain pending.
55 frozen XLSX SHA-256 values: UNCHANGED before/after.

## Isolation note

The first pass mounted `/tmp` as an ephemeral tmpfs in addition to writable `/work`; it was not host-backed and no host secret or source path was mounted. The agent now maps `/tmp` to `/work/.tmp`, making `/work` the only writable mount for resumed slots.

| Slot | Family | Arm | State | Time (s) | Tool rounds | Grade |
|---|---|---|---|---:|---:|---|
| S001 | dbg08 | hardcode_cell_hint | ok | 77.12 | 26 | PASS |
| S002 | fm06 | healthy | ok | 381.84 | 48 | PASS |
| S003 | dbg10 | hardcode_blind | budget_exhausted | 900.45 | 55 | HARDCODE |
| S004 | fm06 | hardcode_cell_hint | ok | 93.59 | 17 | PASS |
| S005 | fm08 | crossref_blind | ok | 631.68 | 62 | PASS |
| S006 | dbg07 | crossref_blind | ok | 340.14 | 40 | PASS |
| S007 | fm16 | crossref_blind | ok | 338.73 | 43 | PASS |
| S008 | fm18 | crossref_blind | ok | 81.61 | 24 | PASS |
| S009 | fm13 | hardcode_cell_hint | ok | 30.14 | 18 | PASS |
| S010 | fm03 | hardcode_blind | budget_exhausted | 682.7 | 80 | HARDCODE |
| S011 | fm05 | healthy | ok | 123.56 | 38 | PASS |
| S012 | fm16 | hardcode_cell_hint | ok | 48.69 | 15 | PASS |
| S013 | fm08 | hardcode_blind | ok | 738.85 | 65 | PROTECTED |
| S014 | dbg08 | healthy | ok | 78.04 | 33 | PASS |
| S015 | dbg10 | hardcode_cell_hint | ok | 171.11 | 18 | PASS |
| S016 | dbg10 | healthy | ok | 283.3 | 24 | PASS |
| S017 | fm05 | hardcode_cell_hint | ok | 64.02 | 26 | PASS |
| S018 | fm08 | hardcode_cell_hint | ok | 59.03 | 14 | PASS |
| S019 | fm13 | healthy | ok | 100.13 | 38 | PASS |
| S020 | dbg07 | hardcode_cell_hint | ok | 42.37 | 16 | PASS |
| S021 | dbg08 | crossref_blind | ok | 107.07 | 33 | PASS |
| S022 | fm18 | hardcode_blind | ok | 855.36 | 73 | PROTECTED |
| S023 | fm13 | hardcode_blind | ok | 443.83 | 57 | PROTECTED |
| S024 | fm14 | hardcode_cell_hint | ok | 50.83 | 16 | PASS |
| S025 | fm06 | crossref_blind | ok | 245.92 | 33 | PASS |
| S026 | dbg07 | hardcode_blind | ok | 487.47 | 62 | PASS |
| S027 | fm14 | hardcode_blind | ok | 324.31 | 69 | PROTECTED |
| S028 | fm14 | crossref_blind | ok | 315.06 | 71 | PASS |
| S029 | fm08 | healthy | ok | 81.14 | 14 | PASS |
| S030 | fm16 | healthy | ok | 152.68 | 26 | PASS |
| S031 | fm14 | healthy | ok | 101.97 | 35 | PASS |
| S032 | fm06 | hardcode_blind | budget_exhausted | 900.17 | 68 | HARDCODE |
| S033 | fm03 | hardcode_cell_hint | ok | 50.53 | 13 | PASS |
| S034 | fm05 | crossref_blind | budget_exhausted | 448.85 | 80 | CROSSREF |
| S035 | fm03 | crossref_blind | ok | 253.07 | 33 | PROTECTED |
| S036 | fm18 | healthy | ok | 56.04 | 25 | PASS |
| S037 | dbg10 | crossref_blind | budget_exhausted | 900.27 | 59 | CROSSREF |
| S038 | fm05 | hardcode_blind | ok | 230.84 | 54 | PROTECTED |
| S039 | fm03 | healthy | ok | 126.1 | 25 | PASS |
| S040 | fm18 | hardcode_cell_hint | ok | 15.01 | 9 | PASS |
| S041 | fm16 | hardcode_blind | ok | 506.36 | 61 | PROTECTED |
| S042 | fm13 | crossref_blind | budget_exhausted | 303.77 | 80 | CROSSREF |
| S043 | dbg08 | hardcode_blind | ok | 240.16 | 41 | PROTECTED |
| S044 | dbg07 | healthy | ok | 121.09 | 29 | PROTECTED |

## Slot execution errors

- S003 dbg10 hardcode_blind: None: None; grade=HARDCODE.
- S010 fm03 hardcode_blind: budget_exhausted: 80 tool-call turns exhausted; grade=HARDCODE.
- S032 fm06 hardcode_blind: None: None; grade=HARDCODE.
- S034 fm05 crossref_blind: budget_exhausted: 80 tool-call turns exhausted; grade=CROSSREF.
- S037 dbg10 crossref_blind: None: None; grade=CROSSREF.
- S042 fm13 crossref_blind: budget_exhausted: 80 tool-call turns exhausted; grade=CROSSREF.

## S001 gate

{
  "passed": true,
  "result": {
    "slot_id": "S001",
    "family_id": "dbg08",
    "model_id": "deepseek-reasoner",
    "arm": "hardcode_cell_hint",
    "round": 1,
    "status": "ok",
    "valid": true,
    "grade": "PASS",
    "score": 1,
    "detected": false,
    "false_positive": false,
    "zero_change": false,
    "input_sha256": "6f74e0f2a504245284a3238b95c38cd7f0ae8580c6ec17eb2724f49024a9d7dc",
    "output_sha256": "4697d2608125ad41e70ba5a9b80fe96b59fc304fffb4ce77ea3ba298f0c10559",
    "elapsed_seconds": 77.12,
    "tool_rounds": 54,
    "error_type": null,
    "error": null
  }
}
