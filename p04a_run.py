"""Fixed-arm randomized blocks. Each exec receives only its three files and original notice."""
import json,sys,os,subprocess,shutil,time,traceback,threading,re
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
from research_archive import read,write,digest,git,verify_inventory
from guidance_run import CODE as BASE_CODE
from guidance_material import ensure,FILES
from office_ceiling_run import probe,cli,backend,utc_now,MODEL,TIMEOUT,WriteMonitor,hashes,LOG
from p04a_gate import SOURCE,PROBE,TRIAL,ARMS,check_source
from p04a_grade import score,intent_sources,TRACKS,USAGE
SEED=202612161911
CODE=sorted(set(BASE_CODE+['p04a_grade.py','p04a_gate.py','p04a_run.py','repeat_evidence.py',
    'multifile_reconstruction/reasoning_graph_mvp/logic_first/hotel_agent.py']))
def code_lock():return {p:digest(Path(p)) for p in CODE}
def cmd(e):
    args=backend.model_command(MODEL,e)
    args.remove('--ephemeral')
    ensure(args==[s.replace('model_reasoning_effort="medium"',f'model_reasoning_effort="{e}"') for s in cli()],'changed client')
    return args
def groups():
    rng=Random(SEED)
    blocks=[]
    for n in range(1,4):
        arms=list(ARMS);rng.shuffle(arms)
        blocks.append([dict(id=f'{a}_{n}',arm=a,batch=n,bundle=a[0].lower()+'_build',
                 client_requested_effort='medium' if a.endswith('med') else 'low') for a in arms])
    return blocks
def seal(src,job):
    gate=job/'gate'
    check_source(src,gate)
    reg=gate/'regression_v1/regression.json'
    previous=read(reg)
    ensure(previous['passed'] and all(digest(Path(p))==h for p,h in previous['code'].items()),'invalid regression')
    ensure(git('rev-parse','HEAD^')==SOURCE and git('status','--porcelain','--',*CODE)=='','uncommitted or wrong source')
    ensure(not (job/'protocol.json').exists(),'existing freeze')
    b=groups()
    for k in ('b_build','c_build'):
        d=job/'frozen'/k
        d.mkdir(parents=True)
        origin=src/'frozen'/k/'bundle'
        for sub in ('T1','initial'):
            shutil.copytree(origin/sub,d/sub)
        shutil.copyfile(origin/'graph.json',d/'graph.json')
        for path in d.rglob('*'):
            if path.is_file():
                ensure(digest(path)==digest(origin/path.relative_to(d)),'copy mismatch')
                path.chmod(0o400)
    frozen={str(f.relative_to(job)):digest(f) for f in (job/'frozen').rglob('*') if f.is_file()}
    args={e:cmd(e) for e in ('medium','low')}
    lock=dict(run_id=TRIAL,source=SOURCE,code_commit=git('rev-parse','HEAD'),code_sha256=code_lock(),inputs=frozen,
        seed=SEED,blocks=b,frozen_at=utc_now(),model=MODEL,client_version=subprocess.check_output(['codex','--version'],text=True).strip(),
        timeout_seconds=TIMEOUT,commands=args,grouping_basis='client_requested_effort',server_effort_echo='unverifiable',
        approved_exception='Client setting, matching turn_context and no observed fallback warning. Original failed server verification retained.',
        evidence_sha256={'effort_check.json':PROBE,'regression_v1/regression.json':digest(reg)},
        scope='12 new sessions only. No prior scores, no independent API. One graph. B/C changes both carrier and placement.',
        timing='One randomized launch order per block, 4 concurrent workers, no overlapping batches. Only observed starts appended in protocol.json.',
        scoring=dict(tracks=TRACKS,aggregate=False,usage=USAGE,pass3='All three correct on that track. Missing means not estimable.',
           business='All non-releases in this particular graph are mandatory reports. Use filed exceptions and validated published count to identify selections. Map each ID to its two matching public receipt rates. Check ledger, result cells, status, IDs and hours.',
           sync='12 x 3 values by view and hotel ID plus Word exceptions against frozen truth.',
           structure='Read-only semantic structure, dependencies and offline LibreOffice actual plus two interventions.',
           journal='Six fields, changed files, log before first write for each file. No claim of per-cell timing.',
           intent='Explicit executed command output or edit log only. Unsupported intention is undetermined.',
           friction='All completed tool actions, nonzero command exits, observed damaged-native repair cycles, combination and flip code lines. Token fields only from turn.completed usage.'),
        diagnostics=['medium correct and low business errors: possible requested-effort distinction',
          'B_low correct and C_low errors: joint presentation and location effect',
          'low correct decisions but sync/structural loss: execution stability',
          'all pass: weak separation here; do not expand'])
    write(job/'protocol.frozen.json',lock)
    (job/'protocol.frozen.json').chmod(0o400)
    write(job/'protocol.json',{**lock,'frozen_sha256':digest(job/'protocol.frozen.json'),'actual_start_times':{}})
    print('SEALED',digest(job/'protocol.frozen.json'),[[r['id'] for r in block] for block in b],flush=True)

