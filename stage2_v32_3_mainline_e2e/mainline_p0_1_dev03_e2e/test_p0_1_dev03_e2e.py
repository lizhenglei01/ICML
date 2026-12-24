from pipeline import *
import collections
sys.path.append(str(D/'v31_3_frozen_dev24'))
import check_xml as xml
def validate(live=True,partial=False):
 assert __debug__
 checks()
 assert lock['roster_sha256']=='cbef356a2379c01732aef49fa465e9ecd63fd7f9b43412d22946ef1f1d517c5f'
 r=get(P/'ablation.json')[0];judge=r['score'];assert all(judge[t] for t in ['joint','valid','matched','stable','unique','witness','blank','identical','xml','edit'])
 ref=next(x for x in csv.DictReader(open(T/'ablation_fixed.csv')) if (x['book'],x['method'],x['seed'])==('dev_03','M2+','731'))
 assert r['files']['U']==ref['U'] and r['sequence']==json.loads(ref['sequence']) and r['attempts']==json.loads(ref['attempts'])
 assert judge['children'] and len(get(P/'paired.json'))==10
 for v in get(P/'paired.json'):assert len(v['B'])>=4 and all(E.close(x,y) for x,y in zip(v['B'],v['Astar'],strict=True))
 for src in ['B','Astar']:
  kp=P/'keys'/src/'key.json';m=get(kp)
  files={a:O/z['folder'] for a,z in m['files'].items()}
  w={a:(p/'input.xlsx').read_bytes() for a,p in files.items()};q={a:(p/'prompt.txt').read_bytes() for a,p in files.items()}
  assert w['K']==w['U'] and q['U']==q['H'] and q['K']==q['U']+('\nInspect this location: '+m['target']+'.').encode()
  assert xml.signatures(w['U'])==xml.signatures(w['H']) and xml.guess(w['U'])!=m['target'] and xml.guess(w['H']) is None
  for x in roster:
   if x['source']==src:assert (x['input_sha'],x['prompt_sha'],x['key_sha'])==(E.digest(w[x['arm']]),E.digest(q[x['arm']]),sha(kp))
 assert len(list((O/'public').glob('*/*')))==16
 gate=get(O/'offline_gate.json');assert gate['passed'] and gate['shuffled_equal'] and gate['rows_sha']==sha(O/'offline24.jsonl')
 offline=stats.read(O/'offline24.jsonl');assert len(set(r['profile'] for r in offline))==5
 for x in offline:
  for k in [old,'K4','K6']:assert x[k]==(x['profile']=='gold' or (x['profile']=='noop' and x['arm']=='H'))
 legacy=get(O/'legacy72_provenance_table.json');assert len(legacy)==len(list(csv.DictReader(open(O/'legacy72_provenance_table.csv'))))==72
 stats.check_manifest(legacy)
 for x in legacy:
  assert x['input_match'] and x['prompt_match'] and x['M2plus_B_U_seeds']==dict(dev_01=[732],dev_02=[],dev_04=[731])[x['family']]
  kp=F/'private'/x['family']/x['source']/'key.json';assert sha(kp)==x['key_sha']
  folder=F/get(kp)['files'][x['arm']]['folder'];assert sha(folder/'input.xlsx')==x['input_sha'] and sha(folder/'prompt.txt')==x['prompt_sha']
  sd=A/'runner/runs'/x['system']/'slots'/x['slot']
  for f,k in [('output.xlsx','output_sha'),('decision.json','decision_sha')]:
   p=sd/'first_submission'/f;assert (sha(p) if p.exists() else None)==x[k]
 views={'offline24':roster,'legacy72':get(O/'legacy72_manifest.json')}
 if live:
  views.update(deidentified_dev03_24_slots=roster,combined96=get(O/'combined96_manifest.json'))
  actual=stats.read(O/'deidentified_dev03_24_slots.jsonl')
  assert len(actual)==24 and stats.read(O/'combined96.jsonl')==stats.read(O/'legacy72.jsonl')+actual
 if partial:
  actual=stats.read(O/'deepseek8.jsonl')
  assert len(actual)==8 and all(x['system']=='deepseek' for x in actual)
  pending=actual+[dict(x,adjudication='pending') for x in roster if x['system']!='deepseek']
  random.Random(153).shuffle(pending)
  for k,d in get(O/'partial_dev03_stats.json').items():assert d==stats.summary(roster,pending,k)
 if live or partial:
  events=[]
  for x in actual:
   sd=P/'live'/x['system']/'slots'/x['slot'];g=get(sd/'slot_record.json')
   events.extend([(g['started'],1,x['system']),(g['finished'],-1,x['system'])])
   assert sha(sd/'workdir/workbook.xlsx')==x['input_sha'] and sha(sd/'workdir/prompt.txt')==x['prompt_sha']
   assert len(list((sd/'attempts').iterdir()))==1 and g['timeout']==900 and g['status']=='completed' and g['model']==models[x['system']]
   assert x['actual_model']==models[x['system']] or x['adapter_error']
   assert {p.name:sha(p) for p in (sd/'first_submission').iterdir()}==g['first_submission']
   assert x['output_sha']==g['first_submission'].get('output.xlsx') and x['decision_sha']==g['first_submission'].get('decision.json')
   assert x['delivered'] or x['failure']
   assert x[old]==get(sd/'graded.json')['business']
   ev=get(sd/'K_evidence.json')
   for k in [4,6]:assert x['K'+str(k)]==(len(ev)==7 and all(q['match'] for q in ev[:k+1]))
  running=collections.Counter()
  for t,delta,system in sorted(events):
   running[system]+=delta
   assert 0<=running[system]<=3 and sum(running.values())<=9
  assert not any(running.values())
 for view,manifest in views.items():
  records=stats.read(O/(view+'.jsonl'));data=get(O/(view+'_stats.json'))
  for k in [old,'K4','K6','localized','delivered']:
   random.Random(153).shuffle(records)
   assert data[k]==stats.summary(manifest,records,k)
 for f in O.iterdir():
  if f.suffix in ['.json','.jsonl','.csv','.md']:
   clean(f.read_bytes())
   contents=f.read_text().casefold()
   assert not any(n.casefold() in contents for n in get(F/'company_names.json')),f.name
 print('PASS',list(views)+(['deepseek8'] if partial else []))
if __name__=='__main__':validate(len(sys.argv)==1,'--deepseek' in sys.argv)
