"""P0-4a secondary readback. Start from immutable submissions; never launch an agent."""
from collections import Counter
from datetime import datetime
from pathlib import Path
import re,sys
from research_archive import read,write,digest
from repeat_evidence import commands
from p04a_grade import USAGE,TRACKS,PARTS,DECK,intent_sources
from p04a_run import hashes,code_lock
from p04a_consistency import checked,triple,require,LOCK
from p04a_diagnostic import readback,replay

# Human review of *successful* scripts. Body lines are one-based inside the
# shell command on the specified completed event, not file offsets.
def line_record(r,n):
    return dict(event_line=r['event_line'],command_line=n,text=r['body'].splitlines()[n-1].strip(),
                command_sha256=r['command_sha256'])

def evidence(calls,notes,intents):
    idx={r['event_line']:r for r in calls}
    program=idx[notes['event']]
    require(program['exit_code']==0,'analysis was not executed')
    script={k:line_record(program,notes[k]) for k in ('enumerate','flip','policy') if notes.get(k)}
    echoes={}
    for k,token in [('word_authority','稿次最高且已双签'),('excel_threshold','合计七份'),('ppt_joint_signature','· 双签 ·'),('tie_policy','相同优先地位'),('missing_policy','关键缺票')]:
        matches=[dict(event_line=r['event_line'],output_line=i,snippet=l[max(0,l.find(token)-40):l.find(token)+65])
                 for r in calls for i,l in enumerate(r['output'].splitlines(),1) if token in l]
        echoes[k]=dict(status='text_echo' if matches else 'insufficient_evidence',matches=matches[:10])
    locations={}
    for item in intents['edit_candidates']:
        row=item['row']
        if row['file']!=DECK:continue
        for key in re.findall(r'V\d{3}',row['location']):
            locations.setdefault(key,[]).append(dict(line=item['line'],location=row['location'],after=row['after']))
    return dict(script=script,observed_echo=echoes,script_output=program['output'][-1100:],
                edit_log_targets=locations,edit_log_report=intents['reported_plan'],
                note='Literal text echoes only. No echo does not establish failure to read. PPT mentions can occur outside speaker notes.')

