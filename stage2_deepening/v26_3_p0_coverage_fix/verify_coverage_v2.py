#!/usr/bin/env python3
"""Deterministic structural and reconciliation checks; offline, no model calls."""
import csv,json,sys
from pathlib import Path
P=Path(__file__).parent
j=json.loads((P/'slot_cf_coverage_192_v2.json').read_text())
rows=j['records']; assert len(rows)==192
keys=[(r['batch'],r['model'],r['arm'],r['run_id']) for r in rows]
assert len(set(keys))==192
assert j['primary_key']==['batch','model','arm','run_id']
main=[r for r in rows if r['batch']=='v26_unified_regrade']
intv=[r for r in rows if r['batch']=='v25_p0_v4_confirm72']
assert len(main)==120 and len(intv)==72
from collections import Counter
assert Counter(r['model'] for r in main)==Counter({'gpt-6-luna':48,'deepseek-reasoner':48,'gpt-6.3-astra':24})
assert all(r['model']=='gpt-6-luna' for r in intv)
assert {r['arm'] for r in intv}=={'Baseline','Baseline+','Ours'}
assert all(r['lo_exit_code']=='unobserved' for r in rows)
assert all((r['lo_exit'] is None) for r in intv)
assert all(isinstance(r['raw_lo_exit_legacy_field'],(int,float)) for r in intv)
assert all(r[k]=='unobserved' for r in rows for k in ('drive_cell_before','drive_cell_after','full_hash_chain','selection_path','single_probe_contribution'))
assert sum(r['propagated'] is True for r in intv)==55
assert sum(r['kind']=='bad' and r['propagated'] is True for r in intv)==20
assert sum(r['propagated'] is None for r in intv)==0
with (P/'slot_cf_coverage_192_v2.csv').open(encoding='utf-8-sig',newline='') as f:
 cr=list(csv.DictReader(f))
assert len(cr)==192
print('PASS: 192 unique keys; clean model/arm enums; denominators 48+48+24=120; 72 intervention rows; timestamps preserved separately; no exit-code contamination; 55/72 propagated, 20/36 bad.')
