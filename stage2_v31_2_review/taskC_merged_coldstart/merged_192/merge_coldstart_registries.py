from seal_priority import reconcile,IDS,MAN,GROUPS
from pathlib import Path
import csv,json,zipfile,io,hashlib,re,collections
D=Path(__file__).resolve().parent
A=D.parent/'v30_taskC_coldstart_asset_registry'
B=D.parent/'v31_coldstart_compliance_and_dedupe'
Z=D.parents[2]/'ICML_V3_审计与冷启动台账.zip'
def inputs():
    g,h=([json.loads(l) for l in (A/(n+'.jsonl')).read_text().splitlines()] for n in ('source_registry','historical_exclusions'))
    t=json.loads((B/'coldstart_compliance_dedupe.json').read_text())
    p=list(csv.DictReader((B/'coldstart_independent_pool.csv').read_text().splitlines()))
    with zipfile.ZipFile(Z) as z:
        files={n:z.read('C/'+n) for n in ('cold_sources.csv','crosswalk.csv','rights_evidence.csv','SHA256.txt','summary.json')}
    c,x,r=(list(csv.DictReader(io.StringIO(files[n+'.csv'].decode('utf-8-sig')))) for n in ('cold_sources','crosswalk','rights_evidence'))
    return g,h,t,p,c,x,r,json.loads(files['summary.json']),files

S=['stratum_1_issuer_official','stratum_2_regulator_official','stratum_3_third_party_open_license','stratum_4_third_party_link_only']
def norm(v):
    return re.sub(r'[^a-z0-9]','',v.casefold().removeprefix('company:'))

def prepare():
    g,h,t,p,c,x,r,s,f=inputs()
    assert len(h)==287 and len(g)==43 and len(c)==s['total']==149
    assert {line.split()[1].split('.')[0]:line.split()[0] for line in f['SHA256.txt'].decode().splitlines()}=={a['id']:a['sha256'] for a in c}
    aliases={}
    for e in x:
        if 'company' in e['match']:
            aliases[norm(e['our_name'])]=norm(e['gemini_name'])
    evidence=collections.defaultdict(list)
    for e in r:evidence[e['id']].append(e)
    track={i:k['representative'] for k in t['duplicate_clusters'] for i in k['members']}
    assert set(track)==set('src_'+j for j in '020 044 048 057 058'.split())
    local={a['asset_id'] for a in p}
    mapping=reconcile(c,x,f)
    sealed={v['id'] for v in json.loads(MAN.read_text()) if v['status']=='sealed'}
    assert sealed<=IDS
    rows=[]
    for a in g+c:
        here='source_id' in a
        i=a['source_id'] if here else a['id']
        pool='gemini_c' if here else 'gpt_c'
        company=a['company_or_org'] if here else a['company']
        lic=t['licenses'][i] if here else {}
        cat=lic['category'] if here else a['license_signal']
        spdx=(lic.get('spdx') or '') if here else (cat.split()[0] if cat.endswith(' repo_only') else '')
        layer={'issuer':0,'regulator':1}.get(a.get('category'),2 if spdx in ('MIT','Apache-2.0') else 3)
        flags=a.get('review_flags','')
        macro=any(a.get(k) for k in ('has_vba_or_extlink','has_external_link','has_macro')) or bool(re.search('external_link|VBA',flags+a.get('zip_check',''),re.I))
        author=a['template_cluster_hint'].removeprefix('github:') if here else (a['source'] if layer>=2 else '')
        style=a.get('style_crc_size','')
        if here and i in local:
            # Read only the existing local pool's central-directory metadata.
            with zipfile.ZipFile(A/'sealed_raw_workbooks'/a['filename']) as archive:
                info=archive.getinfo('xl/styles.xml')
                style=f'{info.CRC:08x}-{info.file_size}'
        link=mapping.get(i,{})
        rows.append(dict(merged_id=pool+':'+i,pool=pool,orig_id=i,source_stratum=S[layer],company_raw=company,
          company_norm=aliases.get(norm(company),norm(company)),sha256=a['sha256'].lower(),has_vba_or_extlink_flag=macro,
          history_collision_flag=False,license_spdx=spdx,license_category=cat,pii_risk=a.get('privacy_review') or a['privacy'],
          local_sealed_status='present_local_sealed' if here or i in sealed else 'remote_ledger_only',
          url=a['url'] if here else a['download'],pinned_ref_or_commit=a['source_version'] if here else a['version'],
          github_owner=author.casefold(),cluster=track.get(i,'') if here else a['intake_cluster'],track1_rep=i in local,
          review_flags=flags,history_contact=a.get('historical_contact',False),rights_url=a.get('rights_url',a.get('repository','')),
          evidence_count=len(evidence.get(i,[])),crosswalk='|'.join(e['ours']+'~'+e['gemini']+'='+e['match'] for e in x if i in (e['ours'],e['gemini'])),
          gpt_group=link.get('group',''),group_action=link.get('action',''),linked_local=link.get('linked',''),
          history_members=link.get('history',''),style_crc_size=style,release='NO'))
    pairs={(a['id'],b['source_id']) for a in c for b in g if a['sha256']==b['sha256']}
    assert pairs=={(e['ours'],e['gemini']) for e in x if 'SHA256' in e['match']} and len(pairs)==s['overlap_files']==3
    assert len(local)==39
    for k,v in s['by_type'].items():
        assert len({a['intake_cluster'] for a in c if a['category']==k and not a['review_flags']})==v['preliminary_groups']
    return rows,h,dict(sealed_gpt=len(sealed),group_csv_sha256=hashlib.sha256(GROUPS.read_bytes()).hexdigest(),overlap_pairs=sorted(pairs),gpt_reference=s['by_type'],rights_rows=len(r),rights_ids=len(evidence),
        input_sha256={**{k:hashlib.sha256(v).hexdigest() for k,v in f.items()},**{q.name:hashlib.sha256(q.read_bytes()).hexdigest() for q in
        [A/'source_registry.jsonl',A/'historical_exclusions.jsonl',B/'coldstart_compliance_dedupe.json',B/'coldstart_independent_pool.csv']}})

