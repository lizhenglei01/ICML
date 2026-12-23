from common import *
from collections import Counter,defaultdict
from v31_grade_and_stats import MODES,TIERS
def records():
 for p in sorted([*A.glob('traditional/slots/*/graded.json'),*A.glob('runner/runs/*/slots/*/graded.json')]):
  g=get(p);sd=p.parent;old=g.get('old',{});live=not old;provider=g['provider']
  stats={};calls=None;responses=set();actual=g.get('actual_model');window=None
  if provider=='codex':
   for f in sd.glob('attempts/*/cli_session/sessions/**/*.jsonl'):
    for line in f.open():
     x=json.loads(line);v=x['payload']
     if x['type']=='turn_context':actual=v['model'];assert v['effort']=='medium'
     if x['type']=='token_usage_record':
      calls=(calls or 0)+1;responses.add(v['response_id']);assert v['model']==g['model']
     if v.get('type')=='token_count' and v.get('info'):window=v['info'].get('model_context_window')
  for t in ([g['usage']] if isinstance(g.get('usage'),dict) else g.get('usage') or []):
   for k,v in t.items():
    if type(v)==int:stats[k]=stats.get(k,0)+v
  hashes=g['first_submission'];h=None;arm=g['arm'];changes=g.get('changes',[]);f=g.get('failure_type')
  if arm=='H':
   if 'output.xlsx' not in hashes:h='missing'
   elif 'preserved' not in g:h='unreadable_or_unverified'
   elif changes or g.get('author_changes'):h='content_edit'
   elif not g['preserved']:h='structure_or_style_review'
   elif hashes['output.xlsx']==g['input_hash']:h='identical'
   else:h='harmless_repack'
  raw_failure=f
  if g.get('adapter_error') and not g['business']:f='turn_limit' if g['adapter_error']=='turn_limit' else 'harness_or_env_error'
  if f=='model_invalid_decision_json' and g.get('decision',{}).get('status')=='valid':f='model_incorrect_decision'
  if not live and f:f=f.removeprefix('model_')
  rec=dict(system=provider,slot=g['slot_id'],family=g['family'],source=g['source'],arm=arm,seed=g.get('seed'),model=g.get('model'),actual_model=actual,input_sha=g['input_hash'],prompt_sha=g['prompt_hash'],output_sha=hashes.get('output.xlsx'),decision_sha=hashes.get('decision.json'),api_requests=len(responses) if calls else g.get('api_requests'),api_basis='distinct_response_ids' if calls else ('client_requests' if live else None),usage_records=calls,tool_calls=g.get('tool_calls'),tokens=stats,context=window,cost=g.get('cost'),elapsed=g.get('elapsed'),adapter_error=g.get('adapter_error'),failure=f,grader_failure=raw_failure,primary_status=g["primary_status"],action=g.get('decision',{}).get('action'),changes=changes,non_target=g.get('non_target_changes'),localized=g.get('localization_correct'),formula_present=g.get('live'),formula_static_ok=g['workbook_scores'].get(MODES[1],{}).get(TIERS[1]),health=h,decision_status=g.get('decision',{}).get('status'),old_strict=old.get('delivery_strict'),old_business=old.get('delivery_business'),manual='pending',r_count=g['r_probe_count'],dual_count=g['dual_probe_count'],dual_status=g['dual_status'])
  for mode in MODES:
   for tier in TIERS:rec[mode+'_'+tier]=g['scores'][mode][tier]
   rec[mode+'_R_probes']=g['dynamic'].get(mode,{}).get('reference',[])
   rec[mode+'_Dual_probes']=g['dynamic'].get(mode,{}).get('dual',[])
  yield rec
def aggregate(rows):
 results=[]
 for name in sorted(set(r['system'] for r in rows)):
  for mode in MODES:
   for tier in TIERS:
    k=mode+'_'+tier
    agg=[]
    for s in ('B','Astar'):
     sub=[r for r in rows if r['system']==name and r['source']==s]
     def rate(arm,key=k):
      xs=[r[key] for r in sub if r['arm']==arm]
      return sum(xs)/len(xs) if xs and None not in xs else None
     pairs=defaultdict(dict)
     for r in sub:pairs[r['family'],r['seed']][r['arm']]=r[k]
     c=Counter((p['U'],p['H']) for p in pairs.values())
     d=dict(system=name,mode=mode,tier=tier,source=s,n=len(sub),**{x:rate(x) for x in 'CKUH'})
     for x in 'CK':d[x+'-U']=d[x]-d['U'] if None not in (d[x],d['U']) else None
     d.update(pairs=len(pairs),both=c[True,True],only_U=c[True,False],only_H=c[False,True],neither=c[False,False],unknown=sum(n for k1,n in c.items() if None in k1),PSR=c[True,True]/len(pairs) if None not in (d['U'],d['H']) else None,U_localization=rate('U','localized'),H_types=dict(Counter(r['health'] for r in sub if r['arm']=='H')))
     agg.append(d)
    b,a=agg
    for d in agg:d['K-U_interaction']=None if None in (b['K-U'],a['K-U']) else b['K-U']-a['K-U']
    results.extend(agg)
 return results
if __name__=='__main__':
 rows=list(records());table('unified_slots.csv',rows);save('unified_slots.json',rows)
 live=[r for r in rows if r['model']]
 Path('deidentified_live_slots.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in live))
 agg=aggregate(rows);table('comparison.csv',agg);save('comparison.json',agg)
 print(Counter((r['system'],r['failure']) for r in rows))
