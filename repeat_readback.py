"""Reproduce pair-level readback after locking each of the two repeats. No editing of deliveries."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
import json
import sys

from memory_recalc import run as functional_check, RUN as FORMULA_SOURCE
from paired_pilot import ident, NATIVE_FILES
from office_ceiling_run import sha
from paired_report import paired
from repeat_launch import ARMS, REPEATS, RUN, check
from research_archive import read, write, digest
from paired_contract import ensure


def folder(private,job,r):
    return private/(RUN+'_pilot')/'trial' if r=='P' else job/r


def recheck(private,job,r):
    target=job/'readback'/r
    src=folder(private,job,r)
    ensure(r in ('P',*REPEATS) and (r=='P' or set(read(src/'return_codes.json').values())=={0}),'not ready')
    for arm in ARMS:
        records=read(src/arm/'results.json')['records']
        ensure(len(records)==12 and all(x['submitted'] and 'office_pass' in x for x in records),
               f'{r}{arm}: missing first or evaluation, preserve partial trial for triage')
    if r=='P':
        # Confirm against the frozen readback. Never run a new grader on the pilot.
        old=private/(RUN+'_pilot')/'post'
        data=read(old/'paired.json')
        ensure(data==paired(private,src),'old readback mismatch')
        for k in ARMS:
            write(target/(k+'_recalc.json'),read(old/(k+'_recalc.json')))
    else:
        def recalc(k):
            # The existing helper uses the pre-pair inputs for its expected numeric cells.
            # Verify identical numerical targets before letting it touch any scratch copies.
            for i in range(1,13):
                file=f'bundle/T{i}/state.json'
                ensure(digest(private/(FORMULA_SOURCE+'_build')/file)==digest(private/(ident(k)+'_build')/file),
                       'wrong numerical reference')
            functional_check(private, src/k, target/(k+'_recalc.json'))
        target.mkdir(exist_ok=True,parents=True)
        with ThreadPoolExecutor(max_workers=3) as pool:
            tests=[pool.submit(recalc,k) for k in ARMS]
            data=paired(private,src)
            for test in tests:
                test.result()
    write(target/'paired.json',data)
    return data


def verify_repeat(private,job):
    lock=read(job/'lock.json')
    ensure(json.loads(json.dumps(check(private)))=={k:v for k,v in lock.items() if k not in ('started','commit')},'lock changed')
    sessions={}
    windows=[]
    turns=[]
    for r in ('P',*REPEATS):
        src=folder(private,job,r)
        for k in ARMS:
            d=src/k
            rows=read(d/'results.json')['records']
            ensure(len(rows)==12 and all(x['submitted'] for x in rows),'not completed')
            sessions[r+k]=rows[0]['thread_ids'][0]
            ensure(all(x['thread_ids']==[sessions[r+k]] for x in rows),'main changed')
            run=read(d/'run.json')
            ensure(all(run[key]==v for key,v in lock['settings'].items()),'configuration')
            ensure(run['build_hash']==lock['anchor_by_arm'][k]['anchor'],'input')
            ensure(r=='P' or run['commit']==lock['commit'],'trial code changed')
            parent=None
            prior=lock['anchor_by_arm'][k]['inputs']
            for i,row in enumerate(rows,1):
                t=d/f'T{i}'
                ensure(row['notice_sha256']==lock['anchor_by_arm'][k]['prompts'][i-1],'notice')
                ensure(row['scoring_sha256']==lock['code']['paired_grade.py'],'score code')
                receipt=read(t/'first_delivery_receipt.json')
                snap=read(t/'snapshot.json')
                ensure(row['turn']==i and all(row[key]==v for key,v in receipt.items()),'receipt')
                ensure(row['receipt']==sha(receipt)==snap['binding'] and snap['parent']==row['parent']==parent,
                       'parent link')
                ensure(row['inputs']==prior,'did not inherit the actual previous files')
                prior={f:row['files'][f] for f in NATIVE_FILES}
                parent=row['receipt']
                ensure(all(digest(t/'first_delivery'/f)==v for f,v in row['files'].items()),'delivery changed')
                if r=='P':
                    continue
                turns.append(dict(pair=r,arm=k,turn=i,started=row['started'],ended=row['ended'],
                                  receipt=row['receipt'],parent=row['parent'],inputs=row['inputs'],
                                  score=digest(t/'layered_evaluation.json'),
                                  events=digest(t/'events.jsonl'),notice=row['notice_sha256'],files=row['files']))
                windows.extend([(datetime.fromisoformat(row['started']),1),(datetime.fromisoformat(row['ended']),-1)])
    ensure(len(set(sessions.values()))==6,'main-session collision')
    running=peak=0
    for _,delta in sorted(windows):
        running+=delta
        peak=max(peak,running)
    first=[datetime.fromisoformat(t['started']) for t in turns if t['turn']==1]
    ensure(len(first)==4 and running==0 and len(turns)==48,'unexpected trial size')
    return dict(first_deliveries=turns,peak_concurrent_clients=peak,
                launch_spread_seconds=(max(first)-min(first)).total_seconds(),
                elapsed_seconds=(max(windows)[0]-min(windows)[0]).total_seconds(),
                distinct_main_threads=len(set(sessions.values())),identities=sessions)


if __name__=='__main__':
    private,job=map(Path,sys.argv[1:3])
    name=sys.argv[3]
    if name=='verify':
        write(job/'readback/receipt_audit.json',verify_repeat(private,job))
    else:
        data=recheck(private,job,name)
        print(name,{k:a['all']['office'] for k,a in data['meta']['conditions'].items()})
