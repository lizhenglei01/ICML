"""Run one conversation and one pre-application recall fork, without supplying sidecar files."""
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil,sys,re
from research_archive import Archive,read,write,digest,verify_inventory,git
from office_ceiling_run import run,preflight
from ceiling2_run import fork,session_files
from ceiling_memory import RUN,LABEL,BRANCH,review,ensure
from memory_gate import CODE


def roll_home(home,thread):
    """Rotate only this trial's ephemeral home. Drop scratch and saved memories, retain CLI history."""
    ensure(home.parent==Path('/dev/shm') and home.name.startswith('ceiling-session-'),'not the trial home')
    prefix=session_files(home)
    ensure(len(prefix)==1 and thread in next(iter(prefix)),'unidentified history')
    with TemporaryDirectory(dir='/dev/shm') as tmp:
        former=Path(tmp)/'old'
        home.rename(former)
        home.mkdir(mode=0o700)
        for p in former.iterdir():
            if p.is_symlink() or not p.is_file():continue
            if p.name in ('auth.json','session_index.jsonl') or re.fullmatch(r'state_\d+\.sqlite(?:-wal|-shm)?',p.name):
                shutil.copyfile(p,home/p.name)
                (home/p.name).chmod(0o600)
        for name in prefix:
            path=former/name
            ensure(not path.is_symlink() and path.resolve().is_relative_to(former),'invalid prefix file')
            (home/name).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(path,home/name)
    ensure(prefix==session_files(home) and (home/'auth.json').is_file(),'history rotation failed')
    return dict(retained_rollout_hashes=list(prefix.values()),fresh_cli_home=True,history_unchanged=True)


def before(n,thread,auth,env,out,protocol):
    if n==1:return
    info=roll_home(auth,thread)
    prior=out/f'T{n-1}'
    grade=prior/'layered_evaluation.json'
    if grade.exists():
        observed=read(grade)['memory_contract']
        info.update(reminder_in_parent=bool(observed['possible_reminders']),word_locked=observed['word']['passed'])
    write(out/'boundaries'/f'T{n}.json',info)
    fork(n,thread,auth,env,out,protocol,branch=BRANCH)


def seal(archive,source,gate,smoke):
    a=read(gate/'acceptance.json')
    ensure(a['passed'] and a['code_sha256']=={k:digest(Path(k)) for k in CODE},'code drift')
    ensure(read(smoke/'isolation.json')['passed'] and a['protocol']==digest(source/'protocol.json'),'incomplete admission')
    ensure(not (archive/(RUN+'_build')/'inventory.json').exists(),'already frozen')
    store=Archive(LABEL,RUN+'_build',private_root=archive)
    store.tree(source,'bundle','material')
    store.tree(gate,'gate','admission')
    for log in source.parent.glob('*.log'):store.add(log,'attempts/'+log.name,'attempt')
    for x in source.parent.glob('gate*/layered_controls.json'):
        if x.parent!=gate:store.add(x,'attempts/'+x.parent.name+'/controls.json','attempt')
    store.add(smoke/'isolation.json','isolation.json','isolation')
    for name in CODE:store.add(Path(name),'source/'+name,'code')
    store.seal('同一十二轮底稿的只读契约和隔离回忆对照','office_ceiling_memory',
        dict(commit=git('rev-parse','HEAD'),model_calls=0,branches=list(BRANCH),
             **{k:a[k] for k in ('prior_inventory','proof','protocol','controls','strength','reference_count',
                                    'negative_count','positive_alternatives','worlds','turns')}))
    verify_inventory(store.private,read(store.public/'manifest.json')['private_archive']['inventory_sha256'])
    print('verified build',len(store.files))


def blind(archive,out):
    run(archive,out,run_id=RUN,build_label=LABEL,code=CODE,turns=12,grader=review,
        score_file='ceiling_memory.py',parser='ceiling/readonly-1',before_turn=before)


if __name__=='__main__':
    {'isolate':preflight,'seal':seal,'blind':blind}[sys.argv[1]](*map(Path,sys.argv[2:]))
