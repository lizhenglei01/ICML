"""One new paired pilot on the frozen ledger. No diagnostic delivery is ever a public input."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import subprocess
import sys

from ceiling_memory import RUN as SOURCE, LABEL, BRANCH, plan, ensure, NATIVE_FILES
from ceiling2_run import fork
from memory_run import roll_home
from memory_gate import CODE as ORIGINAL
from office_ceiling_run import run, preflight
from paired_contract import RUN, ARMS, PROBE, ALLOWED, TEMPLATE, notice, check_pair
from paired_grade import grade
from report_memory import verify_anchor
from research_archive import Archive,read,write,digest,verify_inventory,git

CODE=sorted(set(ORIGINAL + ['paired_contract.py','paired_formula.py','paired_grade.py','paired_pilot.py','paired_diagnostic.py']))
CONTRACT = 'office_memory_pair_contract'


def ident(arm):
    ensure(arm in ARMS,'invalid condition')
    return RUN+'_'+arm.lower()


def label(arm):
    return 'office_memory_pair_'+arm.lower()+'_build'


def hashes():
    return {k:digest(Path(k)) for k in CODE}


def build(archive, dest):
    base=archive/(SOURCE+'_build')
    anchor=verify_anchor(archive,SOURCE+'_build',LABEL)
    first=archive/(RUN+'_contract')/'diagnostic'
    stage1=verify_anchor(archive,RUN+'_contract',CONTRACT)
    diagnostic=read(first/'stage1.json')
    ensure(diagnostic['accepted'] and diagnostic['readonly_reverified'] and
           diagnostic['code']=={k:digest(Path(k)) for k in diagnostic['code']},'unverified stage 1')
    prior=read(base/'gate/acceptance.json')
    ensure(prior['passed'] and all(digest(Path(k))==v for k,v in prior['code_sha256'].items()), 'source algorithms drifted')
    start=hashes()
    _,_,events=plan()
    ensure(PROBE==BRANCH and len(events)==12,'unpaired design')
    dest.mkdir(parents=True)
    pairs=[]
    for n,event in enumerate(events,1):
        texts=[notice(k,n,event) for k in ARMS]
        check_pair(*texts)
        ensure(all((first/'notices'/k/f'T{n}.md').read_text()==text for k,text in zip(ARMS,texts)), 'unfrozen text')
        ensure(all('7 小时' not in t or n==1 for t in texts),'answer leak')
    for arm in ARMS:
        parent=dest/arm
        target=parent/'bundle'
        gate=parent/'gate'
        shutil.copytree(base/'bundle',target)
        protocol=read(target/'protocol.json')
        protocol.update(run=ident(arm),prior=SOURCE,prior_inventory=anchor,
            allow_memo=arm=='A',contract=TEMPLATE.format(permission=ALLOWED[arm]),
            public_change='Only allow or forbid an optional suffix on the existing settlement paragraph.',
            hypothesis='Compare late application and separate recall under optional vs locked writing.',
            censor='Trace actual use. If a forbidden external carrier persists, censor memory-only interpretation.',
            first_delivery_only=True,pilot_sessions_per_arm=1,stage1=stage1,
            window_after_turn=6,repeats='Preregister after pilot. Do not estimate decline from one pair.',
            stop='Only evaluate the next separately gated mechanism after the read-only pilot is robust. No scale-up.',
            expansion='Requires a replicated, ambiguity-free business error on the hotel and another graph.')
        write(target/'protocol.json',protocol)
        differences=read(first/'hashes.json')
        write(target/'prompt_pair.json',differences)
        for n,event in enumerate(events,1):
            file=f'T{n}/instruction.md'
            (target/file).write_text(notice(arm,n,event))
            oldcase=base/'gate'/f'T{n}'
            newcase=gate/f'T{n}'
            shutil.copytree(oldcase,newcase)
            shutil.copyfile(target/file,newcase/'public/instruction.md')
            file_hash=digest(target/file)
            m=read(newcase/'private/difficulty_manifest.json')
            m.update(event_sha256=file_hash, memo_permission=arm=='A',original_public_audit=anchor,
                     new_boundary='See gate/pair_proof.json and protocol.json')
            m['public_sha256']['instruction.md']=file_hash
            ensure(file_hash==differences[n-1][arm] and all(digest(newcase/'public'/k)==v
                   for k,v in m['public_sha256'].items()), 'public drift')
            ensure(m['oracle_sha256']==digest(newcase/'private/oracle.json'),'oracle drift')
            write(newcase/'private/difficulty_manifest.json',m)
        shutil.copyfile(target/'T1/instruction.md',target/'initial/instruction.md')
        strength=read(target/'strength.json')
        strength.update(instructions=[x[arm] for x in differences])
        strength['public_hashes']['instruction.md']=differences[0][arm]
        write(target/'strength.json',strength)
        (target/'probe_strength_audit.md').write_text((base/'bundle/probe_strength_audit.md').read_text().split('## 只读对照')[0]
           +'\n## 配对范围\n\n业务状态与证据完全复用封存底稿。仅切换结算段原文之后的可见备忘授权。日志不得用作备忘。两臂分别跟随各自首交。\n')
        ensure(set(f.name for f in (target/'initial').iterdir())==set(NATIVE_FILES)|{'instruction.md'},'public scope')
        preflight(target,parent/'smoke')
        ensure(read(parent/'smoke/isolation.json')['passed'],'isolation')
        for n in (1,12):
            control=grade(target/f'T{n}/reference',target,gate,n)
            ensure(control['contract_pass'] and control['whole_pass'] and control['business_pass'],'reference')
            write(gate/f'pair_reference_T{n}.json',control)
        check=grade(first/'controls/allowed/delivery',target,gate,3)
        ensure(check['business_pass'] and (check['whole_pass']==(arm=='A')) and
               (check['contract_pass']==(arm=='A')),'memo intervention failure')
        write(gate/'paired_memo_control.json',check)
        print('arm ready',arm,flush=True)
    a,b=[dest/k/'bundle' for k in ARMS]
    for f in sorted((base/'bundle').rglob('*')):
        if not f.is_file():
            continue
        rel=f.relative_to(base/'bundle')
        if str(rel) in ('prompt_pair.json','protocol.json','probe_strength_audit.md','strength.json'):
            continue
        if f.name=='instruction.md':
            check_pair((a/rel).read_text(),(b/rel).read_text())
        else:
            ensure(digest(a/rel)==digest(b/rel)==digest(f),'non-prompt change')
            pairs.append([str(rel),digest(f)])
    ensure(start==hashes(),'source changed before freeze')
    for arm in ARMS:
        gate=dest/arm/'gate'
        proof=dict(anchor=anchor,stage1=stage1,source_proof=digest(base/'gate/proof.json'),identical=pairs,
                   primary_files=sorted(NATIVE_FILES),notices=differences,one_difference=True,public_only=True,
                   controls=diagnostic['checks'],reused_oracles=12,independent_probes=list(PROBE))
        write(gate/'pair_proof.json',proof)
        write(gate/'acceptance.json',dict(passed=True,protocol=digest(dest/arm/'bundle/protocol.json'),
                turns=12,code_sha256=start,proof=digest(gate/'pair_proof.json'),model_calls=0))
    print('paired',len(pairs),'immutable files')


def seal(archive,dest):
    for arm in ARMS:
        p=dest/arm
        ac=read(p/'gate/acceptance.json')
        ensure(ac['passed'] and ac['code_sha256']==hashes() and
               ac['protocol']==digest(p/'bundle/protocol.json') and ac['proof']==digest(p/'gate/pair_proof.json'),
               'unverified build')
        ensure(not (archive/(ident(arm)+'_build')).exists(),'existing freeze')
    for arm in ARMS:
        p=dest/arm
        a=Archive(label(arm),ident(arm)+'_build',private_root=archive)
        for sub in ('bundle','gate'):
            a.tree(p/sub,sub,'paired_treatment')
        a.add(p/'smoke/isolation.json','isolation.json','sandbox')
        for k in CODE:
            a.add(Path(k),'source/'+k,'code')
        a.seal('只切换备忘授权的盲测原稿 '+arm,'office_memory_pair',
            dict(code=git('rev-parse','HEAD'),turns=12,graph_count=1,model_calls=0,condition=arm,
                 prompts=read(p/'bundle/prompt_pair.json'),proof=digest(p/'gate/pair_proof.json')))
        verify_inventory(a.private,read(a.public/'manifest.json')['private_archive']['inventory_sha256'])


def before(n,thread,auth,env,out,protocol):
    if n==1:
        return
    info=roll_home(auth,thread)
    parent=out/f'T{n-1}'
    previous=read(parent/'first_delivery_receipt.json')
    info['previous_native']={k:previous['files'][k] for k in NATIVE_FILES}
    info['no_prior_log_mount']=True
    write(out/'boundaries'/f'T{n}.json',info)
    fork(n,thread,auth,env,out,protocol,branch=PROBE)


def one(archive,dest,arm):
    run(archive,dest,run_id=ident(arm),build_label=label(arm),code=CODE,turns=12,
        grader=grade,score_file='paired_grade.py',parser='memo-contract/1',before_turn=before)


def launch(archive,dest):
    for k in ARMS:
        anchor=verify_anchor(archive,ident(k)+'_build',label(k))
        base=archive/(ident(k)+'_build')
        ensure(anchor and read(base/'gate/acceptance.json')['code_sha256']==hashes(),'frozen mismatch')
    dest.mkdir(parents=True)
    def dispatch(arm):
        with (dest/(arm+'.log')).open('w') as f:
            return subprocess.call([sys.executable,'-u',__file__,'one',str(archive),str(dest/arm),arm],
                                   stdout=f, stderr=subprocess.STDOUT)
    with ThreadPoolExecutor(2) as pool:
        returns=dict(zip(ARMS,pool.map(dispatch,ARMS)))
    write(dest/'return_codes.json',returns)
    ensure(not any(returns.values()),returns)


if __name__=='__main__':
    name,archive,dest,*rest=sys.argv[1:]
    {'build':build,'seal':seal,'launch':launch,'one':one}[name](Path(archive),Path(dest),*rest)