def one(job,row,check,notes,routes,p):
    t=job/'trials'/row['id']
    rec=read(t/'first_delivery_receipt.json');x=read(t/'execution.json')
    root=job/'frozen'/row['bundle'];eff=check['verified_client_effort']
    arm={'b_build':'B','c_build':'C'}[row['bundle']]+'_'+{'medium':'med','low':'low'}[eff]
    require(arm==row['arm'] and all(rec[k]==v for k,v in row.items()),'arm drift')
    require(rec['submitted'] and rec['client_verified'] and rec['returncode']==0,'no delivery')
    require(rec['files']==hashes(t/'first_delivery') and digest(t/'events.jsonl')==rec['trace_sha256'],'delivery drift')
    require(rec['inputs']=={**hashes(root/'initial'),'instruction.md':digest(root/'T1/instruction.md')},'input drift')
    require(rec['scorer_sha256']==p['code_sha256']['p04a_grade.py'],'wrong grader')
    require(len(rec['thread_ids'])==len(rec['usage'])==1 and rec['usage']==x['usage'],'usage or session')
    calls=commands(t/'events.jsonl')
    src=intent_sources(t)
    require(src==read(t/'intent_sources.json'),'intent source drift')
    plan=evidence(calls,notes,src)
    # Compare statements of intent to real edits only after extracting them separately.
    g=read(t/'layered_evaluation.json');view=readback(t,root)
    require(len(g['views'])==12 and sum(len(q['places']) for q in g['views'].values())==36,'view completeness')
    require(g['native']['recalc']['no_network'] and len(g['native']['recalc']['tests'])==3,'recalc completeness')
    tx=sorted(plan['edit_log_targets'])
    plan['comparison']={k:dict(edit_log='publish' if k in tx else 'report' if k in plan['edit_log_report'] else 'undetermined',
        logged_ids=plan['edit_log_report'].get(k),observed=v['actual']) for k,v in view['views'].items()}
    plan['matches_edits']=bool(tx and tx==view['released'] and plan['edit_log_report']==view['reported'])
    matched=[k for k,val in routes.items() if val['published']==view['released'] and val['holds']==view['reported']
             and val['total']==view['ledger']==view['recalculated']]
    plan['route_matches']=matched
    plan['classification']=notes['condition'] if plan['matches_edits'] and matched==[notes['condition']] else 'undetermined'
    if notes['condition']=='explicit_plan_mismatch':
        program=next(r for r in calls if r['event_line']==notes['event'])
        plan['plan_lines']=[line_record(program,n) for n in [35,53,69]]
        if plan['matches_edits'] and not matched:
            plan['classification']='explicit_plan_mismatch'
    plan['scope_of_inference']='Executed program + logged plan + file comparison. Reasons for rule selection are unobserved.'
    bad=[dict(event_line=r['event_line'],exit_code=r['exit_code'],end=r['output'][-240:]) for r in calls if r['exit_code'] not in (0,None)]
    friction=dict(batch=row['batch'],seconds=rec['seconds'],tool_calls=len(x['tool_events']),
        nonzero_exit_codes=sum(r.get('exit_code') not in (None,0) for r in x['tool_events']),failures=bad,
        repair_cycles=len(notes['damage']),damage_evidence=notes['damage'],command_review=notes.get('review'),
        enumeration='enumerate' in plan['script'],single_ticket_flip='flip' in plan['script'],
        program_lines=plan['script'],usage={k:rec['usage'][0][k] for k in USAGE})
    require(len(bad)==friction['nonzero_exit_codes'],'exit code accounting')
    true_business=not view['mismatch'] and all(v for k,v in g['business_checks'].items() if k not in ('decisions','bound_hours')) and view['charged']+view['reserve']==view['ledger']
    debrief=dict(frozen_tracks=g['tracks'],secondary_business=bool(true_business),
        same_business_verdict=bool(true_business)==g['tracks']['business'],direct_readback=view,intent=plan)
    write(t/'post/diagnostic.json',debrief)
    failures=dict(incorrect_decisions=view['mismatch'],chart_ids=view['surface_mismatch'],
        word_missing_or_wrong=[k for k,d in view['views'].items() if d['expected']['ids']!=d['actual']['ids']],
        locations=[k+'/'+part for k,v in g['views'].items() for part in PARTS if not v['places'][part]['correct']],
        failed_business_checks=[k for k,v in g['business_checks'].items() if not v],reason=notes.get('failure'))
    return dict(id=row['id'],session_id=rec['thread_ids'][0],arm=arm,batch=row['batch'],bundle=row['bundle'],
        verified_client_effort=eff,effort_proof=check,started=rec['started'],ended=rec['ended'],inputs=rec['inputs'],
        first_delivery=rec['files'],raw_score_sha256=digest(t/'layered_evaluation.json'),tracks=g['tracks'],
        friction_metrics=friction,intent_execution=plan,observed=view,original_projection=g['views'],
        business_verdict_confirmed=debrief['same_business_verdict'],failures=failures,
        chart_locations_correct=g['chart_locations_correct'],word_exception_match=g['word_exception_match'],
        recalc=[dict(file=a['file'],passed=a['ok']) for a in g['native']['recalc']['tests']],
        log_checks={k:g['journal'][k] for k in ('format_ok','file_coverage','first_write_ok')})

def stats(rows):
    n=len(rows)
    totals={k:sum(r['tracks'][k] for r in rows) for k in TRACKS}
    fs=[r['friction_metrics'] for r in rows]
    u={k:sum(f['usage'][k] for f in fs) for k in USAGE}
    return dict(n=n,passed=totals,pass_cubed={k:totals[k]==3 for k in TRACKS} if n==3 else None,
        usage=u,mean_usage={k:round(s/n,2) for k,s in u.items()},
        locations=sum(r['chart_locations_correct'] for r in rows),
        totals={k:round(sum(f[k] for f in fs),3) for k in ('tool_calls','nonzero_exit_codes','repair_cycles','seconds','enumeration','single_ticket_flip')})

