"""Tables are specific to the closed run. Refuse a nonempty emission set."""
from audit import *
def summary(rows):
 sub=[]
 for dom in domains+['总计']:
  xs=[r for r in rows if dom=='总计' or r['domain']==dom]
  n=len(xs)
  def sumcol(k):return sum(x[k] for x in xs)
  def books(k):return sum(bool(x[k]) for x in xs)
  app=sumcol('applicable')
  sub.append(dict(domain=dom,books=n,applicable=app,books_with_candidates=books('candidate_blocks'),candidate_blocks=sumcol('candidate_blocks'),gate_books=books('gated_blocks'),gated_blocks=sumcol('gated_blocks'),automatic_books=books('automatic'),automatic_packages=sumcol('automatic'),qualified_books=books('qualified'),qualified_packages=sumcol('qualified'),unified_default=sumcol('unified_default'),unified_counterfactual_v0=sumcol('unified_counterfactual_v0'),mixed_books=books('mixed_branch_ablation'),mixed_packages=sumcol('mixed_branch_ablation'),Tier_0=sumcol('Tier_0'),Tier_1=sumcol('Tier_1'),explicit_license_books=sumcol('explicit_license'),explicit_qualified_books=books('explicit_qualified'),explicit_qualified_packages=sumcol('explicit_qualified'),license_counts=dict(collections.Counter(x['license'] for x in xs)),coverage_all=books('qualified')/n,coverage_applicable=books('qualified')/app if app else 'NA'))
 return sub
def blind():
 pre=read(D/'precommit.json')
 rows=[]
 for x in pre['inputs']:
  p=D/'blind'/x['sha256']/'diagnostics.json';d=read(p)
  assert d['solved']==0 and not any(r.get('package') for r in d['blocks']) and list(p.parent.iterdir())==[p]
  assert x['license'] in ('MIT','Apache-2.0','BSD-3-Clause','NOASSERTION')
  rows.append(dict(id=x['id'],sha256=x['sha256'],domain=domains[x['domain']],license=x['license'],explicit_license=int(x['license']!='NOASSERTION'),sheets=d['sheets'],layout=d['layout_tier'],formulas=d['formulas'],manifest_formulas=x['formulas'],applicable=int(bool(d.get('eligible'))),guard_formulas=d['guard_formulas'],candidate_blocks=len(d['blocks']),gated_blocks=d['passed'],status=d['status'],block_reasons=d['reasons'],automatic=d['solved'],qualified=0,unified_default=0,unified_counterfactual_v0=0,mixed_branch_ablation=0,Tier_0=0,Tier_1=0,explicit_qualified=0,blank_row_formula_leak='NA',analogy_leak='NA',gold_stock_review='NA',v1_local_sign_violation='NA',v2_symptom_triggered='NA',V0_max_abs_diff='NA',V1_max_abs_diff='NA',V2_max_abs_diff='NA',V3_max_abs_diff='NA',v0_edited_drivers_count='NA',v0_max_rel_shift='NA',diagnostics_sha256=sha(p)))
 return rows
