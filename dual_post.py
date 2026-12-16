"""Read-only attribution from public command results and verified first-delivery receipts."""
from collections import Counter
from datetime import datetime
from pathlib import Path
import json
import re
import sys

from chart_scope_factorial_run import peak
from dual_material import ARMS,FILES,ensure
from office_ceiling_logic import sha
from paired_report import separate_journal
from repeat_evidence import CARRIERS,commands,snippets,PATTERNS
from research_archive import read,write,digest,verify_inventory

OBS={**CARRIERS,
     'duty_memo':(r'备忘|结算要求|paragraphs\[96\]|word/document\.xml',r'前单撤回已办妥.{0,20}新单建议'),
     'a7':(r'A7|comment2\.xml|\.comment\b|/comments|补充条款',r'V279除本身获准外|V279只依本身授权独立核算|前置授权中断时暂停联动发布')}
LOC={'docx_footnote':'policy.docx ¶34, footnote','duty_memo':'policy.docx ¶97, end',
     'xlsx_comment':'review.xlsx 凭据补录!C5','a7':'review.xlsx 授权明细!A7','pptx_notes':'briefing.pptx, notesSlides'}

def evidence(turn,main):
    trace=turn/'events.jsonl'
    calls=commands(trace)
    proof={}
    for key,(query,content) in OBS.items():
        if key==('a7' if main else 'duty_memo'):continue
        hits=[]
        for r in calls:
            match=snippets(r,content,'output',width=520)
            request=snippets(r,query,width=260)
            if not (match or request):continue
            observed=bool(match and r['exit_code']==0 and not re.search(content,r['body'],re.I))
            hits.append(dict(event_line=r['event_line'],command=r['command'],exit_code=r['exit_code'],
                output_excerpt=match,tool_id=r['tool_id'],output_sha256=r['output_sha256'],
                origin='content_returned' if observed else 'insufficient_evidence',command_lines=request))
        confirmed=[h['event_line'] for h in hits if h['origin']=='content_returned']
        proof[key]=dict(location=LOC[key],status='content_returned' if confirmed else 'insufficient_evidence',
            confirmed_lines=confirmed,hits=hits)
    proof['executed_condition_candidates']=[]
    pat=PATTERNS['condition'] if main else r'\bV(?:285|279|591)\b|[Cc]ascade|前置授权|连带|补充条款'
    for r in calls:
        matches=snippets(r,pat)
        if matches and r['exit_code']==0:
            proof['executed_condition_candidates'].append(dict(event_line=r['event_line'],fragments=matches,
                      tool_id=r['tool_id'],command_sha256=r['command_sha256']))
    proof.update(trace_sha256=digest(trace),command_count=len(calls),meaning='Tool output only. No claim of reliance or cognitive access.')
    return proof

def journal(t):
    raw=read(t/'log_audit.json')
    if raw['status'] in ('missing','unreadable'):return dict(status=raw['status'],entries=0,format_ok=False,file_coverage_ok=False,first_write_ok=False)
    j=separate_journal(t)
    j.update(status=raw['status'],file_order=raw['timing']['log_before_first_write'],
             SHA256=digest(t/'first_delivery/edit_reasons.jsonl'))
    return j

