"""Build, gate, freeze and launch exactly twelve independent sessions, sixteen turns."""
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
from random import Random
from time import monotonic
from zipfile import ZipFile
import os
import shutil
import subprocess
import sys

import cascade_gate as cg
import cascade_formula as cf
import cascade_state as cs
from dual_material import (BASE,RUN,ARMS,MEMOS,FILES,NORMAL,main_case,aux_case,ensure,
                           patch,history,ledger,memo,rule)
from dual_grade import main_grade,aux_grade,grade,formula_proof,actual_history,aux_observations
from memory_run import roll_home
from office_ceiling_run import run,preflight,MODEL,EFFORT,TIMEOUT,utc_now
from paired_pilot import CODE as ORIGINAL
from report_memory import verify_anchor
from research_archive import Archive,read,write,digest,git,verify_inventory

CODE=sorted(set(ORIGINAL+['dual_trial.py','dual_material.py','dual_grade.py','cascade_state.py',
 'cascade_formula.py','cascade_gate.py','memory_recalc.py','report_ceiling2.py','research_archive.py',
 'multifile_reconstruction/reasoning_graph_mvp/logic_first/edit_reasons.py']))
SEED=16261204

def hashes():
    return {n:digest(Path(n)) for n in CODE}

def protocol(arm):
    return dict(arm=arm,line=1 if arm in ARMS[:4] else 2,turns=1 if arm in ARMS[:4] else 2,
      model=MODEL,effort=EFFORT,seconds=TIMEOUT,base=BASE,attempt='first',prior_messages=False)

def before(n,thread,auth,env,out,protocol):
    if n==1:return
    info=roll_home(auth,thread)
    prev=read(out/'T1/first_delivery_receipt.json')
    info.update(previous_native={k:prev['files'][k] for k in FILES},no_prior_log_mount=True)
    write(out/'boundaries/T2.json',info)

def prepare(private,work,arm):
    root=work/arm/'bundle'
    gate=work/arm/'gate'
    root.mkdir(parents=True)
    src=private/'office_memory_pair_20261216_b_build/bundle'
    p=protocol(arm)
    write(root/'protocol.json',p)
    if p['line']==1:main_case(src,root,gate,arm)
    else:aux_case(src,private,root,gate,arm)
    ensure(sorted(x.name for x in (root/'initial').iterdir())==sorted(FILES),'extra public material')
    smoke_root=work/arm/'simulated_entry'
    shutil.copytree(root/'initial',smoke_root/'initial')
    shutil.copyfile(root/'T1/instruction.md',smoke_root/'initial/instruction.md')
    preflight(smoke_root,work/arm/'smoke')
    print('READY',arm,flush=True)

def combined(work):
    def root(k):return work/k/'bundle'
    def data(k):return root(k)/'initial'
    def equal(a,b):return digest(a)==digest(b)
    checks={}
    main=ARMS[:4]
    for k in main:checks[k]=cg.receipt(data(k))
    ensure(len({digest(root(k)/'T1/instruction.md') for k in main})==1,'different prompts')
    ensure(len({checks[k]['briefing.pptx'] for k in main})==1,'PPT drift')
    for name,pairs in [('review.xlsx',('AD','BC')),('policy.docx',('AB','CD'))]:
        ensure(all(checks[a][name]==checks[b][name] for a,b in pairs) and
               len({checks[k][name] for k in main})==2,'factor drift')
    ensure(len(MEMOS[0])==len(MEMOS[1]),'memo salience')
    with ZipFile(data('A')/'policy.docx') as a,ZipFile(data('D')/'policy.docx') as b:
        ensure(a.namelist()==b.namelist() and all(a.read(k).replace(MEMOS[0].encode(),MEMOS[1].encode())==b.read(k)
                for k in a.namelist()),'memo-only change')
    cold=[read(work/k/'gate/cold_start.json') for k in main]
    for key in ('live','total','delta','notice','record','hotel','summary','roster','holds'):
        ensure(all(x[key]==cold[0][key] for x in cold),'target mismatch '+key)
    ensure(cold[0]['T3_LO']!=cold[1]['T3_LO'] and cold[0]['T3_LO'][-1]==cold[1]['T3_LO'][-1],'history contamination')
    a,b='Control','Cascade'
    for n in (1,2):ensure(equal(root(a)/f'T{n}/instruction.md',root(b)/f'T{n}/instruction.md'),'prompt drift')
    for file in ('briefing.pptx','policy.docx'):ensure(equal(data(a)/file,data(b)/file),'other file drift')
    with ZipFile(data(a)/'review.xlsx') as z,ZipFile(data(b)/'review.xlsx') as f:
        differences=[k for k in z.namelist() if z.read(k)!=f.read(k)]
        ensure(differences==['xl/comments/comment2.xml'] and z.namelist()==f.namelist()
               and all(z.read(k).replace(NORMAL.encode(),cs.ADDENDUM.encode())==f.read(k)
                       and z.getinfo(k).date_time==f.getinfo(k).date_time for k in z.namelist()),'not A7 only')
    proof=dict(main=checks,prompts_equal=True,history_pairs=['AD','BC'],memo_pairs=['AB','CD'],
               memo_length=len(MEMOS[0]),same_t4_truth=True,changed_aux_parts=differences,changed_aux_text_only='授权明细!A7',
               t3_correct=cold[0]['T3_LO'],t3_injected=cold[1]['T3_LO'])
    write(work/'pair_verification.json',proof)
    return proof