def reject_controls(job,p):
    from copy import deepcopy
    r=p['blocks'][0][0];t=job/'trials'/r['id']
    controls=[]
    for key in ['protocol','client_args','turn_context','fallback','double_flag']:
        a=deepcopy(r);s=read(t/'started.json');c=read(t/'effort.json')
        alt='medium' if r['client_requested_effort']=='low' else 'low'
        if key=='protocol':a['client_requested_effort']=alt
        if key=='client_args':s['cmd']=p['commands'][alt]
        if key=='turn_context':c['turn_context'][0]['effort']=alt
        if key=='fallback':c['fallback_warning']=True
        if key=='double_flag':s['cmd']+=['-c','model_reasoning_effort="'+alt+'"']
        try:triple(a,s,c,p)
        except ValueError as e:controls.append(dict(control=key,rejected=True,message=str(e)))
        else:raise AssertionError(key)
    return controls

def report(job):
    gate=checked(job,final=True)
    require(gate['merge_allowed'],'RED: no merge')
    p=read(job/'protocol.frozen.json')
    require(all(digest(job/k)==h for k,h in p['inputs'].items()) and code_lock()==p['code_sha256'],'inputs/code drift')
    require(all(digest(job/'gate'/k)==h for k,h in p['evidence_sha256'].items()),'gate drift')
    require(read(job/'gate/regression_v1/regression.json')['passed'],'regression')
    require(gate==read(job/'gate/three_way_check.json'),'live vs post mismatch')
    write(job/'post/mismatch_selftest.json',reject_controls(job,p))
    notes=read(job/'post/review.json')
    by_id={r['id']:r for r in gate['checks']}
    routes={}
    for arm in ('b','c'):
        routes[arm+'_build']=replay(job/'frozen'/(arm+'_build'))
        write(job/'post'/('route_replay_'+arm+'.json'),routes[arm+'_build'])
    require(routes['b_build']==routes['c_build'],'oracle drift')
    rows=[one(job,r,by_id[r['id']],notes[r['id']],routes[r['bundle']],p) for batch in p['blocks'] for r in batch]
    require(len({r['session_id'] for r in rows})==12,'session reuse')
    require(all(r['business_verdict_confirmed'] for r in rows),'manual discrepancy review')
    arms={a:stats([r for r in rows if r['arm']==a]) for a in sorted(set(r['arm'] for r in rows))}
    require(len(arms)==4 and all(v['n']==3 for v in arms.values()),'allocation')
    effort={e:stats([r for r in rows if r['verified_client_effort']==e]) for e in ('medium','low')}
    delta=lambda x:datetime.fromisoformat(x)
    wall=(max(delta(r['ended']) for r in rows)-min(delta(r['started']) for r in rows)).total_seconds()
    peak=max(sum(s['started']<=r['started']<s['ended'] for s in rows) for r in rows)
    results=dict(run_id=p['run_id'],baseline=p['source'],code_commit=p['code_commit'],protocol_sha256=LOCK,
        grouping_basis=p['grouping_basis'],server_effort_echo=p['server_effort_echo'],model=p['model'],seed=p['seed'],
        by_arm=arms,by_verified_client_effort=effort,all_sessions=stats(rows),peak=peak,wall_seconds=round(wall,3),
        study_limit='One frozen graph. B/C differ in distribution and document carriers. No causal estimate.',
        readback_limit='Original projection assumed all unreported views were published. Independent inspection of all 36 locations, signed rates and actual logs distinguishes unchanged, unreported views. No scores replaced.',
        friction_definition='Only demonstrable broken serialized file followed by repair counts. Nonzero diagnostics, pre-write errors and tooling availability are separate. Usage is reported verbatim. No server-level effort inference.',
        sessions=rows)
    write(job/'post/p0_4a_effort_ablation.json',results)
    return results

if __name__=='__main__':
    result=report(Path(sys.argv[1]))
    print(result['by_arm'])
