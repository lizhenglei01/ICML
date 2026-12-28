from pathlib import Path
import csv, hashlib, json, math, os
if not __debug__: raise SystemExit('Use Python without -O')
root=Path(__file__).resolve().parent
pkg=root/'AstraHigh12'
def read(p): return json.loads((root/p).read_bytes())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def residual():
    found=[]
    for proc in Path('PROC_ROOT').glob('[0-9]*'):
        if proc.name==str(os.getpid()): continue
        try:
            cmd=(proc/'cmdline').read_bytes().split(b'\0')
            if not cmd or not Path(os.fsdecode(cmd[0])).name.startswith(('python','soffice','oosplash')): continue
            if str(root) in os.readlink(proc/'cwd') or any(os.fsencode(root) in arg for arg in cmd):
                found.append(proc.name)
        except OSError: continue
    return found
def verify():
    lines=(pkg/'SHA256SUMS').read_text().splitlines()
    assert len(lines)==197
    for line in lines:
        digest,name=line.split('  ',1)
        assert sha(pkg/name)==digest,name
    h=read('run12/host.json')
    assert h==read('replay12/grading_host.json') and not h['lo_binary_match']
    assert 'No models dispatched.' in (root/'dispatch.log').read_text()
    assert (root/'offline.log').read_text().strip()=='PASS'
    probe=read('run12/probe.json')
    assert len(probe)==3 and probe[0]['events']==['denied'] and probe[0]['exit_code']!=0 and probe[0]['policy']=='DISABLED'
    for arm,p in zip(('T','TAB'),probe[1:]):
        assert p['arm']==arm and p['policy']=='ENABLED' and p['events']==['started','ok'] and p['exit_code']==0 and p['agreement_out_of_20']==20
    replay=read('replay12/summary.json')
    assert replay['original_answers_replay'] and replay['n']==12 and replay['all_equal'] is True
    rows=list(csv.DictReader((root/'replay12/scores.csv').open(encoding='utf-8-sig')))
    ids={x['case'] for x in read(pkg/'controller/before.json')['rows']}
    assert len(rows)==len(ids)==12 and {x['case'] for x in rows}==ids
    assert {x['name'] for x in read('run12/dispatch/queue.json')}==ids
    assert not (root/'run12/receipts').exists()
    diffs=[]
    for r in rows:
        c=r['case']
        d=root/'run12/exam'/c
        assert {i.name for i in d.iterdir()}=={'TASK.md','input.workbook','ACCESS.txt','recalc.py'}
        assert all(sha(i)==sha(pkg/'exam'/c/i.name) for i in d.iterdir())
        a=read(pkg/f'evidence/records/cases/{c}.json')
        b=read(f'replay12/working/lo12/details/{c}.json')
        assert sha(root/'replay12/exam'/c/'output.workbook')==a['output_sha256']==b['output_sha256']
        assert r['matches_old_scores']==r['matches_old_numbers']=='1'
        assert a['whole']['passed']==b['whole']['passed']==bool(int(r['whole']))
        for k in ('passed','passing_cells','target_edits','full_target_base','outside','extra_blocks'): assert a[k]==b[k],(c,k)
        assert len(a['scenarios'])==5 and a['scenarios'].keys()==b['scenarios'].keys()
        for k,v in a['scenarios'].items():
            old,new=v['got'],b['scenarios'][k]['got']
            assert len(old)==len(new)==5
            for i,(x,y) in enumerate(zip(old,new)):
                assert math.isclose(x,y,abs_tol=1e-6,rel_tol=1e-8),(c,k,i,x,y)
                diffs.append(abs(x-y))
    assert len(diffs)==300
    remaining=residual()
    assert not remaining,remaining
    return dict(model_calls=0,residual_processes=len(remaining),submissions=len(rows),comparisons=len(diffs),max_abs_delta=max(diffs),nonzero_deltas=sum(x!=0 for x in diffs),all_equal=replay['all_equal'],host=h,probe=probe,replay=replay)
if __name__=='__main__':
    summary=read('align_replay_summary.json')
    for k,v in verify().items(): assert summary[k]==v,k
    print('ALL PASS | 12 submissions | 300 comparisons | model_calls=0 | residual_processes=0')
