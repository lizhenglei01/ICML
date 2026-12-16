"""Fail closed on protocol/argv/turn_context disagreement. Read-only with respect to the trial."""
from collections import Counter
from pathlib import Path
import time,sys,json,re,os
from research_archive import read,write,digest
from p04a_gate import PROBE
LOCK='29b02773be2749681f7d6a4fc5b3d2f6c00614eabc0084839d290405c764a698'

def require(cond,msg):
    if not cond:raise ValueError(msg)

def argument(argv):
    opts=[(i,s) for i,s in enumerate(argv) if 'model_reasoning_effort' in s]
    require(len(opts)==1,'missing or multiple effort arguments')
    i,raw=opts[0]
    require(i>0 and argv[i-1]=='-c' and re.fullmatch('model_reasoning_effort="(medium|low)"',raw),'invalid switch')
    return json.loads(raw.split('=',1)[1])

def triple(r,start,ctx,plan):
    tag=r['id'];eff=r['client_requested_effort'];args=start['cmd']
    actual=argument(args)
    require(all(start[k]==v for k,v in r.items()),tag+' launch record drift')
    require(eff==actual and args==plan['commands'][actual] and args[args.index('--model')+1]==plan['model'],tag+' client_args mismatch')
    out=dict(id=tag,batch=r['batch'],protocol_effort=eff,client_args=args,argv_effort=actual,turn_context=None,
        verdict='PENDING',server_effort_echo='unverifiable')
    if ctx is not None:
        seen=ctx['turn_context']
        require(ctx['client_requested_effort']==actual and seen and all(z['effort']==actual and z['model']==plan['model'] for z in seen),tag+' context mismatch')
        require(ctx['client_verified'] is True and ctx['fallback_warning'] is False,tag+' fallback or unresolved')
        out.update(turn_context=seen,fallback_warning=ctx['fallback_warning'],verdict='PASS',verified_client_effort=seen[0]['effort'])
    return out

def check(job,final=False):
    require(digest(job/'gate/effort_check.json')==PROBE and digest(job/'protocol.frozen.json')==LOCK,'freeze drift')
    p=read(job/'protocol.json');f=read(job/'protocol.frozen.json')
    times=p.pop('actual_start_times')
    require(p.pop('frozen_sha256')==LOCK and p==f,'frozen protocol changed')
    rows=[r for b in p['blocks'] for r in b]
    require(len(rows)==len(set(r['id'] for r in rows))==12 and len(p['blocks'])==3,'trial inventory')
    require(not set(times)-{r['id'] for r in rows},'unknown extra dispatch')
    status=[]
    for rec in rows:
        t=job/'trials'/rec['id'];loc=t/'started.json'
        if not loc.exists():continue
        started=read(loc)
        if rec['id'] in times:require(started['started']==times[rec['id']],'time drift')
        ctx=read(t/'effort.json') if (t/'effort.json').exists() else None
        x=triple(rec,started,ctx,f);x['start_time']=started['started']
        if ctx:x['evidence_sha256']={n:digest(t/n) for n in ('started.json','effort.json')}
        status.append(x)
    counted=[s for s in status if s['verdict']=='PASS']
    counts=Counter(s['verified_client_effort'] for s in counted)
    if final or len(counted)==12:
        require(set(q.name for q in (job/'trials').iterdir())=={r['id'] for r in rows},'trial count mismatch')
        require(counts=={'medium':6,'low':6} and len(times)==12,'expected six of each verified configuration')
        require(list(times[r['id']] for r in rows)==sorted(times.values()),'dispatch order')
        for n in (1,2,3):
            require(Counter(s['verified_client_effort'] for s in counted if s['batch']==n)=={'medium':2,'low':2},'block mismatch')
    return dict(frozen_protocol_sha256=LOCK,observed_starts=len(status),confirmed=len(counted),counts=dict(counts),
        merge_allowed=len(counted)==12 and not (job/'gate/RED.json').exists(),checks=status)

def checked(job,final=False):
    try:
        require(not (job/'gate/RED.json').exists(),'previous mismatch; blocked')
        return check(job,final)
    except Exception as exc:
        if not (job/'gate/RED.json').exists():write(job/'gate/RED.json',dict(severity='RED',merge_allowed=False,error=str(exc)))
        raise

if __name__=='__main__':
    job=Path(sys.argv[1]);last=None
    while True:
        try:report=checked(job)
        except Exception as exc:
            print('🔴 MERGE BLOCKED',exc,flush=True);raise
        state=report['observed_starts'],report['confirmed']
        if last!=state:
            print(*state,report['counts'],flush=True)
            write(job/'gate/three_way_check.json',report);last=state
        if report['merge_allowed']:break
        if '--watch' not in sys.argv:break
        time.sleep(1)
