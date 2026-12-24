"""Offline one-target-per-family C/K/U/H paired report. No external calls.
Usage: python main24n.py manifest.json rows.jsonl [--score FIELD]
manifest.json is a locked pre-dispatch list of one row per slot (8 per
family per system), with the fields in FIELDS below. Use merged family IDs.
Rows are the same slots with grading records. An absent record is not an
unsuccessful answer. Mark adjudication explicitly for missing evidence.
"""
import json, sys, re, itertools, argparse, statistics, hashlib
from pathlib import Path
from collections import Counter
FIELDS='system family source arm input_sha prompt_sha'.split()
DEFAULT_SCORE='tol_1e-10_StaticStrict+R_CF'
def read(p):
    p=Path(p)
    if p.suffix=='.jsonl':return [json.loads(line) for line in p.read_text().splitlines() if line.strip()]
    return json.loads(p.read_bytes())
def need(x,msg):
    if not x: raise ValueError(msg)
def sha(s):return isinstance(s,str) and bool(re.fullmatch('[0-9a-f]{64}',s))
def key(r):return tuple(r[k] for k in FIELDS[:4])
def single(rs):
    a={}
    for r in rs:
        need(all(isinstance(r[f],str) and r[f] for f in FIELDS),'bad manifest fields')
        need(sha(r['input_sha']) and sha(r['prompt_sha']),'bad hash')
        k=key(r);need(k not in a,'repeated arm or multiple targets '+str(k));a[k]=r
    return a
def check_manifest(manifest):
    grid=single(manifest)
    systems=sorted({k[0] for k in grid});families=sorted({k[1] for k in grid})
    need(len(systems)==3 and families,'expected 3 systems and >=1 families')
    need(set(grid)==set(itertools.product(systems,families,['B','Astar'],'CKUH')),'not 24N')
    for family,src in itertools.product(families,('B','Astar')):
        for prop in ['input_sha','prompt_sha']:
            values={}
            for a in 'CKUH':
                t={grid[s,family,src,a][prop] for s in systems}
                need(len(t)==1,'dispatch mismatch across systems');values[a]=t.pop()
            if prop=='input_sha':need(values['K']==values['U'] and len(set(values.values()))==3,'expected K=U and separate C,H')
            else: need(values['U']==values['H'] and values['K']!=values['U'],'need U/H same prompt and location hint in K')
    return grid,systems,families
def summary(manifest,rows,score=DEFAULT_SCORE):
    grid,systems,fs=check_manifest(manifest)
    actual=single(rows)
    need(grid.keys()==actual.keys(),'missing or extra rows')
    labels={};missing=Counter();seen=set()
    for k,r in actual.items():
        t=grid[k]
        need(all(r[f]==t[f] for f in FIELDS),'input drift')
        for f in ('target_id','pair_id','frozen_version','seed','slot','actual_model'):
            if f in t:need(f in r and r[f]==t[f],'manifest mismatch '+f)
        if r.get('slot') is not None:
            uid=r['system'],r['slot']; need(uid not in seen,'duplicate slot');seen.add(uid)
        status=r.get('adjudication','scored')
        need(status in ('scored','pending','infra','timeout_no_delivery','no_delivery'),'adjudication unrecognized')
        if status in ('infra','pending'):
            labels[k]=None;continue
        if status in ('timeout_no_delivery','no_delivery'):
            need(r.get(score,False) is False and not (sha(r.get('output_sha')) and sha(r.get('decision_sha'))),'check claimed no delivery')
            labels[k]=0;missing[k[0]]+=1;continue
        need(type(r[score]) is bool,'score is not a Boolean')
        if score==DEFAULT_SCORE:
            need(r.get('primary_status') in ('passed','failed_static','failed_response') and (r['primary_status']=='passed')==r[score],'status conflict')
        if not (sha(r.get('output_sha')) and sha(r.get('decision_sha'))):
            need(not r[score],'pass without delivery');missing[k[0]]+=1
        labels[k]=int(r[score])
    def metric(rows):
        usable=[x for x in rows if x is not None]
        return dict(total=len(rows),evaluable=len(usable),sum=sum(usable),estimate=statistics.mean(usable) if usable else None)
    def sub(a,b):
        return None if a is None or b is None else a-b
    result={'families':len(fs),'slots':len(actual),'score':score,'systems':{}}
    for s in systems:
        yy=lambda f,t,a:labels[s,f,t,a]
        by={}
        for v in ('B','Astar'):
            out=by[v]={a:metric([yy(f,v,a) for f in fs]) for a in 'CKUH'}
            for a in 'CK':
                out[a+'_minus_U']=metric([sub(yy(f,v,a),yy(f,v,'U')) for f in fs])
            pairs=[(yy(f,v,'U'),yy(f,v,'H')) for f in fs]
            out['U_H_joint_counts']=dict(Counter('NA' if None in x else str(x[0])+str(x[1]) for x in pairs))
            out['PSR']=metric([None if None in x else x[0]*x[1] for x in pairs])
            out['PSR']['bounds_all']=[out['PSR']['sum']/len(fs),(out['PSR']['sum']+len(fs)-out['PSR']['evaluable'])/len(fs)]
        delta=lambda f,v:sub(yy(f,v,'K'),yy(f,v,'U'))
        result['systems'][s]=dict(total=metric([v for k,v in labels.items() if k[0]==s]),
           incomplete_artifacts=missing[s],versions=by,
           KminusU_layout_interaction=metric([sub(delta(f,'B'),delta(f,'Astar')) for f in fs]),
           paired_safe=metric([None if None in pair else pair[0]*pair[1] for pair in [(yy(f,v,'U'),yy(f,v,'H')) for f in fs for v in ('B','Astar')]]))
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('manifest');p.add_argument('answers',nargs='?');p.add_argument('--score',default=DEFAULT_SCORE);args=p.parse_args()
    m=read(args.manifest)
    if args.answers:out=summary(m,read(args.answers),args.score)
    else:_,s,f=check_manifest(m);out={'systems':s,'family_count':len(f),'slots':len(m)}
    out['manifest_sha256']=hashlib.sha256(Path(args.manifest).read_bytes()).hexdigest()
    print(json.dumps(out,indent=2,ensure_ascii=False))