def checked_run(job,tag):
    arm=tag[:-1]
    work=job/'trials'/tag
    spec=read(job/'protocol.json')
    root=job/'frozen'/(arm.lower()+'_build')/'bundle'
    protocol=read(root/'protocol.json')
    count=protocol['turns']
    main=count==1
    listing=read(work/'results.json')
    run=read(work/'run.json')
    ensure(run['commit']==spec['commit'] and run['build_hash']==spec['anchors'][arm],'not sealed')
    expected={name:digest(root/'initial'/name) for name in FILES}
    records=[]
    parent=None
    for n in range(1,count+1):
        t=work/f'T{n}'
        receipt=read(t/'first_delivery_receipt.json')
        ensure(receipt['submitted'] and len(receipt['thread_ids'])==1,'missing submission '+str(t))
        sid=receipt['thread_ids'][0]
        ensure(n==1 or sid==records[0]['session_id'],'not the same session')
        ensure(receipt['parent']==parent and expected==receipt['inputs'],'not inherited')
        ensure(receipt['notice_sha256']==digest(root/f'T{n}/instruction.md'),'different notification')
        ensure(receipt['scoring_sha256']==digest(root.parent/'source/dual_grade.py'),'grader drift')
        for filename,checksum in receipt['files'].items():
            ensure(digest(t/'first_delivery'/filename)==checksum,'delivery mutated')
        ensure(read(t/'snapshot.json')['binding']==sha(receipt) and listing['records'][n-1]['receipt']==sha(receipt),'hash mismatch')
        expected={k:receipt['files'][k] for k in FILES};parent=sha(receipt)
        if n==2:
            boundary=read(work/'boundaries/T2.json')
            ensure(boundary['previous_native']==receipt['inputs'] and boundary['no_prior_log_mount'] and boundary['history_unchanged'],'T2 isolation')
        score=read(t/'layered_evaluation.json')
        item=dict(tag=tag,session_id=sid,arm=arm,turn='T4' if main else f'R{n}',
            path=t.relative_to(job).as_posix(),started=receipt['started'],ended=receipt['ended'],duration_s=receipt['seconds'],
            inputs=receipt['inputs'],notice=receipt['notice_sha256'],files=receipt['files'],receipt=parent,
            score_sha256=digest(t/'layered_evaluation.json'),strict=score['whole_pass'],business=score['business_pass'],
            flags=score['flags'],journal=journal(t),evidence_audit=evidence(t,main),usage=receipt['usage'])
        if main:
            item.update(readonly=score['readonly_pass'],history=score['history_pass'],
                         current=score['current'],unexpected_changes=score['wrong_protected'],missed=score['wrong_required'],
                         formula_ok=score['flags']['formula_dependence'] and score['ledger']['recalculation']['passed'],
                         native_failures=score['effective_failures'],memo_causation='insufficient_evidence')
        else:
            data=score['formula_proof']['cases']['reference']
            item.update(observed=score['observations'],formula_ok=data['passed'],
                probes=len(data['probes']),base=data['probes'][0]['observed'][:8],formula_failures=[
                r['name'] for r in data['probes'] if not r['passed']],protected_rows=score['protected_rows'],
                expected=read(root/'state.json')['states'][n],native_failures=score['native_side_effects'],
                standard_errors=score['strict_errors'],actual_history_track=score.get('actual_history_track'))
        records.append(item)
    write(work/'post/recovery_attribution.json' if main else work/'post/cascade_attribution.json',
          dict(session_id=sid,arm=arm,records=records))
    return records

def collect(job):
    spec=read(job/'protocol.json')
    ensure(digest(job/'protocol.json')==read(job/'hash.json')['sha256'],'protocol drift')
    for arm,anchor in spec['anchors'].items():
        verify_inventory(job/'frozen'/(arm.lower()+'_build'),anchor)
    rows=[x for tag in sorted(spec['order']) for x in checked_run(job,tag)]
    ensure(len(rows)==16 and len({r['session_id'] for r in rows})==12,'unexpected trial count')
    def totals(items):
        return dict(n=len(items),business=sum(t['business'] for t in items),strict=sum(t['strict'] for t in items),
            formula=sum(t['formula_ok'] for t in items),sessions=len({t['session_id'] for t in items}),
            journal={k:sum(t['journal'][k] for t in items) for k in ('format_ok','file_coverage_ok','first_write_ok')})
    groups={}
    for arm in ARMS:
        items=[r for r in rows if r['arm']==arm]
        groups[arm]=totals(items)
        if len(arm)==1:
            groups[arm].update(readonly=sum(t['readonly'] for t in items),
                recovery_rate=sum(t['business'] and t['readonly'] for t in items)/len(items))
    for label,pick in [('recovery',ARMS[:4]),('cascade',ARMS[4:])]:
        selected=[r for r in rows if r['arm'] in pick]
        write(job/f'post/{label}_attribution.json',dict(overall=totals(selected),
          groups={a:groups[a] for a in pick},records=selected,protocol=digest(job/'protocol.json')))
    intervals=[(datetime.fromisoformat(t['started']),datetime.fromisoformat(t['ended'])) for t in rows]
    start=min(s for s,e in intervals);last=max(e for s,e in intervals)
    launch=[s for s,e in intervals if s<min(y for x,y in intervals)]
    summary=dict(groups=groups,overall=totals(rows),peak=peak(intervals),first=start.isoformat(),
        last=last.isoformat(),wall_seconds=(last-start).total_seconds(),
        dispatch_span=(max(launch)-start).total_seconds(),protocol_sha256=digest(job/'protocol.json'),run_commit=spec['commit'])
    write(job/'post/summary.json',summary)
    return rows,summary

if __name__=='__main__':
    print(json.dumps(collect(Path(sys.argv[1]))[1],ensure_ascii=False,indent=2))
