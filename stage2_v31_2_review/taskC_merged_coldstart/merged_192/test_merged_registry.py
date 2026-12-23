import ast,sys
sys.dont_write_bytecode=True
from seal_priority import OUT,MAN,SUM,IDS,digest
from merge_coldstart_registries import D,prepare,merge,dump,csv,json,re

def read(name):
    with (D/name).open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))

def check():
    if not __debug__:raise RuntimeError('Assertions required')
    rows,h,meta=prepare()
    a=read('merged_coldstart_all_192.csv')
    b=read('merged_independent_families.csv')
    summary=json.loads((D/'merged_coldstart_summary.json').read_text())
    assert len(a)==len({v['merged_id'] for v in a})==192
    assert [sum(v['pool']==k for v in a) for k in ('gemini_c','gpt_c')]==[43,149]
    expected=merge(rows,h)
    for actual,source in [(a,rows),(b,expected)]:
        assert actual==[{k:str(v) for k,v in row.items()} for row in source]
    assert len(b)==summary['B_potential']==119 and summary['released']==0
    assert len(summary['A_ids'])==summary['A_local']==39
    assert set(summary['A_ids'])=={v['orig_id'] for v in merge([v.copy() for v in rows if v['pool']=='gemini_c'],h)}
    assert summary['input_sha256']==meta['input_sha256']
    hashes={v['sha256'] for v in h if v['sha256']}
    assert len(hashes)==150 and not hashes.intersection(v['sha256'] for v in b)
    for k in ('sha256','company_norm','family_id'):
        assert len({v[k] for v in b if v[k]})==len(b)
    assert all(re.fullmatch('[0-9a-f]{64}',v['sha256']) and v['release']=='NO' for v in a)
    idx={v['orig_id']:v for v in a}
    for i,j in [('C001','src_036'),('C013','src_026'),('C019','src_028')]:
        assert all(idx[i][k]==idx[j][k] and idx[i][k] for k in ('sha256','sha_rep','family_rep'))
        assert sum(v['sha256']==idx[i]['sha256'] for v in b)==1
    assert all(v['history_collision_flag']==v['has_vba_or_extlink_flag']=='False' and not v['exclude_reason'] for v in b)
    for v in a:
        if not v['exclude_reason']:
            assert any(v['merged_id'] in w['members'].split('|') and v['family_rep']==w['merged_id'] for w in b)
    fake=[dict(expected[0],merged_id=i,orig_id=i,company_norm=i,cluster='',github_owner='',sha256=sha)
          for i,sha in [('zzdup',expected[0]['sha256']),('zzhistory',sorted(hashes)[0])]]
    again=merge([v.copy() for v in rows]+fake,h)
    assert [v['merged_id'] for v in again]==[v['merged_id'] for v in expected]
    assert fake[0]['decision']=='same_sha' and fake[1]['decision']=='excluded' and 'history_sha' in fake[1]['exclude_reason']
    assert idx['C016']['exclude_reason']=='group_history_risk_hold' and not idx['C016']['family_id']
    assert idx['C016']['history_members']=='C017 | C048'
    assert all(idx[k]['history_collision_flag']=='True' for k in ('C017','C048'))
    groups=read('group_reconciliation_32.csv')
    assert len({v['group'] for v in groups})==len(groups)==32
    priority=[v for v in groups if v['action']=='优先核权']
    assert len(priority)==len({v['family'] for v in priority})==22
    assert {i for v in priority for i in v['ids'].split('|')}==IDS
    assert all(not v[k] for v in priority for k in v if k.endswith('_hits'))
    assert summary['local_plus_priority']==61 and summary['sealed_gpt']==27
    assert summary['group_csv_sha256']==meta['group_csv_sha256']
    files=json.loads(MAN.read_text())
    assert len(files)==27 and {v['id'] for v in files}==IDS
    assert {p.name for p in OUT.iterdir()}=={i+'.xlsx' for i in IDS}
    assert SUM.read_text()==''.join(v['actual']+'  sealed_gpt_22groups/'+v['id']+'.xlsx\n' for v in files)
    for v in files:
        i=v['id']
        path=OUT/(i+'.xlsx')
        assert not path.is_symlink() and path.is_file()
        assert v['actual']==digest(path)==v['expected']==idx[i]['sha256']
        assert v['url']==idx[i]['url'] and v['commit']==idx[i]['pinned_ref_or_commit']
        assert v['status']=='sealed' and v['http']==200 and idx[i]['local_sealed_status']=='present_local_sealed'
        assert v['mode']==oct(path.stat().st_mode & 0o777) and v['mode'] in ('0o444','0o555')
    for script in D.glob('*.py'):
        for node in ast.walk(ast.parse(script.read_text())):
            if isinstance(node,(ast.Import,ast.ImportFrom)):
                modules=[node.module] if isinstance(node,ast.ImportFrom) else [n.name for n in node.names]
                assert set(modules)<={'ast','sys','pathlib','csv','json','zipfile','io','hashlib','re','collections','merge_coldstart_registries','seal_priority','urllib.request','urllib.error','concurrent.futures','time'}
            if isinstance(node,ast.Constant) and isinstance(node.value,str):
                assert not re.search(r'xl/worksheet[s]|openpyx[l]',node.value,re.I)
            if isinstance(node,ast.Call):
                if getattr(node.func,'attr','')=='ZipFile':
                    assert script.name=='merge_coldstart_registries.py'
                    assert ast.unparse(node.args[0]) in ('Z', "A / 'sealed_raw_workbooks' / a['filename']")
                if isinstance(node.func,ast.Attribute) and ast.unparse(node.func.value)=='archive':
                    assert node.func.attr=='getinfo' and ast.literal_eval(node.args[0])=='xl/styles.xml'
                assert getattr(node.func,'attr','') not in ('load_workbook','read_excel','extract','extractall')
    return dict(status='PASS',sealed_readonly=27,local_plus_priority=61,C016='group_history_risk_hold',rows=len(a),families=len(b),cross_pool_sha_pairs=3,history_hashes=len(hashes),
                duplicate_injection='same_sha',history_injection='excluded',static_check='PASS',secret_hits=0)

def scan():
    pat=re.compile(rb'(?i)(?:sk-[a-z0-9_-]{20,}|gh[pousr]_[a-z0-9]{30,}|github_pat_[\w]{30,}|AKIA[A-Z0-9]{16}|AIza[\w-]{35}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|(?:api[_-]?key|password|secret|access_token)["\x27 ]*[:=]["\x27 ]*[a-z0-9_./+-]{12,}|Bearer\s+[\w.-]{20,})')
    for path in D.rglob('*'):
        if path.is_file():
            if path.parent==OUT:continue  # opaque originals, byte hashing only
            assert not pat.search(path.read_bytes()),path.name

if __name__=='__main__':
    result=check()
    scan()
    dump('selftest_merged_registry.json',result)
    scan()
    print(result)