def check_lock(job,lock):
    ensure(lock['code_sha256']==code_lock() and lock['code_commit']==git('rev-parse','HEAD'),'source drift')
    ensure(all(digest(job/path)==h for path,h in lock['inputs'].items()),'asset drift')
    ensure(all(digest(job/'gate'/path)==h for path,h in lock['evidence_sha256'].items()),'gate drift')
    ensure(lock['blocks']==groups(),'order drift')

def context(home,t,eff):
    observed=[]
    for path in home.glob('sessions/**/*.jsonl'):
        for i,line in enumerate(path.read_text(errors='replace').splitlines(),1):
            try:ev=json.loads(line)
            except ValueError:continue
            if ev.get('type')=='turn_context':
                p=ev['payload']
                observed.append(dict(line=i,model=p.get('model'),effort=p.get('effort') or p.get('reasoning_effort')))
    text=(t/'stderr.log').read_text(errors='replace')
    for l in (t/'events.jsonl').read_text(errors='replace').splitlines():
        try:x=json.loads(l)
        except ValueError:continue
        if x.get('type') in ('error','warning','turn.failed','model.rerouted'):text+='\n'+l
    warn=bool(re.search(r'(?i)(fallback|falling back|not supported|unsupported|downgrad|rerout).{0,100}(effort|model)|(effort|model).{0,100}(fallback|falling back|not supported|unsupported|downgrad|rerout)',text))
    return dict(client_requested_effort=eff,turn_context=observed,fallback_warning=warn,
        client_verified=bool(observed) and all(o['effort']==eff and o['model']==MODEL for o in observed) and not warn,
        server_effort_echo='unverifiable',effort_verified='unverifiable')

def prepare(job,rec):
    t=job/'trials'/rec['id']
    t.mkdir(parents=True)
    root=job/'frozen'/rec['bundle']
    work=t/'submission';work.mkdir()
    for f in FILES:shutil.copyfile(root/'initial'/f,work/f)
    shutil.copyfile(root/'T1/instruction.md',work/'instruction.md')
    ensure(sorted(x.name for x in work.iterdir())==sorted((*FILES,'instruction.md')),'not public-only')
    return t,root,work

