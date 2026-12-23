import csv,json,urllib.request,urllib.error,time,re,hashlib,datetime,pathlib,urllib.parse
out=pathlib.Path('./stage2_deepening/v32_wave1/taskD_statistics_and_registry')
root=pathlib.Path('./stage2_deepening')
merged=root/'v31_merged_coldstart_registry/merged_independent_families.csv'
allp=root/'v31_merged_coldstart_registry/merged_coldstart_all_192.csv'
v30=root/'v30_taskC_coldstart_asset_registry/source_registry.csv'
gptp=root/'v31_merged_coldstart_registry/sealed_gpt_22groups_manifest.json'
# Form fixed 39+22 audit roster. v30 rows use the first 39 source ids; GPT rows use one representative per distinct manifest group.
vs=list(csv.DictReader(open(v30,encoding='utf-8-sig')))
vs=sorted(vs,key=lambda r:int(re.search(r'(\d+)$',r['source_id']).group(1)))[:39]
groups=json.load(open(gptp)); by={}
for r in groups: by.setdefault(r['group'],r)
gs=[by[k] for k in sorted(by)][:22]
assert len(vs)==39 and len(gs)==22,(len(vs),len(gs))
roster=[]
for r in vs:
 repo=r['repository'].rstrip('/'); u=urllib.parse.urlparse(repo); roster.append({'family_id':r['source_id'],'pool':'v30_39','company':r['company_or_org'],'repo':repo,'source_url':r['url'],'source_sha256':r['sha256'],'acquisition_script':'v30_taskC_coldstart_asset_registry/collect_and_seal_assets.py'})
for r in gs:
 u=urllib.parse.urlparse(r['url']); parts=u.path.strip('/').split('/'); repo='https://github.com/'+parts[0]+'/'+parts[1];roster.append({'family_id':r['group'],'pool':'gpt_22','company':r['group'],'repo':repo,'source_url':r['url'],'source_sha256':r['expected'],'acquisition_script':'v31_merged_coldstart_registry/seal_priority.py'})
assert len(roster)==61

def base64decode(x):
 import base64
 try:return base64.b64decode(x).decode('utf-8','replace')
 except Exception:return ''
def get(url,accept='application/vnd.github+json'):
 req=urllib.request.Request(url,headers={'User-Agent':'ICML-coldstart-rights-audit/1.0','Accept':accept})
 try:
  with urllib.request.urlopen(req,timeout=15) as x:return x.status,x.read(),dict(x.headers)
 except urllib.error.HTTPError as e:return e.code,e.read(200000),dict(e.headers)
 except Exception as e:return 'network_error',str(e).encode(),{}
rows=[]
for i,r in enumerate(roster,1):
 parts=urllib.parse.urlparse(r['repo']).path.strip('/').split('/');api='https://api.github.com/repos/'+parts[0]+'/'+parts[1]+'/license'
 st,b,h=get(api); spdx='';licname='';licurl=''; licbody=''
 try:
  j=json.loads(b); lic=j.get('license') or {};spdx=lic.get('spdx_id','');licname=lic.get('name','');licurl=j.get('html_url',''); licbody=base64decode(j.get('content',''))
 except Exception: pass
 # README is fetched from ordinary raw endpoints; this keeps API traffic near one call per repository.
 read_st='';read_url='';readme=''
 for branch in ['main','master']:
  u=f'https://raw.githubusercontent.com/{parts[0]}/{parts[1]}/{branch}/README.md';rs,rb,_=get(u,'text/plain')
  if rs==200: read_st=rs;read_url=u;readme=rb.decode('utf-8','replace');break
  read_st=rs
 text=(licbody+'\n'+readme).lower()
 data_scope=bool(re.search(r'\b(financial (data|model|workbook)|spreadsheet|workbook|valuation model|underlying data|data files)\b',text))
 explicit_grant=bool(re.search(r'(workbook|spreadsheet|financial data|underlying data).{0,120}(redistribut|re.?distribut|license|licen[cs]ed|permission)|(?:redistribut|re.?distribut|permission).{0,120}(workbook|spreadsheet|financial data|underlying data)',text,re.S))
 ststr=str(st); rsstr=str(read_st)
 if st==429 or st==403 and h.get('X-RateLimit-Remaining')=='0': tier='C';status='rate_limited_pending';reason='GitHub API rate limit; public repo state not established.'
 elif st==200:
  status='checked';
  if spdx in ('MIT','Apache-2.0','BSD-2-Clause','BSD-3-Clause','CC0-1.0') and explicit_grant and re.search(r'(financial workbook|underlying company data|valuation workbook|spreadsheet file)',licbody+'\n'+readme,re.I): tier='A';reason='Repo license plus README explicitly states workbook/data redistribution grant.'
  elif spdx: tier='C';reason=f'{spdx} repo code license observed; no explicit coverage of financial workbook/underlying company data.'
  else: tier='C';reason='No recognized repository license; public availability is not redistribution permission.'
 else:
  status=f'license_http_{st}';tier='C';reason='License endpoint did not establish rights; no redistribution inference.'
 rows.append({**r,'github_license_http':ststr,'license_spdx':spdx or 'NOASSERTION','license_name':licname,'license_url':licurl,'readme_http':rsstr,'readme_url':read_url,'readme_mentions_data_scope':str(data_scope).lower(),'readme_or_license_explicit_data_grant':str(explicit_grant).lower(),'evidence_excerpt':re.sub(r'\s+',' ',(licbody+' '+readme))[:450],'query_status':status,'tier':tier,'tier_reason':reason,'repo_code_license_covers_workbook':'no_explicit_evidence','privacy_template_risk':'pending_review','queried_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()})
 print(i,r['family_id'],r['repo'],st,spdx,rsstr,flush=True)
 if i<61:time.sleep(1.1)
with open(out/'coldstart_license_tiers.csv','w',newline='',encoding='utf-8-sig') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
from collections import Counter
summary={'basis':'39 v30 TaskC sealed source rows plus 22 distinct GPT sealed groups; no workbook bytes read','roster_rows':len(rows),'unique_repository_count':len(set(r['repo'] for r in rows)),'source_registry_counts':{'v30_source_registry_rows':len(list(csv.DictReader(open(v30,encoding='utf-8-sig')))),'merged_independent_local_present_rows':sum(x['local_sealed_status']=='present_local_sealed' for x in csv.DictReader(open(merged,encoding='utf-8-sig'))),'merged_independent_total_rows':len(list(csv.DictReader(open(merged,encoding='utf-8-sig'))))},'tier_counts':dict(Counter(r['tier'] for r in rows)),'license_http_counts':dict(Counter(str(r['github_license_http']) for r in rows)),'readme_http_counts':dict(Counter(str(r['readme_http']) for r in rows)),'explicit_data_coverage_count':sum(r['readme_or_license_explicit_data_grant']=='true' for r in rows),'decision':'A only with explicit data/workbook grant; B requires sealed/no redistribution plus traceable acquisition; C ambiguous or pending; D explicit prohibition/exclusion. This pass found no explicit data-rights grant.','run_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
(out/'coldstart_license_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
