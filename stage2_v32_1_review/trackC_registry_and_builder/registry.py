from base import *
import requests,datetime,collections,re
A=next(D.glob('v31_cold*'));M=next(D.glob('v31_merged*'))
old={r['family_id']:r for r in rows(L/'coldstart_license_tiers.csv')}
merged={r['orig_id']:r for r in rows(M/'merged_coldstart_all_192.csv') if r['local_sealed_status']=='present_local_sealed'}
reps={r['asset_id']:r['registry_commit'] for r in rows(A/'coldstart_independent_pool.csv')}
groups={i:c['representative'] for c in load(A/'coldstart_compliance_dedupe.json')['duplicate_clusters'] for i in c['members']}
files={r['source_id']:(r['filename'],r['source_version'],r['sha256'],groups.get(r['source_id'],r['source_id'])) for r in rows(next(D.glob('v30_taskC*/source_registry.csv')))}
files.update({r['id']:(r['id']+'.xlsx',r['commit'],r['actual'],r['group']) for r in load(M/'sealed_gpt_22groups_manifest.json')})
hashes={Path(k).name:v for k,v in load(P/'before.json').items() if Path(k).parent.name.startswith('sealed_')}
rights=['internal_processing','external_model_input','derived_artifact_public','original_redistribution']
def query(repo,license=False):
 url='https://api.github.com/repos/'+repo+('/license' if license else '')
 d={'endpoint':url,'time':datetime.datetime.now(datetime.timezone.utc).isoformat()}
 try:
  r=requests.get(url,stream=True,headers={'Accept':'application/vnd.github+json','User-Agent':'RegistryMetadataAudit'},timeout=12,allow_redirects=False,auth=lambda x:x)
  d.update(status=r.status_code,headers={k:r.headers.get(k) for k in ['Date','X-RateLimit-Remaining','X-RateLimit-Reset','Retry-After','X-GitHub-Request-Id']})
  j=r.json() if (not license or r.status_code>=400) and 'json' in r.headers.get('Content-Type','') else {}
  msg=re.sub(r'\b(?:\d{1,3}\.){3}\d{1,3}\b','[redacted]',j.get('message','')[:180])
  d.update(message=msg,spdx=(j.get('license') or {}).get('spdx_id') or '',classification='license_http_ok' if license and r.status_code==200 else 'metadata_ok' if r.status_code==200 and j.get('full_name') else 'github_not_found' if r.status_code==404 and msg=='Not Found' else 'rate_limited' if r.status_code in [403,429] and ('rate limit' in msg.lower() or r.headers.get('X-RateLimit-Remaining')=='0') else 'other')
 except Exception as e:d.update(classification=type(e).__name__)
 finally:
  if "r" in locals():r.close()
 return d
q=load('github_metadata.json') if Path('github_metadata.json').exists() else {}
lic=load('license_headers.json') if Path('license_headers.json').exists() else {}
out=[]
for k,(file,commit,h,rep) in files.items():
 m=merged[k];prior=old.get(k,{})
 assert hashes[file]==h==m['sha256'] and commit==m['pinned_ref_or_commit'] and re.fullmatch('[0-9a-f]{40}',commit)
 if k in reps:assert reps[k]==commit
 repo='/'.join(m['url'].split('/')[3:5])
 assert re.fullmatch('[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+',repo)
 status=prior.get('github_license_http','')
 if (status in ['403','404'] or k in ('src_020','src_044','src_048','src_054','src_055')) and repo not in q:
  q[repo]=query(repo);dump('github_metadata.json',q);print(repo,q[repo]['classification'],flush=True)
 if repo in q and repo not in lic:
  lic[repo]=query(repo,True);dump('license_headers.json',lic)
 l=lic.get(repo,{})
 d=q.get(repo,{})
 out.append(dict(file_id=k,filename=file,family_id=rep,is_representative=int(k==rep),pool='39' if k.startswith('src') else '22',merged_family_id=m['family_id'],merged_rep=m['family_rep'],sha256=h,commit=commit,repo=repo,source_url=m['url'],previous_license_http=status,license_http=l.get("status",""),license_result=l.get("classification","historical_only"),repo_http=d.get('status',''),repo_result=d.get('classification','historical_only'),repo_spdx=d.get('spdx',''),historical_spdx=m['license_spdx'],license_basis=m['license_category']+' | no verified workbook-specific grant or privacy clearance',**dict.fromkeys(rights,'sealed_pending')))
assert len(out)==70 and {r['family_id'] for r in out if r['pool']=='39'}==set(reps)
write('reconciled_61_families_70_files.csv',out)
dump('reconciled_registry_summary.json',dict(files=len(out),representatives=sum(i['is_representative'] for i in out),pool_counts=collections.Counter(i['pool'] for i in out if i['is_representative']),distinct_merged_families=len(set(i['merged_family_id'] for i in out)),bridge='F061: src_019 via company C015 and src_026 via SHA C013 linked by remote C041. Keep together for conservative splits.',removed=sorted(set(old)-{i['family_id'] for i in out}),added=sorted({i['family_id'] for i in out}-set(old)),grants=dict.fromkeys(rights,0),license_checks=collections.Counter(x["classification"] for x in lic.values()),repo_checks=collections.Counter(x['classification'] for x in q.values()),note='Historical license endpoint errors cannot be inferred from current repository responses.'))
