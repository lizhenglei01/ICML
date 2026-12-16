"""Seal all quantitative evidence before one fresh Codex conversation resumed for seven more turns."""
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
import os,shutil,subprocess,sys,traceback
from office_selective_run import WriteMonitor,backend,MODEL,EFFORT,TIMEOUT,LOG
from chart_scope_factorial_run import utc_now
from multifile_reconstruction.reasoning_graph_mvp.logic_first.edit_reasons import check_edit_reasons
from office_ceiling_review import review,NATIVE_FILES,native
from office_ceiling_logic import RUN,ensure,sha,PARSER
from office_ceiling_gate import CODE
from research_archive import Archive,verify_inventory,digest,read,write,git


def hashes(path):
    return {name:digest(path/name) for name in (*NATIVE_FILES,LOG) if (path/name).is_file()}


def cli(thread=None):
    args=backend.model_command(MODEL,EFFORT)
    args.remove('--ephemeral')
    return args if not thread else args[:-1]+['resume',thread,'-']


def probe(env,session,home,work,output):
    binary=Path(shutil.which('codex')).resolve()
    mounts=backend.sandbox_arguments(work.resolve(),output.resolve(),home.resolve(),binary)
    proof=backend.isolated_check(mounts,env,Path.cwd(),session.resolve(),(*NATIVE_FILES,'instruction.md'))
    return mounts,proof


def preflight(root,out):
    out.mkdir(parents=True)
    with TemporaryDirectory(dir='/dev/shm') as tmp:
        work=out/'submission'
        shutil.copytree(root/'initial',work)
        output=out/'completion'
        output.mkdir()
        env=backend.isolated_env()
        mounts,proof=probe(env,out,Path(tmp),work,output)
        proc=subprocess.run(mounts+cli('00000000-0000-0000-0000-000000000000')[:-2]+['--help'],
                            env=env,capture_output=True,text=True,timeout=30)
        ensure(proc.returncode==0 and 'resume' in proc.stdout,'resume syntax')
        write(out/'isolation.json',dict(passed=True,preflight=proof,cli_resume_help=True,model_calls=0,
            model=MODEL,effort=EFFORT,version=subprocess.check_output(['codex','--version'],text=True).strip(),
            initial=cli(),resume=cli('same-thread-id'),max_seconds_per_turn=TIMEOUT))


def seal(source,gate,archive,smoke):
    ac=read(gate/'acceptance.json')
    ensure(ac['passed'] and ac['code_sha256']=={k:digest(Path(k)) for k in CODE},'unaccepted or changed')
    ensure(read(smoke/'isolation.json')['passed'],'isolation failed')
    ensure(not (archive/(RUN+'_build')/'inventory.json').exists(),'already frozen')
    a=Archive('office_ceiling_build',RUN+'_build',private_root=archive)
    a.tree(source,'bundle','preflight_material')
    a.tree(gate,'gate','acceptance')
    for log in source.parent.glob('*.log'):a.add(log,'attempts/'+log.name,'attempt')
    a.add(smoke/'isolation.json','isolation.json','isolation')
    for k in CODE:a.add(Path(k),'source/'+k,'code')
    a.seal('单图八轮探针的实测强度和评分验收','office_ceiling',
           dict(actual_base_commit=git('rev-parse','HEAD'),model_calls=0,protocol=ac['protocol'],
                proof=ac['proof'],strength=ac['strength'],controls=ac['controls'],turns=8,graph_count=1,
                fault_count=ac['negative_count'],worlds=ac['worlds']))
    verify_inventory(a.private,read(a.public/'manifest.json')['private_archive']['inventory_sha256'])
    print('SEALED',len(a.files))