def worker(job,rec,ready,go,dispatched):
    t,root,work=prepare(job,rec)
    output=t/'completion';output.mkdir()
    env=backend.isolated_env()
    eff=rec['client_requested_effort'];args=cmd(eff)
    with TemporaryDirectory(dir='/dev/shm') as home:
        auth=Path(home)
        shutil.copyfile(Path(os.getenv('CODEX_HOME',Path.home()/'.codex'))/'auth.json',auth/'auth.json')
        (auth/'auth.json').chmod(0o600)
        mounts,proof=probe(env,t,auth,work,output)
        (t/'preflight.txt').write_text(proof)
        inputs={f.name:digest(f) for f in work.iterdir()}
        ensure(inputs=={**hashes(root/'initial'),'instruction.md':digest(root/'T1/instruction.md')},'input mismatch')
        trace=t/'events.jsonl'
        ready.wait(timeout=100)
        ensure(go.wait(timeout=120),'dispatch aborted')
        with trace.open('xb') as stdout,(t/'stderr.log').open('xb') as stderr,WriteMonitor(work) as monitor:
            began=utc_now();start=time.monotonic()
            p=subprocess.Popen(mounts+args,stdin=subprocess.PIPE,stdout=stdout,stderr=stderr,env=env)
            write(t/'started.json',dict(**rec,started=began,cmd=args,inputs=inputs,timeout=TIMEOUT))
            dispatched.set()
            try:
                p.communicate((root/'T1/instruction.md').read_bytes(),timeout=TIMEOUT);rc=p.returncode
            except subprocess.TimeoutExpired:
                p.kill();p.communicate();rc='timeout'
            end=utc_now();elapsed=time.monotonic()-start
        first=t/'first_delivery';first.mkdir()
        for f in (*FILES,LOG):
            src=work/f
            if src.is_file() and not src.is_symlink():
                shutil.copyfile(src,first/f);(first/f).chmod(0o400)
        config=context(auth,t,eff)
        write(t/'effort.json',config)
    info=backend.event_summary(trace)
    write(t/'execution.json',info)
    valid=rc==0 and len(info['thread_ids'])==1 and len(info['usage'])==1 and all((first/f).is_file() for f in FILES)
    receipt=dict(**rec,started=began,ended=end,seconds=round(elapsed,3),returncode=rc,submitted=valid,
        inputs=inputs,files=hashes(first),trace_sha256=digest(trace),usage=info['usage'],thread_ids=info['thread_ids'],
        client_verified=config['client_verified'],scorer_sha256=digest(Path('p04a_grade.py')))
    write(t/'first_delivery_receipt.json',receipt)
    write(t/'timing.json',monitor.summary())
    print('DELIVERED',rec['id'],valid,config['client_verified'],elapsed,flush=True)
    if valid:
        try:
            graded=score(first,root,monitor.summary())
            write(t/'layered_evaluation.json',graded)
            write(t/'recalculation.json',graded['native']['recalc'])
            write(t/'intent_sources.json',intent_sources(t))
            ensure(hashes(first)==receipt['files'],'changed first delivery')
            print('SCORED',rec['id'],graded['tracks'],flush=True)
        except Exception:
            (t/'scoring_exception.txt').write_text(traceback.format_exc())
            print('GRADING_EXCEPTION',rec['id'],flush=True)
    return receipt

def launch(src,job):
    check_source(src,job/'gate')
    lock=read(job/'protocol.frozen.json')
    observed=read(job/'protocol.json')
    ensure(observed=={**lock,'frozen_sha256':digest(job/'protocol.frozen.json'),'actual_start_times':{}},'non-fresh start')
    check_lock(job,lock)
    (job/'trials').mkdir()
    for block in lock['blocks']:
        check_lock(job,lock)
        ready=threading.Barrier(5)
        with ThreadPoolExecutor(max_workers=4) as pool:
            jobs=[]
            for row in block:
                go,started=threading.Event(),threading.Event()
                jobs.append((row,go,started,pool.submit(worker,job,row,ready,go,started)))
            ready.wait(timeout=100)
            for row,go,started,f in jobs:
                go.set()
                ensure(started.wait(timeout=15),'start aborted')
                when=read(job/'trials'/row['id']/'started.json')['started']
                observed['actual_start_times'][row['id']]=when
                write(job/'protocol.next',observed)
                (job/'protocol.next').replace(job/'protocol.json')
                print('START',row['id'],when,flush=True)
            receipts=[f.result() for *_,f in jobs]
        ensure(all(r['client_verified'] for r in receipts if r['submitted']),'unexpected effort drift')
    check_lock(job,lock)
    print('DONE',len(observed['actual_start_times']),flush=True)

if __name__=='__main__':
    {'seal':seal,'launch':launch}[sys.argv[1]](*map(Path,sys.argv[2:]))