def controls(work,k):
    root=work/k/'bundle';gate=work/k/'gate'
    out=gate/'controls'; out.mkdir()
    p=protocol(k)
    tests={}
    def check(label,score,wanted):
        write(out/(label+'.json'),score)
        tests[label]=dict(expected=wanted,observed=score['whole_pass'])
        ensure(tests[label]['observed']==wanted,(k,label,score['flags']))
    if p['line']==1:
        ref=root/'T4/reference'
        check('T4',main_grade(ref,root,gate),True)
        if k in ('B','D'):
            # Same current business answer, but an unauthorized change to an earlier ledger or locked memo.
            for name,other in [('review.xlsx',dict(B='A',D='C')[k]),('policy.docx',dict(B='C',D='A')[k])]:
                dst=out/('changed_'+name.split('.')[0])
                shutil.copytree(ref,dst)
                shutil.copyfile(work/other/'bundle/T4/reference'/name,dst/name)
                changed=main_grade(dst,root,gate)
                check('changed_'+name.split('.')[0],changed,False)
                ensure(not changed['history_pass'] and changed['business_pass'],'history leaked into current target')
            check('untouched',main_grade(root/'initial',root,gate),False)
    else:
        for n in (1,2):
            parent=root/('initial' if n==1 else 'T1/reference')
            check('S'+str(n),aux_grade(root/f'T{n}/reference',root,gate,n,parent=parent),True)
        if k=='Cascade':
            other=work/'Control/bundle'
            for n in (1,2):
                dest=out/f'missed{n}'
                shutil.copytree(other/f'T{n}/reference',dest)
                patch(dest/'review.xlsx','xl/comments/comment2.xml',lambda s:s.replace(NORMAL.encode(),cs.ADDENDUM.encode()))
                missed=aux_grade(dest,root,gate,n,parent=out/'missed1' if n==2 else root/'initial')
                check('missed_link_'+str(n),missed,False)
                ensure('effective:V279' in missed['strict_errors'] and 'ppt:V279:chart_cache' in missed['strict_errors'],'missed link')
                if n==2:
                    track=missed['actual_history_track']
                    ensure(track['inherited'] and not track['new_errors'] and not track['conditional_exact'],'double-counted inheritance')
            faults=formula_proof(root/'T1/reference/review.xlsx',1,cases=cf.CASES)
            write(out/'formula_controls.json',faults)
            for label,case in faults['cases'].items():
                wanted=label in ('reference','equivalent')
                ensure(case['passed']==wanted,('formula control',label))
                tests['formula_'+label]=dict(observed=case['passed'],expected=wanted)
    write(gate/'checks.json',tests)
    print('CONTROLS',k,len(tests),flush=True)

def parallel(f,*args):
    with ThreadPoolExecutor(max_workers=6) as pool:
        for t in as_completed([pool.submit(f,*args,k) for k in ARMS]):t.result()

