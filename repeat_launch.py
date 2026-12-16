"""Fixed replication. No question creation, edits to the grader or automatic resubmissions."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys

from office_ceiling_run import MODEL, EFFORT, TIMEOUT, cli, preflight, utc_now
from paired_pilot import ARMS, CODE, RUN, NATIVE_FILES, PROBE, hashes, ident, label, verify_anchor
from paired_contract import ensure, check_pair
from research_archive import digest, git, read, write

REPEATS = ('R1', 'R2')
REG = Path('experiments/office_memory_pair_pilot/repetition_protocol.md')
REG_SHA = '0ed6747b4a064eb7bab3c88beaa1e6dde7b792b276b2145a471a5fed16e3b49c'
PILOT = '23308470e0e1827c0bd6f0ea0457284e410b4c98ada6dbb01e4b117f406f14ba'
PUBLIC = 'office_memory_repeats'
TRIAL = PUBLIC + '_20261216'


def check(private):
    old = private/(RUN+'_pilot')
    ensure(verify_anchor(private, RUN+'_pilot', 'office_memory_pair_pilot') == PILOT, 'pilot mismatch')
    ensure(digest(REG)==REG_SHA==digest(old/'post/repetition_protocol.md'), 'registration drift')
    ensure(tuple(PROBE)==(11,), 'recall timing')
    commands=dict(initial_command=cli(), resume_command=cli('same-thread-id'),
                  model=MODEL, effort=EFFORT, max_seconds=TIMEOUT)
    cli_version=subprocess.check_output(['codex','--version'],text=True).strip()
    manifest={}
    for arm in ARMS:
        src=private/(ident(arm)+'_build')
        pilot=read(old/'trial'/arm/'run.json')
        anchor=verify_anchor(private, ident(arm)+'_build', label(arm))
        ensure(anchor==pilot['build_hash'] and all(pilot[k]==v for k,v in commands.items()),'runtime settings')
        ensure(read(src/'isolation.json')['version']==cli_version,'CLI changed')
        a=read(src/'gate/acceptance.json')
        ensure(a['passed'] and a['turns']==12 and a['code_sha256']==hashes(),'unfrozen code')
        p=src/'bundle'
        prompts=[digest(p/f'T{i}/instruction.md') for i in range(1,13)]
        inputs={k:digest(p/'initial'/k) for k in NATIVE_FILES}
        past=read(old/'trial'/arm/'results.json')['records']
        ensure(inputs==past[0]['inputs'] and prompts==[r['notice_sha256'] for r in past], 'pilot drift')
        manifest[arm]=dict(anchor=anchor,prompts=prompts,inputs=inputs,protocol=digest(p/'protocol.json'))
    ensure(manifest['A']['inputs']==manifest['B']['inputs'],'different originals')
    for n in range(1,13):
        check_pair(*[(private/(ident(k)+'_build')/'bundle'/f'T{n}/instruction.md').read_text() for k in ARMS])
    return dict(repeats=REPEATS,arms=ARMS,registration=REG_SHA,pilot=PILOT,experimental_change=None,
                anchor_by_arm=manifest,cli_version=cli_version,settings=commands,code=hashes(),
                launch_sha=digest(Path(__file__)),recall_before=11,first_deliveries=48,
                history='actual parent, never a reference',automatic_retries=0)


def launch(private,out):
    lock=check(private)
    out.mkdir(parents=True,exist_ok=False)
    for k in ARMS:
        preflight(private/(ident(k)+'_build')/'bundle',out/'preflight'/k)
    write(out/'lock.json',dict(**lock,commit=git('rev-parse','HEAD'),started=utc_now()))
    def run_pair(rep):
        with (out/(rep+'.log')).open('x') as f:
            return subprocess.call([sys.executable,'-u','paired_pilot.py','launch',str(private),str(out/rep)],
                                   stdout=f,stderr=subprocess.STDOUT)
    with ThreadPoolExecutor(max_workers=2) as pool:
        rc=dict(zip(REPEATS,pool.map(run_pair,REPEATS)))
    write(out/'dispatch.json',dict(ended=utc_now(),codes=rc))
    ensure(not any(rc.values()),'check failed launches separately')


if __name__=='__main__':
    if sys.argv[1]=='check':
        lock=check(Path(sys.argv[2]))
        print(lock['cli_version'],lock['settings']['model'],lock['settings']['effort'],len(lock['code']))
    else:
        ensure(sys.argv[1]=='launch' and len(sys.argv)==4, 'expected launch PRIVATE NEW_OUTPUT')
        launch(Path(sys.argv[2]),Path(sys.argv[3]))
