"""Exclusive, single-pass P217 generation. No search on import."""
import os, sys, json, hashlib, datetime, subprocess, collections
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
sys.dont_write_bytecode=True
D=Path(__file__).resolve().parent
P=D.parent/'p225_autostealth_v10_arch_refactor'
C=D.parent/'p217_multidomain_corpus_wave2'
E=P/'auto_stealth_3l_v10.py'
L=C/'holdout_lock.json'
H='aafabdc72e26b618e4cc67337dd93f87d328a69c59dd21bb13fecdd65ed1d89d'
K='8cd93e73c1167df20581fd2338b5d9c7a4dedd26a5abde0efacabe7751d0a55c'
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='microseconds')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def save(p,x):
 with p.open('x') as f:
  json.dump(x,f,ensure_ascii=False,indent=1,allow_nan=False)
  f.flush();os.fsync(f.fileno())
def source(x):return C/'private_raw'/(x['id']+'.xlsx')
def inputs():
 assert sha(E)==H and sha(L)==K
 lock=read(L)
 m=C/'corpus_manifest.json'
 assert sha(m)==lock['files'][m.name] and lock['pool']=='blind_holdout_wave2' and lock['development']==[]
 rows=[{k:r[k] for k in ('id','sha256','license','domain','sheets','formulas')} for r in read(m)['records']]
 assert len(rows)==len(set(r['sha256'] for r in rows))==46 and {x['id']:x['sha256'] for x in rows}==lock['blind']
 assert [sum(r['domain']==j for r in rows) for j in range(5)]==[7,10,9,12,8]
 assert set(lock['blind'].values()).isdisjoint(x['sha256'] for x in read(P/'precommit.json')['inputs'])
 for r in rows:
  assert r['id']=='P217_'+r['sha256'][:16] and not source(r).is_symlink() and sha(source(r))==r['sha256']
 return rows
def engine():
 assert sha(E)==H
 sys.path.insert(0,str(P))
 import auto_stealth_3l_v10 as a
 assert Path(a.__file__).resolve()==E
 return a
def one(x):
 a=engine()
 t=now()
 result=a.worker((source(x),x['sha256'],D/'blind'))
 path=D/'blind'/x['sha256']/'diagnostics.json'
 return dict(id=x['id'],start=t,finish=now(),pid=os.getpid(),status=result['status'],diag_sha256=sha(path),mtime_ns=path.stat().st_mtime_ns)
domains=['库存供应链','能源电力','工资排班','制造产能定价','行业运营']
rules=dict(
 scope='All 46 distinct locked SHA256, one worker invocation each, no retries, tuning, replacements or exclusions from full denominator. Local only. Zero model calls.',
 applicability='Frozen diagnostic eligible only. All diagnostic blocks count as candidates. Automatic = emitted package. Count unique books per group and packages separately. Report full and eligible coverage for reviewed primary only. Undefined denominator is NA.',
 primary=['unified_default','unified_counterfactual_v0'],ablation_only=['mixed_branch_ablation'],
 replay='Every emitted package, even exclusions. Check clean source + drivers + F/G vs saved bytes. Two fresh independent Calc profiles and PIDs, disk inputs in V3_Stress, V2_Symptom, V1_Math, V0_Hidden order. Require exact replicate and diagnostic agreement, V0 whole grid identical, target max abs delta 0 < V1 < V2 < V3 with frozen tolerance and ladder, direct violation, symptom, wrapper and check gates, original and equivalent repair match all grids, visible lookup passes only V0..2 and fails V3. Failed or unresolved checks exclude.',
 blank='Both P225 primary and all P217 outputs. Inspect V0 input and gold, all sheets and all non-target formulas irrespective of cache (including absent, blank, zero, inactive or hidden), all immediately adjacent row/column formulas and controls. Exclude full F literal or Excel-translatable template from any target, including intact protected expression under extra wrappers. Record sheet, address, formula, cached and live V0 value for hits. Flag direct portable copies conservatively even if active. Distinguish business analogues.',
 analogy='Exclude explicit solution instructions on any sheet, or paired metrics/scenarios/periods with matching business roles and protected rule after field remapping, including extra wrappers or comparable shared thresholds. Review text and other boundary formulas across sheets. Generic unrelated bounds alone insufficient. Ambiguity unresolved excludes.',
 balance='Inspect all four gold grids and negative cells against labels and relations. Reject negative absolute stocks (inventory, cash, assets, outstanding debt, physical nonnegative capacity or quantities) below -1e-8. Net flows, sign conventions, rates, changes, margins, differences or losses are not stocks. Record evidence and adjudicate by role.',
 hidden='Default and mixed require no actual V0 edits. Counterfactual requires native target difference, changed high-priority nonhistorical business drivers within original bounds, integer rules, no date, ID, index, switch or actual. Up to two independent or one synchronized series <=12, ratio spread <1e-9 for series, max relative change <=0.120000001. Inspect meaning, count and magnitude.',
 flags='V1 local sign anomaly per frozen diff (gold nonnegative to negative or negative to positive) reported, not exclusion. V2 must pass frozen middle symptom test on direct violations. Retain frozen Tier_0_ZeroCue vs Tier_1_NaturalContext. License from locked manifest, MIT, Apache-2.0 and BSD-3-Clause count explicit, NOASSERTION local only. Neither tier nor license changes numerical acceptance.',
 history='Historical sources retain fixed original denominators and versions, no pooling across stages. Mark unrun or unavailable results as NA, keep development distinct from historical and final blind tests.')
if __name__=='__main__':
 assert __debug__ and not (D/'blind').exists()
 os.umask(0o077)
 rows=inputs()
 ver=subprocess.check_output(['libreoffice','--version'],text=True).strip()
 assert '7.3.7.2' in ver
 pre=D/'precommit.json'
 save(pre,dict(new_calls=0,engine_sha256=H,holdout_lock_sha256=K,script_sha256=sha(Path(__file__)),prompt_sha256=sha(P/'TASK.md'),libreoffice=ver,domains=domains,inputs=rows,budget=dict(search_s=210,calc_s=60,block=512,grid=1800000,large_workers=2,ordinary_workers=8,large_above_formulas=15000),rules=rules,freeze_utc=now()))
 pre.chmod(0o400)
 (D/'blind').mkdir()
 info=dict(start=now(),precommit_sha256=sha(pre),new_calls=0)
 save(D/'launch.json',info)
 with ProcessPoolExecutor(2) as big, ProcessPoolExecutor(8) as small:
  pending=[(big if x['formulas']>15000 else small).submit(one,x) for x in sorted(rows,key=lambda x:-x['formulas'])]
  info['runs']=[p.result() for p in as_completed(pending)]
 assert sha(E)==H and sha(L)==K and sha(pre)==info['precommit_sha256']
 save(D/'finish.json',dict(**info,finish=now()))
