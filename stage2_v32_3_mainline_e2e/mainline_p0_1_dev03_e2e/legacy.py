from pipeline import *
import ast
def prompt(k,a):
 tree=ast.parse((D/'v31_3_frozen_dev24/build_four_state.py').read_text()).body[1]
 body=tree.body
 start=next(i for i,v in enumerate(body) if isinstance(v,ast.Assign) and getattr(v.targets[0],'id',None)=='common')
 env={'k':k};exec(compile(ast.Module(body=body[start:start+4],type_ignores=[]),'prompts','exec'),env)
 return env['prompts'][a].encode()
def run():
 freeze=get(F/'freeze_manifest.json');R=freeze['roster_sha256'];assert R=='d1f0f58ecb93e5a7f8f0760418f78b95391e8cb493046f403dea0ce7f0138269'
 slots={(x['system'],x['slot']):x for x in stats.read(A/'deidentified_live_slots.jsonl')};kresults={(x['system'],x['slot']):x for x in get(B/'pilot180.json')['records'] if x['group']=='live'}
 assert slots.keys()==kresults.keys() and len(slots)==72
 sweep=list(csv.DictReader(open(T/'all_static_candidates.csv')))
 ab=get(T/'private/ablation.json')
 funnel=[x for x in sweep if x['book']=='dev_03']
 assert len(funnel)==40 and sum(x['joint']=='True' for x in funnel)==21 and sum(x['failure_stage']=='rebuild_Astar' for x in funnel)==19
 table(P/'dev03_all_static_candidates.csv',funnel)
 save(O/'funnel.json',dict(source_sha=sha(T/'all_static_candidates.csv'),static=40,joint=21,rebuild_Astar_failed=19,rows=[{k:x[k] for k in ['index','joint','valid_B','failure_stage','u_sha256']} for x in funnel]))
 rows=[];manifest=[];provenance=[]
 for sysname in models:
  root=A/'runner/runs'/sysname
  for r in get(root/'roster.json'):
   f,s,a,uid=r['family'],r['source'],r['arm'],r['slot_id'];kp=F/'private'/f/s/'key.json';m=get(kp);v=m['files'][a];folder=F/v['folder']
   assert sha(kp)==r['key_hash']==freeze['hashes'][str(kp.relative_to(F))]
   sd=root/'slots'/uid;g=get(sd/'slot_record.json');x=slots[sysname,uid];z=kresults[sysname,uid]
   assert (f,s,a)==(x['family'],x['source'],x['arm'])==(z['family'],z['source'],z['arm'])
   assert r['input_hash']==sha(folder/'input.xlsx')==sha(sd/'workdir/workbook.xlsx')==x['input_sha']==v['input_hash']
   assert r['prompt_hash']==sha(folder/'prompt.txt')==sha(sd/'workdir/prompt.txt')==x['prompt_sha']==v['prompt_hash']
   assert x['output_sha']==z['output_sha'] and x[old]==(z['old_verdict']=='PASS')
   for n,h in [('decision.json','decision_sha'),('output.xlsx','output_sha')]:
    p=sd/'first_submission'/n;assert (sha(p) if p.exists() else None)==x[h]==g['first_submission'].get(n)
   b=get(F/'private'/f/'B/key.json');u=b['files']['U']['input_hash']
   hit,=[q for q in sweep if q['book']==f and q['u_sha256']==u];p=T/'private/cache'/f/hit['index'];result=get(p/'result.json')
   assert result['target']==b['target'] and result['formula']==b['formula'] and result['fault']==b['fault'] and result['probes']==b['probes']
   prefix='' if s=='B' else 'A';wb=p/(prefix+a+'.xlsx')
   selected=[q for q in ab if q['method']=='M2+' and q['book']==f and q['files']['U']==u]
   match=[q['seed'] for q in selected if (q['files'] if s=='B' else q['shared']['files'])[prefix+a]==x['input_sha']]
   expected=E.digest(prompt(m['target'],a))
   base=dict(system=sysname,slot=uid,family=f,source=s,arm=a,input_sha=r['input_hash'],prompt_sha=r['prompt_hash'],key_sha=r['key_hash'],frozen_version='legacy_3.1.4_d1f0f58e')
   manifest.append(base)
   assert z['v321_verdict'] in ['PASS','FAIL'] and z['v321_k6'] in ['PASS','FAIL']
   rows.append(dict(base,**{k:x[k] for k in [old,'primary_status','output_sha','decision_sha','failure']},localized=x['localized'] is True,delivered=bool(x['output_sha'] and x['decision_sha']),K4=z['v321_verdict']=='PASS',K6=z['v321_k6']=='PASS'))
   provenance.append(dict(base,legacy_roster_sha=R,legacy_manifest_sha=sha(F/'freeze_manifest.json'),dispatch_sha=sha(root/'roster.json'),canonical_sha=hit['canonical_sha256'],enumeration_index=int(hit['index']),enumeration_sha=sha(p/'result.json'),enumerated_input_sha=sha(wb),input_match=sha(wb)==x['input_sha'],prompt_rebuilt_sha=expected,prompt_match=expected==x['prompt_sha'],M2plus_B_U_seeds=[q['seed'] for q in selected],M2plus_state_match=match,comparison_version_sha=sha(O/'versions.json'),answer_key_basis='original frozen key verified; enumeration did not serialize key',output_sha=x['output_sha'],decision_sha=x['decision_sha']))
 save(O/'legacy72_provenance_table.json',provenance);table(O/'legacy72_provenance_table.csv',provenance);save(O/'legacy72_manifest.json',manifest);jsonl(O/'legacy72.jsonl',rows);report('legacy72',manifest,rows)
if __name__=='__main__':run()