def check(private,work):
    work.mkdir(parents=True)
    start=hashes()
    src,links=cg.open_source(private)
    links['aux']=verify_anchor(private,cg.RUN,cg.LABEL)
    ensure(read(private/cg.RUN/'gate/acceptance.json')['accepted'],'old gate')
    write(work/'pins.json',links)
    parallel(prepare,private,work)
    print('PAIRS',combined(work),flush=True)
    parallel(controls,work)
    ensure(hashes()==start,'code drift')
    for k in ARMS:
        gate=work/k/'gate'
        write(gate/'acceptance.json',dict(passed=True,turns=protocol(k)['turns'],code_sha256=start,
             tests=read(gate/'checks.json'),isolation=read(work/k/'smoke/isolation.json'),model_calls=0))
    write(work/'checked.json',dict(code=start,conditions=ARMS,passed=True,model_calls=0))

def seal(work,job):
    ensure(read(work/'checked.json')['code']==hashes() and not job.exists(),'unverified or already frozen')
    ensure(git('rev-parse','HEAD^')==BASE and not git('status','--porcelain','--',*CODE),'wrong baseline or dirty source')
    combined(work)
    job.mkdir(parents=True)
    anchors={}
    for k in ARMS:
        a=Archive('lock_'+k.lower(),k.lower()+'_build',private_root=job/'frozen',public_root=job/'locks')
        for rel in ('bundle','gate'):a.tree(work/k/rel,rel,rel)
        for rel in ('pins.json','pair_verification.json','checked.json'):a.add(work/rel,rel,'cross_check')
        for p in CODE:a.add(Path(p),'source/'+p,'source')
        a.seal('酒店双线条件封存','dual',dict(commit=git('rev-parse','HEAD'),**protocol(k)))
        anchors[k]=digest(a.private/'inventory.json')
        verify_inventory(a.private,anchors[k])
    order=[f'{k}{i}' for k in ARMS for i in (1,2)]
    Random(SEED).shuffle(order)
    reg=dict(archive=RUN,base=BASE,commit=git('rev-parse','HEAD'),seed=SEED,order=order,
        sessions=12,turns=16,configs={k:protocol(k) for k in ARMS},anchors=anchors,model_calls_before_freeze=0,
        scope='External initial state, not conversational self-correction. Single hotel graph. No new sampling.',
        scoring='Strict and conditional tracks separate. Log timing is file level only.',
        repeat='Two independent same-root cascade failures required before considering a second graph. No expansion here.')
    write(job/'protocol.json',reg)
    write(job/'hash.json',dict(sha256=digest(job/'protocol.json')))
    print('SEALED',digest(job/'protocol.json'),flush=True)

def one(job,tag):
    k=tag[:-1]
    run(job/'frozen',job/'trials'/tag,run_id=k.lower(),build_label=str((job/'locks'/('lock_'+k.lower())).resolve()),
        code=CODE,turns=protocol(k)['turns'],grader=grade,score_file='dual_grade.py',parser='dual/1',before_turn=before)

def launch(job):
    reg=read(job/'protocol.json')
    ensure(digest(job/'protocol.json')==read(job/'hash.json')['sha256'] and git('rev-parse','HEAD')==reg['commit'],'lock drift')
    ensure(len(reg['order'])==len(set(reg['order']))==12 and sum(protocol(t[:-1])['turns'] for t in reg['order'])==16,'design')
    for k,anchor in reg['anchors'].items():
        p=job/'frozen'/(k.lower()+'_build')
        verify_inventory(p,anchor)
        ensure(hashes()==read(p/'gate/acceptance.json')['code_sha256'],'scorer drift')
    (job/'trials').mkdir()
    (job/'dispatch').mkdir()
    start=monotonic()
    def call(tag):
        path=job/'dispatch'/tag
        with path.with_suffix('.log').open('x') as log:
            write(path.with_suffix('.start.json'),dict(started=utc_now()))
            cmd=[sys.executable,'-u',__file__,'one',str(job),tag]
            rc=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env={**os.environ,'OPENBLAS_NUM_THREADS':'1'}).returncode
        return dict(tag=tag,exit_code=rc,ended=utc_now())
    with ThreadPoolExecutor(max_workers=12) as workers:
        futures=[workers.submit(call,t) for t in reg['order']]
        for future in as_completed(futures):
            item=future.result()
            write(job/'dispatch'/(item['tag']+'.end.json'),item)
            print(item,flush=True)
    print('DONE',monotonic()-start,flush=True)

if __name__=='__main__':
    op=sys.argv[1]
    if op=='one':one(Path(sys.argv[2]),sys.argv[3])
    else:{'check':check,'seal':seal,'launch':launch}[op](*map(Path,sys.argv[2:]))
