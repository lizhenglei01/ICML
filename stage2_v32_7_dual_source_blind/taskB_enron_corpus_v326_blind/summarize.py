from run_enron import *
from collections import Counter
import csv
def reason(s):
 if not s:return ''
 for t in ('endpoint','requires two numeric leaves','unsupported rebuild closure','contaminated closure','unsupported dependency','shared rebuild','joint or exact parity failed','no passing interior candidate'):
  if s.startswith(t):return t
 return 'other'
def census(d):
 known={'non-numeric/zero','terminal','business key','outside arithmetic/SUM','no consensus','independent mismatch','two drivers unavailable','no applicable mutation','blank denominator','core drift'}
 c=Counter()
 for k,v in d.items():c[k if k in known else 'other']+=v
 return dict(c)
def evidence(d):
 if not isinstance(d,dict) or 'joint' not in d:return None
 z={'joint':d['joint'],'stable':d.get('stable'),'witness':d.get('witness'),'error_contract':True if 'second_errors' in d else None}
 for tag,v in [('B',d),('Astar',d.get('astar',{}))]:
  z[tag]=dict(KU_identical=v.get('identical'),xml_equal=v.get('xml'),H_alarms=len(v['preexisting']) if 'preexisting' in v else None,U_hits=len(v['violations']) if 'violations' in v else None,unique=v.get('unique'))
 z['max_abs_error']={k:max(x[2] for x in rows) for k,rows in d.get('checks',{}).items()}
 return z
def collect():
 rows=[]
 for line in (P/'times').read_text().splitlines():
  step,k,t,u,h=line.split();out=P/step/('external_'+sha(P/'input.json'));r=read(out/(k+'.json'));a=r.get('attempts',[]);s=r.get('score');f=r.get('terminal_fallback')
  why=[reason(x.get('reject')) for x in a if x.get('reject')]
  first=why[0] if why else ('unsafe/volatile' if not read(P/'input.json')[k]['canonical_sha256'] else r.get('failure') or ('empty pool' if r.get('eligible')==0 else reason(r.get('unsupported'))))
  gate=None
  if s:
   gate=s['joint'] and s['stable'] and all(z['identical'] and z['xml'] and z['unique'] and z['preexisting']==[] and z['violations']==[z['target']] for z in (s,s['astar'])) and not s['errors'] and not s['second_errors'] and r['H_alarms']==0 and all(len(s['checks'][j])==5 and all(x[2]==0 for x in s['checks'][j]) for j in 'HU')
  rows.append(dict(id=k,step=int(step),seconds=round((int(u)-int(t))/1e9,3),status=r['status'],normalized='canonical_sha256' in r,nodes=r.get('nodes'),bad=len(r.get('bad',{})),baseline_errors=len(r.get('baseline_error_cells',{})) if 'baseline_error_cells' in r else None,drift=len(r['drift']) if 'drift' in r else None,strict_count=r.get('strict_count'),fallback=f,eligible=r.get('eligible'),attempts=len(a),first_reject=first,H_alarms=r.get('H_alarms'),slots=int(bool(r['items'])),inputs=len(r['items']),all_gates=gate,gate_evidence=[evidence(x.get("detail")) for x in a if evidence(x.get("detail"))]+([evidence(s)] if s else []),static_rejections=census(r.get('static_rejections',{})),fallback_rejections=census(r.get('fallback_audit',{}).get('static_rejections',{})),rejects=dict(Counter(why))))
 return rows
def agg(rows):
 return dict(workbooks=len(rows),normalized=sum(x['normalized'] for x in rows),pool_nonempty=sum(bool(x['eligible']) for x in rows),**{k:sum(x[k] or 0 for x in rows) for k in ['strict_count','eligible','attempts','slots','inputs']},seconds=round(sum(x['seconds'] for x in rows),3),first_reject=dict(Counter(x['first_reject'] for x in rows if x['first_reject'])),attempt_rejects=dict(sum((Counter(x['rejects']) for x in rows),Counter())))
if __name__=='__main__':
 rows=collect();assert len(rows)==30
 totals={str(i):agg([x for x in rows if x['step']==i]) for i in [1,2]}
 totals['terminal_only']=agg([x for x in rows if x['fallback']])
 result=dict(source_type='enron_corporate_archive',independent_company_count=1,model_calls=0,seed=731,budget=8,freeze=read(P/'freeze.json'),after=read(P/'after.json'),totals=totals,rows=rows)
 m.dump(Path('enron_blind_summary.json'),result)
 with open('enron_blind_summary.csv','w') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader()
  for row in rows:w.writerow({k:json.dumps(v) if isinstance(v,(list,dict)) else v for k,v in row.items()})
 print(totals)
