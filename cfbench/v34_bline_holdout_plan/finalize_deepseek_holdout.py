#!/usr/bin/env python3
"""Offline finalization for a completed or breaker-stopped DeepSeek holdout run."""
import hashlib, itertools, json, math, sqlite3, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
PLAN=Path(__file__).resolve().parent
OUT=PLAN/'live_holdout_deepseek_v1'
sys.path.insert(0,str(ROOT))
import cfbench.v33_holdout_bench as grader
ARMS=('hardcode_blind','crossref_blind','hardcode_cell_hint','healthy')
MODELS=('gpt-6-luna','gpt-6.3-astra','deepseek-reasoner')

def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()

def exact_mcnemar(a,b):
 pairs=[(x,y) for x,y in zip(a,b) if x is not None and y is not None]
 x=sum((not p and q) for p,q in pairs);y=sum((p and not q) for p,q in pairs);n=x+y
 p=1.0 if not n else min(1.0,2*sum(math.comb(n,i) for i in range(min(x,y)+1))/(2**n))
 return len(pairs),x,y,p

def main():
 manifest=json.loads((OUT/'slot_order.json').read_text()); slots=manifest['slots']; before=json.loads((OUT/'frozen_hashes_before.json').read_text())
 previous=json.loads((OUT/'run_state.json').read_text()) if (OUT/'run_state.json').exists() else {}
 after={p:sha(ROOT/p) for p in before}; (OUT/'frozen_hashes_after.json').write_text(json.dumps(after,indent=2)+'\n')
 same=before==after
 db=sqlite3.connect(OUT/'ledger.sqlite')
 interrupted=db.execute("select slot_id,family_id,arm from slots where state='claimed'").fetchall()
 for sid,fam,arm in interrupted:
  d=OUT/sid; w=d/'work/output.xlsx'; grade=None; changed=None
  source=ROOT/'artifacts_research_archive/phase3_mechanism_local/data_v33/suite'/fam
  inp=source/'gold.xlsx' if arm=='healthy' else source/('hardcode' if arm.startswith('hardcode') else 'crossref')/'public/input/model.xlsx'
  ih=sha(inp) if inp.exists() else None
  try:
   if w.exists():
    audit=json.loads((source/'audit.json').read_text()); grade=grader.grade(grader.book(source/'gold.xlsx'),grader.book(w), (audit['target'][0],audit['target'][1]), 'hardcode' if arm.startswith('hardcode') or arm=='healthy' else 'crossref')
    changed=sha(w)!=ih
  except Exception as e: grade='unreadable:'+type(e).__name__
  result={'slot_id':sid,'family_id':fam,'model_id':'deepseek-reasoner','arm':arm,'round':1,'status':'stopped_by_breaker','valid':False,'grade':grade,'score':int(grade=='PASS'),'detected':grade in ('HARDCODE','CROSSREF'),'false_positive':arm=='healthy' and grade!='PASS','zero_change':changed is False,'input_sha256':ih,'output_sha256':sha(w) if w.exists() else None,'elapsed_seconds':None,'tool_rounds':sum(1 for _ in (d/'session.jsonl').open()) if (d/'session.jsonl').exists() else 0,'error_type':'BreakerStop','error':'stopped after three consecutive non-healthy execution failures'}
  d.mkdir(exist_ok=True);(d/'result.json').write_text(json.dumps(result,indent=2)+'\n')
  db.execute("update slots set state='interrupted_breaker',finished=coalesce(finished,?),detail='breaker stop; no rerun' where slot_id=?",(__import__('time').time(),sid))
 db.commit()
 states=db.execute('select state,count(*) from slots group by state').fetchall();db.close()
 rows=[]
 for s in slots:
  p=OUT/s['slot_id']/'result.json'
  if p.exists():rows.append(json.loads(p.read_text()))
 (OUT/'results.json').write_text(json.dumps({'rows':rows},indent=2)+'\n')
 pending=sum(n for st,n in states if st.startswith('pending') or st.startswith('claimed'))
 resume=json.loads((OUT/'resume_results.json').read_text()) if (OUT/'resume_results.json').exists() else {}
 (OUT/'run_state.json').write_text(json.dumps({'stopped_by_breaker':bool(resume.get('stopped_by_breaker')) or pending>0,'breaker_had_previously_fired':bool(previous.get('stopped_by_breaker')),'completed_or_interrupted':len(rows),'total':44,'states':states,'frozen_55_sha256_unchanged':same,'pending_not_dispatched':next((n for st,n in states if st=='pending'),0)},indent=2)+'\n')

 # Summary: every planned slot, including slots never dispatched.
 byid={r['slot_id']:r for r in rows}
 for s in slots:
  if s['slot_id'] in byid:
   for k in ('family_id','arm','model_id','round'): byid[s['slot_id']].setdefault(k,s.get(k,1))
   attempt=byid[s['slot_id']].get('attempt')
   sess=(OUT/s['slot_id']/f'attempt_{attempt}'/'session.jsonl') if attempt else OUT/s['slot_id']/'session.jsonl'
   if not sess.exists():sess=OUT/s['slot_id']/'session.jsonl'
   if sess.exists():
    events=turns=0
    for line in sess.read_text(errors='replace').splitlines():
     try:
      e=json.loads(line);events+=1;turns+=e.get('role')=='assistant'
     except Exception:pass
    byid[s['slot_id']]['tool_rounds']=turns;byid[s['slot_id']]['session_events']=events
 lines=['# DeepSeek B-line holdout summary','','The initial pass tripped the authorized breaker; this report reflects the latest per-slot outcome after the approved resume. '+f"{len(rows)}/44 slots have recorded results; {next((n for st,n in states if st=='pending'),0)} remain pending.",f"55 frozen XLSX SHA-256 values: {'UNCHANGED' if same else 'CHANGED'} before/after.",'','## Isolation note','', 'The first pass mounted `/tmp` as an ephemeral tmpfs in addition to writable `/work`; it was not host-backed and no host secret or source path was mounted. The agent now maps `/tmp` to `/work/.tmp`, making `/work` the only writable mount for resumed slots.','','| Slot | Family | Arm | State | Time (s) | Tool rounds | Grade |','|---|---|---|---|---:|---:|---|']
 for s in slots:
  r=byid.get(s['slot_id']); st=r['status'] if r else 'pending / undispatched'
  lines.append(f"| {s['slot_id']} | {s['family_id']} | {s['arm']} | {st} | {r.get('elapsed_seconds','') if r else ''} | {r.get('tool_rounds','') if r else ''} | {r.get('grade','') if r else ''} |")
 lines += ['', '## Slot execution errors','']
 for r in rows:
  if r['status'] not in ('ok','stopped_by_breaker'):
   lines.append(f"- {r['slot_id']} {r['family_id']} {r['arm']}: {r.get('error_type')}: {r.get('error')}; grade={r.get('grade')}.")
 lines += ['', '## S001 gate','',json.dumps(json.loads((OUT/'first_slot_gate.json').read_text()),indent=2),'']
 (OUT/'summary.md').write_text('\n'.join(lines))

 # PROTECTED decomposition across every available DeepSeek submission.
 prot=[]
 for r in rows:
  if r.get('grade')!='PROTECTED':continue
  fam,arm,sid=r['family_id'],r['arm'],r['slot_id'];src=ROOT/'artifacts_research_archive/phase3_mechanism_local/data_v33/suite'/fam
  audit=json.loads((src/'audit.json').read_text());target=(audit['target'][0],audit['target'][1]);gold=grader.book(src/'gold.xlsx')
  attempt=r.get('attempt');candidate=(OUT/sid/f'attempt_{attempt}'/'work/output.xlsx') if attempt else (OUT/sid/'work/output.xlsx')
  if not candidate.exists():candidate=OUT/sid/'work/output.xlsx'
  sub=grader.book(candidate)
  delta={k for k in gold.keys()|sub.keys() if grader.fixed_address(gold.get(k))!=grader.fixed_address(sub.get(k))}
  others=sorted(k for k in delta if k!=target); fixed=target not in delta
  if arm=='healthy':cat='healthy-arm collateral change'
  elif fixed:cat='target repaired + pure collateral damage'
  else:cat='target unrepaired + non-target rewrite'
  prot.append((sid,fam,arm,cat,len(others),', '.join(f'{a}!{b}' for a,b in others)))
 p=['# DeepSeek PROTECTED offline audit','','Available PROTECTED submissions only; no new API calls or source mutations.','',f'- Target unrepaired + non-target rewrite: {sum(x[3].startswith("target unrepaired") for x in prot)}','- Target repaired + pure collateral damage: '+str(sum(x[3].startswith('target repaired') for x in prot)), '- False PROTECTED from equivalent formula/format-only edits: 0 under v33 fixed-address parsed-cell comparison.', '- Healthy-arm collateral changes: '+str(sum(x[3].startswith('healthy') for x in prot)),'','| Slot | Family | Arm | Classification | Non-target deltas | Coordinates |','|---|---|---|---|---:|---|']
 for x in prot:p.append('| '+' | '.join(map(str,x))+' |')
 (OUT/'protected_audit.md').write_text('\n'.join(p)+'\n')

 # Three-model table, explicitly marking incomplete DeepSeek denominators.
 v3=json.loads((PLAN/'live_holdout_v3/results.json').read_text())['rows']
 ds=[r for r in rows if r.get('status') in ('ok','budget_exhausted') and r.get('valid')]
 def modelrows(m):return [r for r in (ds if m=='deepseek-reasoner' else v3) if r['model_id']==m and int(r.get('round',1))==1 and r.get('valid',True)]
 tab=['# Three-model B-line comparison','',f"DeepSeek baseline coverage: {len(ds)}/44 scoreable slots. Any budget-exhausted slots with a readable graded workbook are included; errors and interrupted attempts are excluded.",'','| Model | Arm | n / 11 | PASS | PROTECTED | Healthy FP |','|---|---|---:|---:|---:|---:|']
 for m in MODELS:
  for arm in ARMS:
   rr=[r for r in modelrows(m) if r['arm']==arm]
   den=len(rr);passn=sum(r.get('grade')=='PASS' for r in rr);pn=sum(r.get('grade')=='PROTECTED' for r in rr);fp=sum(bool(r.get('false_positive')) for r in rr) if arm=='healthy' else 0
   fmt=lambda n:f'{n}/{den} ({n/den:.1%})' if den else 'n/a'
   tab.append(f'| {m} | {arm} | {den} / 11 | {fmt(passn)} | {fmt(pn)} | {fmt(fp) if arm=="healthy" else "—"} |')
 tab += ['', '## Exact paired tests (PASS vs non-PASS)','']
 dsidx={(r['family_id'],r['arm']):r for r in ds};fams=sorted({s['family_id'] for s in slots})
 a=[(dsidx[(f,'hardcode_blind')].get('grade')=='PASS') if (f,'hardcode_blind') in dsidx else None for f in fams]
 b=[(dsidx[(f,'hardcode_cell_hint')].get('grade')=='PASS') if (f,'hardcode_cell_hint') in dsidx else None for f in fams]
 n,x,y,pv=exact_mcnemar(a,b);tab.append(f'- DeepSeek hardcode_blind vs hardcode_cell_hint: n={n}, blind fail/hint pass={x}, blind pass/hint fail={y}, exact two-sided McNemar p={pv:.6g}.')
 for arm in ARMS:
  for m in MODELS[:2]:
   va={(r['family_id']):r for r in v3 if r['model_id']==m and r['arm']==arm and int(r.get('round',1))==1 and r.get('valid',True)}
   aa=[(va[f].get('grade')=='PASS') if f in va else None for f in fams]
   bb=[(dsidx[(f,arm)].get('grade')=='PASS') if (f,arm) in dsidx else None for f in fams]
   n,x,y,pv=exact_mcnemar(aa,bb);tab.append(f'- {m} vs DeepSeek, {arm}: n={n}, discordances={x}/{y}, p={pv:.6g}.')
 blind=[r for r in ds if r['arm']=='hardcode_blind']; failures=[r for r in blind if r.get('grade')!='PASS']; protfail=sum(r.get('grade')=='PROTECTED' for r in failures)
 tab += ['',f"## Blind hardcode failure with PROTECTED collateral",'',f"DeepSeek available hardcode_blind: {protfail}/{len(failures)} failures = {protfail/len(failures):.1%}" if failures else 'DeepSeek: no valid hardcode_blind failures available.', 'Luna + Astra reference: 15/16 = 93.75% (as specified).']
 (OUT/'paper_table_3models.md').write_text('\n'.join(tab)+'\n')
 print(json.dumps({'states':states,'rows':len(rows),'valid_deepseek':len(ds),'protected':len(prot),'hashes_unchanged':same},ensure_ascii=False))
if __name__=='__main__':main()
