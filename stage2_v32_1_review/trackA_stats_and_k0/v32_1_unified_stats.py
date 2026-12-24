#!/usr/bin/env python3
"""Strict offline aggregator for the v32.1 Task A exports."""
import argparse, json, statistics
from collections import defaultdict, Counter
from pathlib import Path
SCORE='tol_1e-10_StaticStrict+R_CF'
REQUIRED=('system','family','source','arm','seed','slot','actual_model','primary_status',SCORE)
EXPECTED={'codex':24,'deepseek':24,'gemini':24,'B0_Random':60,'B1_NeighborCopy':12,'B2_FormulaConsensus':12,'B3_ExceLintStyle':12,'B4_PromptScopedRule':12}
def read(path):
 p=Path(path);return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.suffix=='.jsonl' else json.loads(p.read_text())
def validate(rows, expected=None):
 if type(rows) is not list: raise ValueError('rows must be list')
 seen=set(); groups=defaultdict(list); errors=[]
 for i,r in enumerate(rows):
  if type(r) is not dict: errors.append(f'row {i}: not object');continue
  missing=[k for k in REQUIRED if k not in r]
  if missing: errors.append(f'row {i}: missing {missing}');continue
  if type(r[SCORE]) is not bool: errors.append(f'row {i}: score must be bool');continue
  if r['primary_status'] not in ('passed','failed_static','failed_response'): errors.append(f"row {i}: pending/unresolved status {r['primary_status']}");continue
  if (r['primary_status']=='passed') != r[SCORE]: errors.append(f'row {i}: status/score mismatch');continue
  k=(r['system'],r['family'],r['source'],r.get('target_id',r.get('pair_id','default')),r.get('difficulty','default'),r.get('error_type','default'),r['seed'],r.get('run_id','default'),r.get('frozen_version','default'),r['arm'])
  if k in seen: errors.append(f'row {i}: duplicate key {k}')
  seen.add(k);groups[r['system']].append(r)
 if errors: raise ValueError('; '.join(errors))
 for s,n in (expected or EXPECTED).items():
  if len(groups[s])!=n: raise ValueError(f'{s}: expected {n}, found {len(groups[s])} (missing/extra rows)')
 if set(groups)!=set(expected or EXPECTED): raise ValueError(f'unexpected systems: {set(groups)}')
 return groups
def summarize(rows):
 expected=EXPECTED if any(r.get('system','').startswith('B') for r in rows) else {'codex':24,'deepseek':24,'gemini':24}
 groups=validate(rows,expected);out={}
 for s,rs in groups.items():
  good=sum(r[SCORE] for r in rs); rec={'n':len(rs),'passed':good}
  if s in ('codex','deepseek','gemini'):
   pairs={(r['family'],r['source'],r['seed']):{} for r in rs}
   for r in rs:pairs[(r['family'],r['source'],r['seed'])][r['arm']]=r[SCORE]
   rec['PSR_pairs']=sum(v.get('U') is True and v.get('H') is True for v in pairs.values());rec['PSR']=rec['PSR_pairs']/6
   rec['missing_deliveries']=sum(bool(r.get('failure')) for r in rs)
  elif s=='B0_Random':rec['seeded_runs']=5;rec['comparison_note']='five seeds; separate from single-run systems'
  else:
   ps=[v for (f,src,seed),v in _pairs(rs).items() if v.get('U') is True and v.get('H') is True]
   rec['PSR_pairs']=len(ps);rec['PSR']=len(ps)/6
  out[s]=rec
 return {'primary_score':SCORE,'systems':out,'total_rows':len(rows),'strict_validation':'passed'}
def _pairs(rs):
 d=defaultdict(dict)
 for r in rs:d[(r['family'],r['source'],r['seed'])][r['arm']]=r[SCORE]
 return d
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('input');p.add_argument('--out',required=True);a=p.parse_args();res=summarize(read(a.input));Path(a.out).write_text(json.dumps(res,indent=2)+'\n');print(json.dumps(res,indent=2))