def run(archive,out,*,run_id=RUN,build_label='office_ceiling_build',code=CODE,turns=8,
        grader=review,score_file='office_ceiling_review.py',parser=PARSER,before_turn=None):
    base=archive/(run_id+'_build')
    anchor=read(Path('experiments')/build_label/'manifest.json')['private_archive']['inventory_sha256']
    verify_inventory(base,anchor)
    root,gate=base/'bundle',base/'gate'
    ac=read(gate/'acceptance.json')
    ensure(ac['passed'] and ac['code_sha256']=={k:digest(Path(k)) for k in code} and ac['turns']==turns,'freeze mismatch')
    protocol=read(root/'protocol.json')
    ensure((MODEL,EFFORT)==(protocol['model'],protocol['effort']),'configuration mismatch')
    out.mkdir(parents=True)
    env=backend.isolated_env()
    history=[]
    thread,parent,prev=None,None,root/'initial'
    start=monotonic()
    write(out/'run.json',dict(commit=git('rev-parse','HEAD'),model=MODEL,effort=EFFORT,started=utc_now(),
          build_hash=anchor,initial_command=cli(),resume_command=cli('same-thread-id'),max_seconds=TIMEOUT))
    with TemporaryDirectory(prefix='ceiling-session-',dir='/dev/shm') as authdir:
        auth=Path(authdir)
        shutil.copyfile(Path(os.getenv('CODEX_HOME',Path.home()/'.codex'))/'auth.json',auth/'auth.json')
        (auth/'auth.json').chmod(0o600)
        for n in range(1,turns+1):
            if before_turn:
                before_turn(n,thread,auth,env,out,protocol)
            turn=out/f'T{n}'
            work,complete,freeze=turn/'submission',turn/'completion',turn/'first_delivery'
            work.mkdir(parents=True)
            complete.mkdir()
            for filename in NATIVE_FILES:
                shutil.copyfile(prev/filename,work/filename)
            notice=root/f'T{n}/instruction.md'
            shutil.copyfile(notice,work/'instruction.md')
            inputs=hashes(work)
            ensure(inputs=={k:digest(prev/k) for k in NATIVE_FILES},'parent artifact mismatch')
            if n>1:ensure(all(history[-1]['files'][k]==v for k,v in inputs.items()),'parent drift')
            mounts,proof=probe(env,turn,auth,work,complete)
            (turn/'preflight.txt').write_text(proof)
            cmd=cli(thread)
            started=monotonic()
            meta=dict(turn=n,parent=parent,inputs=inputs,notice_sha256=digest(notice),parser=parser,
                      scoring_sha256=digest(Path(score_file)),started=utc_now())
            write(turn/'started.json',meta)
            print('PUBLIC_ONLY',n,meta['started'],flush=True)
            trace=turn/'events.jsonl'
            with trace.open('wb') as stdout,(turn/'stderr.log').open('wb') as stderr,WriteMonitor(work) as monitor:
                try:
                    proc=subprocess.run(mounts+cmd,input=notice.read_bytes(),stdout=stdout,stderr=stderr,
                                        env=env,timeout=TIMEOUT)
                    rc=proc.returncode
                except subprocess.TimeoutExpired:rc='timeout'
            freeze.mkdir()
            for name in (*NATIVE_FILES,LOG):
                p=work/name
                if p.is_file() and not p.is_symlink():
                    shutil.copyfile(p,freeze/name)
                    (freeze/name).chmod(0o444)
            info=backend.event_summary(trace)
            ids=info['thread_ids']
            if n==1 and len(ids)==1:thread=ids[0]
            valid=bool(thread) and ids==[thread] and rc==0 and bool(info['usage']) and all((freeze/k).is_file() for k in NATIVE_FILES)
            row={**meta,'submitted':valid,'returncode':rc,'files':hashes(freeze),'thread_ids':ids,
                 'seconds':round(monotonic()-started,2),'ended':utc_now(),'usage':info['usage'],'tool_events':len(info['tool_events'])}
            write(turn/'execution.json',info)
            write(turn/'first_delivery_receipt.json',row)
            parent=sha(row)
            history.append({**row,'receipt':parent})
            if valid:
                try:
                    changed=[f for f in NATIVE_FILES if row['files'][f]!=inputs[f]]
                    logs=check_edit_reasons(freeze/LOG,NATIVE_FILES,changed)
                    logs['timing']=monitor.summary()
                    write(turn/'log_audit.json',logs)
                    scores=grader(freeze,root,gate,n)
                    write(turn/'layered_evaluation.json',scores)
                    record=history[-1]
                    record.update(office_pass=scores['whole_pass'],mechanism_pass=scores['mechanism_pass'],
                                  log_status=logs['status'],flags=scores['flags'])
                    write(turn/'snapshot.json',dict(binding=parent,actual_state_hash=sha(native.snapshot(freeze,NATIVE_FILES)),
                          parent=meta['parent'],files=row['files'],notice=meta['notice_sha256'],parser=meta['scoring_sha256']))
                except Exception:
                    (turn/'scoring_exception.txt').write_text(traceback.format_exc())
                    history[-1]['scoring_exception']=True
            write(out/'results.json',dict(seconds=round(monotonic()-start,2),records=history,unique_sessions=len(
                {i for item in history for i in item['thread_ids']})))
            print('FROZEN',n,valid,history[-1].get('office_pass'),history[-1].get('mechanism_pass'),flush=True)
            if not valid:break
            prev=freeze


if __name__=='__main__':
    functions={'isolate':preflight,'seal':seal,'blind':run}
    functions[sys.argv[1]](*map(Path,sys.argv[2:]))
