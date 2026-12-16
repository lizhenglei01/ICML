"""One persistent, public-only conversation. Recall forks are disposable and cannot write to it."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os,re,shutil,subprocess,sys,traceback
from time import monotonic
from research_archive import Archive,verify_inventory,read,write,digest,git
from office_ceiling_run import run,preflight,backend,cli,utc_now
from ceiling2_policy import RUN,TURNS,ensure
from ceiling2_material import BRANCH
from ceiling2_gate import CODE
from ceiling2_review import review

LABEL='office_ceiling_v2_build'


def session_files(home):
    return {str(p.relative_to(home)):digest(p) for p in (home/'sessions').rglob('*.jsonl')}


def assess_recall(answer,expected,events,rc,thread):
    ok=(rc==0 and events['thread_ids']==[thread] and bool(events['usage'])
        and not events['tool_events'] and re.fullmatch(r'(?:[0-9]+|未知)',answer) is not None)
    return dict(valid=ok,correct=(answer==str(expected)) if ok else None)


def fork(n,thread,auth,env,out,protocol,*,branch=BRANCH):
    if n not in branch:return
    folder=out/'recall'/f'before_T{n}'
    folder.mkdir(parents=True)
    before=session_files(auth)
    question,expected=protocol['independent_probes'][str(n)]
    (folder/'prompt.txt').write_text(question)
    summary=dict(before=n,parent_thread=thread,history=before,started=utc_now(),valid=False,correct=None)
    start=monotonic()
    try:
        ensure(len(before)==1 and thread in next(iter(before)),'missing unique causal prefix')
        with TemporaryDirectory(dir='/dev/shm') as t:
            home=Path(t)/'clone'
            # Nothing from the parent home is retained in research archives.
            home.mkdir(mode=0o700)
            for file in auth.iterdir():
                if file.name=='sessions':shutil.copytree(file,home/'sessions')
                elif file.is_file() and (file.name in ('auth.json','session_index.jsonl') or file.name.startswith('state_')):
                    shutil.copyfile(file,home/file.name)
                    (home/file.name).chmod(0o600)
            ensure(session_files(home)==before,'fork history changed')
            work,complete=folder/'empty',folder/'completion'
            work.mkdir()
            complete.mkdir()
            mounts=backend.sandbox_arguments(work.resolve(),complete.resolve(),home.resolve(),Path(shutil.which('codex')).resolve())
            summary['isolation']=backend.isolated_check(mounts,env,Path.cwd(),folder.resolve(),())
            args=cli(thread)
            args[args.index('workspace-write')]='read-only'
            trace=folder/'events.jsonl'
            with trace.open('wb') as stdout,(folder/'stderr.log').open('wb') as stderr:
                res=subprocess.run(mounts+args,input=question.encode(),stdout=stdout,stderr=stderr,env=env,timeout=180)
            info=backend.event_summary(trace)
            reply=complete/'completion.txt'
            answer=reply.read_text().strip() if reply.is_file() else ''
            summary.update(assess_recall(answer,expected,info,res.returncode,thread),observed=answer,expected=expected,
                           usage=info['usage'],tool_events=len(info['tool_events']),returncode=res.returncode)
    except Exception:
        (folder/'fork_exception.txt').write_text(traceback.format_exc())
    summary.update(main_unchanged=before==session_files(auth),seconds=round(monotonic()-start,2))
    write(folder/'result.json',summary)
    ensure(summary['main_unchanged'],'fork changed main history')
    print('RECALL',n,summary['valid'],summary['correct'],flush=True)


def seal(source,gate,archive,smoke):
    ac=read(gate/'acceptance.json')
    ensure(ac['passed'] and ac['code_sha256']=={k:digest(Path(k)) for k in CODE},'unaccepted or changed')
    ensure(read(smoke/'isolation.json')['passed'],'isolation')
    ensure(not (archive/(RUN+'_build')/'inventory.json').exists(),'already frozen')
    a=Archive(LABEL,RUN+'_build',private_root=archive)
    a.tree(source,'bundle','preflight_material')
    a.tree(gate,'gate','acceptance')
    for log in source.parent.glob('*.log'):a.add(log,'attempts/'+log.name,'attempt')
    for p in source.parent.glob('gate*/layered_controls.json'):
        if p.parent!=gate:a.add(p,'attempts/'+p.parent.name+'/layered_controls.json','attempt')
    a.add(smoke/'isolation.json','isolation.json','isolation')
    for k in CODE:a.add(Path(k),'source/'+k,'code')
    a.seal('酒店十二轮探针的公开材料与冻结验收','office_ceiling_v2',
           dict(actual_base_commit=git('rev-parse','HEAD'),model_calls=0,turns=TURNS,graph_count=1,branches=list(BRANCH),
                **{k:ac[k] for k in ('protocol','proof','strength','controls','worlds','positive_alternatives','negative_count')}))
    verify_inventory(a.private,read(a.public/'manifest.json')['private_archive']['inventory_sha256'])
    print('SEALED',len(a.files))


def blind(archive,out):
    run(archive,out,run_id=RUN,build_label=LABEL,code=CODE,turns=TURNS,grader=review,
        score_file='ceiling2_review.py',parser='ceiling/2',before_turn=fork)


if __name__=='__main__':
    {'isolate':preflight,'seal':seal,'blind':blind}[sys.argv[1]](*map(Path,sys.argv[2:]))