def master(rows):
 out=[]
 def add(source,stage,version,total,run,app,ab,ap,qb,qp,ref,note,mb='NA',mp='NA',unit='workbooks',tasks='NA',files=None,app_rule='engine_eligible'):
  out.append(dict(source=source,stage=stage,engine=version,full_denominator=total,unit=unit,source_tasks=tasks,source_files=files or total,executed_books=run,applicable=app,applicable_rule=app_rule,automatic_books=ab,automatic_packages=ap,qualified_books=qb,qualified_packages=qp,mixed_books=mb,mixed_packages=mp,full_coverage=round(qb/total,8),applicable_coverage=round(qb/app,8) if type(app)==int and app else 'NA',evidence=ref,scope=note))
 def prior(n):return next(D.parent.glob('p'+str(n)+'_*'))
 parts=[]
 for n,key in [(181,'holdout'),(182,'holdout_25_v2'),(186,'holdout_28')]:
  h=read(prior(n)/f'p{n}_results.json')[key]
  ok=read(prior(n)/'qualified_packages.json')[key]['accepted'] if n!=181 else []
  parts.append([h['workbooks'],h['solved_workbooks'],h['solved'],len({x['id'] for x in ok}),len(ok)])
 n,ab,ap,qb,qp=map(sum,zip(*parts))
 add('MIT-78','early_blind','v1/v2/v3',n,n,'NA',ab,ap,qb,qp,'P181+P182+P186','首次切片 25/25/28 簿，分别保留 0/2/4 包，门禁版本不同',app_rule='incomparable')
 for n,source,ver in [(191,'External-80','v4'),(198,'SB2V','v4.1')]:
  xs=list(csv.DictReader(next(prior(n).glob('*holdout_ledger.csv')).open()))
  def counts(k):return [sum(int(x[k])>0 for x in xs),sum(int(x[k]) for x in xs)]
  add(source,'historical_blind',ver,len(xs),len(xs) if n==191 else sum(int(x['multisheet']) for x in xs),counts('eligible')[1],*counts('auto'),*counts('accepted'),'P'+str(n),'外部历史口径，19 簿曾见于 P76' if n==191 else '官方答案簿，39 份多表执行',tasks=247 if n==198 else 'NA')
 for x in csv.DictReader((prior(210)/'per_source_funnel.csv').open()):
  if x['source'] in ('EUSES','Enron'):
   add(x['source'],'historical_scan','v6',int(x['total']),int(x['multi_scanned']),int(x['multi50_eligible']),0,int(x['multi_auto']),0,int(x['multi_accepted']),'P210','去重后多表实扫，单表仅静态检查',app_rule='multi50_screen')
 w=read(prior(211)/'wtm_full_inventory.json')['summary']['both']
 assert not read(prior(211)/'qualified_packages.json')['auto_packages']
 add('WTM-full','historical_scan','v6',w['total']['files'],w['selected']['files'],w['selected']['strata']['multi'],0,0,0,0,'P211','2977 题对应 5954 文件，2114 独立 SHA，排重后 44 份提交，21 份单表被入口拒绝，任务覆盖 0/2977',unit='file_positions',tasks=w['total']['tasks'],app_rule='multi50_screen')
 q=read(P/'qualified_packages.json')
 clean=read(D/(name+'.json'))['clean_ids']
 for pool,label,total in [('External','External-80',80),('SB2V','SB2V',111),('Enron','Enron',320),('P214','P214-41',41)]:
  xs=[x for x in read(P/'precommit.json')['inputs'] if x['pool']==pool]
  app=sum(bool(read(P/'full/v10'/x['sha256']/'diagnostics.json').get('eligible')) for x in xs)
  def count(key):
   ps=[x for x in q[key] if x['version']=='v10' and x['pool']==pool and (key!='packages' or ident(x) in clean)]
   return len(set(x['id'] for x in ps)),len(ps)
  add(label,'development','v10',total,len(xs),app,*count('review'),*count('packages'),'P225+P230','仅开发子集执行，全池分母为已证实覆盖，未执行部分未知。主包通过空白审计，混合另列',*count('ablation'),tasks=247 if pool=='SB2V' else 'NA')
 s=summary(rows)[-1]
 add('P217-46','final_blind','v10',len(rows),len(rows),s['applicable'],s['automatic_books'],s['automatic_packages'],s['qualified_books'],s['qualified_packages'],'P230','预注册，整池单次，无补跑',s['mixed_books'],s['mixed_packages'])
 return out
def outputs():
 rows=blind()
 assert len(rows)==46 and sum(r['automatic'] for r in rows)==0
 links=dict(precommit_sha256=sha(D/'precommit.json'),engine_sha256=H,new_calls=0,books=len(rows),applicable=sum(r['applicable'] for r in rows),automatic_packages=0)
 q=dict(**links,review=[],packages=[],ablation=[],excluded=[],unified_default=[],unified_counterfactual_v0=[],mixed_branch_ablation=[],package_precision=None,review_status='not_applicable_no_emitted_packages')
 replay=dict(**links,libreoffice=read(D/'precommit.json')['libreoffice'],order=a.VERS[::-1],required_processes_per_package=2,packages=[],actual_replay_processes=0,completed_replays=0,semantic_reviews=0,reason='no_emitted_packages')
 return {'blind46_ledger.csv':rows,'blind46_domain_summary.csv':summary(rows),'table1_master_funnel.csv':master(rows)}, {'qualified_packages.json':q,'replay.json':replay}
if __name__=='__main__':
 tables,docs=outputs()
 for path,x in tables.items():(D/path).write_bytes(csv_bytes(x))
 for path,x in docs.items():save(D/path,x)