def priority(a):
    return (a['source_stratum'],not a['track1_rep'],a['pool'],a['orig_id'])

def merge(rows,h):
    hashes={a['sha256'].lower() for a in h if a['sha256']}
    names={norm(a['company']) for a in h if a['company']}
    owners={m[1].lower() for a in h if (m:=re.search(r'(?:github.com/|raw.githubusercontent.com/|repo:)([^/]+)/',str(a['source'])+' '+str(a['company']),re.I))}
    valid=[]
    for a in rows:
        reasons=[k for k,v in [('sha',a['sha256'] in hashes),('name',a['company_norm'] in names),('owner',a['github_owner'] in owners),
            ('upstream',a['history_contact'] or 'history_' in a['review_flags'])] if v]
        exclusions=['history_'+k for k in reasons]
        if a['has_vba_or_extlink_flag']:exclusions.append('macro_or_external')
        if a['license_category']=='use_limits_hold':exclusions.append('use_limits_hold')
        if a['group_action']=='同组历史风险暂缓':exclusions.append('group_history_risk_hold')
        if 'ticker_only' in a['review_flags']:exclusions.append('ticker_only')
        a.update(history_collision_flag=bool(reasons),exclude_reason='|'.join(exclusions),sha_rep='',family_id='',family_rep='',decision='excluded')
        if not exclusions:valid.append(a)
    parent={}
    def root(i):
        while parent[i]!=i:i=parent[i]
        return i
    seen={}
    def join(a,keys):
        i=a['merged_id']
        for key in keys:
            if key[1]:parent[root(i)]=root(seen.setdefault(key,i))
    for a in sorted(valid,key=priority):
        i=a['merged_id']
        parent[i]=i
        join(a,[('sha',a['sha256'])])
        a['sha_rep']=root(i)
    for a in valid:
        join(a,[('company',a['company_norm']),('owner',a['github_owner']),(a['pool'],a['cluster'])])
    groups=collections.defaultdict(list)
    for a in valid:groups[root(a['merged_id'])].append(a)
    families=[]
    for group in sorted(groups.values(),key=lambda v:priority(min(v,key=priority))):
        group.sort(key=priority)
        rep=group[0]
        for a in group:
            a.update(family_id='F%03d'%(len(families)+1),family_rep=rep['merged_id'],decision='representative' if a is rep else
                ('same_sha' if a['sha_rep']!=a['merged_id'] else 'same_family'))
        families.append(dict(rep,members='|'.join(a['merged_id'] for a in group),member_count=len(group),
            companies='|'.join(sorted({a['company_norm'] for a in group})),strata='|'.join(sorted({a['source_stratum'] for a in group}))))
    return families

def save(name,records):
    with (D/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)
def dump(name,data):
    (D/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
def main():
    rows,h,s=prepare()
    local=merge([a.copy() for a in rows if a['pool']=='gemini_c'],h)
    assert {a['orig_id'] for a in local}=={a['orig_id'] for a in rows if a['track1_rep']}
    families=merge(rows,h)
    valid=[a for a in rows if not a['exclude_reason']]
    def count(v):return [sum(a['source_stratum']==layer for a in v) for layer in S]
    s.update(raw=len(rows),history_rows=len(h),history_unique_sha=len({a['sha256'] for a in h if a['sha256']}),
      history_hits=sum(a['history_collision_flag'] for a in rows),macro_external=sum(a['has_vba_or_extlink_flag'] for a in rows),
      excluded=len(rows)-len(valid),eligible=len(valid),unique_sha=len({a['sha256'] for a in valid}),A_local=len(local),
      A_ids=sorted(a['orig_id'] for a in local),B_potential=len(families),released=0,
      strata={k:dict(zip(['raw','eligible','A','B'],v)) for k,v in zip(S,zip(*map(count,[rows,valid,local,families])))})
    checks=[]
    for group in sorted({v['gpt_group'] for v in rows if v['gpt_group']}):
        items=[v for v in rows if v['gpt_group']==group]
        first=items[0]
        record=dict(group=group,action=first['group_action'],ids='|'.join(v['orig_id'] for v in items),
            linked_43=first['linked_local'],historical=first['history_members'],family=first['family_id'],hold=first['exclude_reason'])
        for key in ('company_norm','github_owner','style_crc_size','sha256'):
            record[key+'_hits']='|'.join(a['orig_id']+'='+b['orig_id'] for a in items for b in local if a[key] and a[key]==b[key])
        checks.append(record)
    priority_rows=[v for v in rows if v['orig_id'] in IDS]
    assert all(v['style_crc_size'] for v in local+priority_rows)
    assert not any(v[k] for v in checks if v['action']=='优先核权' for k in v if k.endswith('_hits'))
    combined=merge([v.copy() for v in rows if v['pool']=='gemini_c' or v['orig_id'] in IDS],h)
    s.update(local_plus_priority=len(combined),priority_groups=22,priority_files=27,group_history_risk_hold=['C016'],
        group_actions=dict(collections.Counter(v['action'] for v in checks)),local_plus_priority_by_layer=dict(zip(S,count(combined))))
    save('group_reconciliation_32.csv',checks)
    save('merged_coldstart_all_192.csv',rows)
    save('merged_independent_families.csv',families)
    dump('merged_coldstart_summary.json',s)
    print({k:v for k,v in s.items() if k not in ['A_ids','gpt_reference','input_sha256']})
if __name__=='__main__':main()
