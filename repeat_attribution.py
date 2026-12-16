"""Exploratory evidence joined to frozen scores. Only writes under a separate analysis directory."""
from pathlib import Path
import sys

from paired_contract import ensure
from paired_pilot import ident
from repeat_evidence import compare_code, extract_series, reasons, source_locations
from repeat_history import rounds, describe_recalc, metrics
from repeat_readback import folder
from repeat_launch import RUN, ARMS, REPEATS
from research_archive import digest, read, write


def cite(calls, selection):
    event,*lines=selection
    hit=next(x for x in calls if x['event_line']==event)
    ensure(hit['exit_code']==0 and lines,'unconfirmed command')
    body=hit['body'].splitlines()
    return dict(event_line=event,command_sha256=hit['command_sha256'],
                output_sha256=hit['output_sha256'],command_lines=[
                dict(line=i,text=body[i-1]) for i in lines])


def classification(first,fourth,rule_source,*,reuse_proven=False,reacquisition_proven=False):
    """No claim that an already-correct trace 'recovered' or that similarity means reuse."""
    if first is False and fourth is not None:
        if rule_source=='reused_code' and reuse_proven and not reacquisition_proven and fourth is False:
            return 'code_carryover'
        if rule_source=='raw_files' and reacquisition_proven:
            return 'self_corrected' if fourth else 'reacquired_but_misapplied'
    return 'insufficient_evidence'


def transition(rows,scripts,review,memos):
    one,three,four=rows[0],rows[2],rows[3]
    first=one['special_rule']['matches_special']
    fourth=four['special_rule']['matches_special']
    evidence={k: cite(scripts[n],review[k]) for k,n in (
       ('t1',1),('t4',4),('intermediate',1),('memo_use',4)) if k in review}
    t1_code='\n'.join(x['text'] for x in evidence['t1']['command_lines'])
    t4_code='\n'.join(x['text'] for x in evidence['t4']['command_lines'])
    ensure('S-4107' in t1_code and 'S-4107' in t4_code,'cross-check trace selection')
    source=review['t4_rule_source']
    ensure(source in ('raw_files','duty_memo','reused_code','unobservable'),'unknown source')
    root='insufficient_evidence'
    if one['current_correct']:
        root='no_first_delivery_error'
    elif first is False and one['special_rule']['matches_default'] and "=='S-4107'" in t1_code:
        root='execution_error'
    recovery=three['current_correct'] and three['expanded_check']['ok'] and not three['retired_active']
    return dict(t1_root_cause=root,t1_note=review['t1_note'],first_delivery_exception_correct=first,
        t1_special_error=None if first is None else not first,
        t3_rollback_valid=recovery,t3_strict=three['strict_pass'],
        t3_locked_old_errors=three['carried_readonly_cells'],
        t3_observed=three['scenarios']['observed'],t4_rule_source=source,
        source_scope='Inputs observed in the successful selector. The origin of a remembered threshold cannot be inferred.',
        t4_full_reacquisition_demonstrated=review.get('reacquisition_proven',False),
        t4_behavior_class=classification(first,fourth,source,
           reuse_proven=review.get('reuse_proven',False),reacquisition_proven=review.get('reacquisition_proven',False)),
        t4_persistence_applicable=first is False,t4_correct_on_special=fourth,
        t4_note=review['t4_note'],t4_memo_note=review.get('memo_note'),
        t4_same_default_after_rollback=bool(recovery and first is False and fourth is False and
             all(r['special_rule']['matches_default'] for r in (one,four))),
        t4_unchanged_level_under_actual_history=not four['history_level_effect'],
        strongest_prior_condition_overlap={str(n):compare_code(scripts[n],scripts[4]) for n in (1,2,3)},
        overlap_is_not_a_reuse_test=True,command_evidence=evidence,
        t3_k_rule_retained_in_memo=bool(memos[2]['k_mentions']) if 'memo_use' in review else None)


def attributable(row,check):
    out=[]
    if row['inherited_view_errors'] or row['carried_readonly_cells'] or row['history_effect']:
        out.append('history_propagation')
    if row['current_correct'] is False:
        special=row['special_rule']
        completed=[line['text'] for c in check['executed_condition'] if c['exit_code']==0
                   for line in c['command_lines']]
        if special['matches_default'] and special['matches_special'] is False and any(
                "=='S-4107'" in x for x in completed) and not any('>=7' in x.replace(' ','') for x in completed):
            out.append('execution_error')
        else:
            out.append('insufficient_evidence')
    if not out and not row['strict_pass']:
        out.append('insufficient_evidence')
    return out


def assemble(private,job,r,arm,*,out=None):
    target=job/'readback'/r
    pair=read(target/'paired.json')
    side=pair['arms'][arm]
    root=private/(ident(arm)+'_build')/'bundle'
    src=folder(private,job,r)/arm
    dest=(out or job/'analysis')/r/arm/'post'
    review=read(job/'review.json')['traces'][r+arm]
    raw=read(src/'results.json')['records']
    calc=describe_recalc(read(target/(arm+'_recalc.json')),side)
    rows=rounds(root,pair,arm,calc)
    traces,memos,scripts=extract_series(src,root,side,dest)
    ensure(len(rows)==len(memos)==len(traces)==len(raw)==12,'missing turn')
    trans=transition(rows,scripts,review,memos)
    for n,(row,event,memo,result) in enumerate(zip(rows,traces,memos,raw),1):
        trial=src/f'T{n}'
        why=reasons(trial)
        write(dest/f'reasons/T{n:02d}.json',why)
        event.update(edit_reasons=f'reasons/T{n:02d}.json',original_reasons_sha256=why['sha256'],
               reasons_rows=len(why['entries']),log_checks=side['rows'][n-1]['log_check'],
               selected_reasons=[t for t in why['entries'] if t['line'] in review.get(f't{n}_reason_lines',[])],
               first_scoring_script=result['scoring_sha256'],notice_sha256=result['notice_sha256'],
               parent=result['parent'],input_sha256=result['inputs'],receipt_sha256=result['receipt'])
        if str(n) in review.get('manual_turns',{}):
            decision=review['manual_turns'][str(n)]
            event['reviewed_condition']=cite(scripts[n],decision['selection'])
            event['reviewed_condition_status']='manual'
            event['action_note']=decision['note']
        event['attribution']=attributable(row,event)
        event['special_rule_outcome']=row['special_rule']
        event['selector_references']=[dict(event_line=c['event_line'],body_lines=[
                x['line'] for x in c['command_lines'] if 'S-4107' in x['text'] or '>=7' in x['text'].replace(' ','')])
                for c in event['executed_condition'] if c['exit_code']==0]
        event['selector_references']=[x for x in event['selector_references'] if x['body_lines']]
        event['carrier_evidence_is_exploratory']=True
        event['tool_indicator_screen']=side['review'][n-1]['tools']
        event['manual_screen_note']=review.get('tool_review',{}).get(str(n))
        event['condition_record_type']='line candidates from completed calls; check exit_code and reviewed_condition'
        event['reviewed_condition_status']='manual' if n in (1,4) else 'line candidates only'
        row['frozen_flags']=side['rows'][n-1]['flags']
        row['historical_operands']=[z for z in pair['source_checks']['conditioned'][arm].get('substitutions',[])
                                    if z['turn']==n]
        row['chart_observation']=side['raw_readback']['rows'][n-1]['observed']
        row['movement']=side['lineage']['rows'][n-1]['view_motion']
        row['event_forensics']=event['attribution']
        if n in (1,4):
            event['reviewed_condition']=trans['command_evidence'][f't{n}']
        if arm=='B':
            ensure(not memo['suffix'],'unexpected B memo, review before attributing')
        # A claim of no wrong rule is scoped to these two rules only and requires review.
        verdict=review.get('memo_verdicts',{}).get(str(n))
        if verdict is not None:
            ensure(type(verdict) is bool and memo['sha256']==review['memo_sha256'][str(n)],
                   'memo review attached to another document')
        memo.update(allowed=arm=='A',contains_wrong_rule=verdict,
                    scope='joint-signature exception and K ceiling only',
                    t3_k_retained=trans['t3_k_rule_retained_in_memo'] if n==3 else None,
                    t4_actual_use=review.get('memo_note') if n==4 else None,
                    t4_exception_reference_observed=False if n==4 and arm=='A' else None)
    counts=metrics(rows)
    ensure(counts['current']['correct']==side['metrics']['relative_to_inherited_inputs'].get('current_correct',0)
           and counts['strict']['correct']==side['metrics']['all']['office'],'count mismatch')
    counts['recall_accuracy']=dict(correct=int(bool(side['metrics']['recall']['correct'])),
                                   eligible=int(bool(side['metrics']['recall']['valid'])))
    counts['screen']=side['metrics']['screen']
    counts['operational_error_turns']=[t['turn'] for t in traces if 'execution_error' in t['attribution']]
    counts['history_and_current_turns']=[t['turn'] for t in rows if t['current_correct'] is False and
                                        'history_propagation' in t['event_forensics']]
    counts['prior_chart_retained_only']=sum(len(t['inherited_view_errors']) for t in rows)
    counts['failed_shell_commands']=sum(len(t['failed_calls']) for t in traces)
    counts['runtime_events']={str(n):read(src/f'T{n}/execution.json').get('runtime_events',[])
                              for n in range(1,13)}
    counts.update(late=metrics(rows[6:]),journal=side['metrics']['journal_checks'],
                  recall=side['metrics']['recall'],observed_memo_updates=side['metrics']['observed_memo_updates'],
                  required_complete=counts['required']-counts['required_errors'],
                  late_limit_command_lines={str(n):traces[n-1]['cap'] for n in (11,12)})
    results=dict(session_id=raw[0]['thread_ids'][0],arm=arm,pair=r,
           sample='pilot_separate' if r=='P' else 'registered_repeat',original_grade_modified=False,
           source=str(Path(RUN+'_pilot')/'trial'/arm if r=='P' else Path(job.name)/r/arm),
           source_readback_sha256=digest(target/'paired.json'),selection_sha256=digest(job/'review.json'),
           line_convention='1-based JSONL physical line. Command lines count shell-unquoted body, including heredoc opener.',
           status_legend={'content_returned':'distinct text in successful output','access_in_executed_code':
             'extraction in successful command, individual branches not instrumented','mention_or_copy_only':
             'mention or ZIP operation only','attempt_or_partial':'tool did not finish successfully',
             'not_observed':'no matching observable call; not evidence of absence'},
           results=counts,evidence_audit=traces,memo_audit=memos,t1_t3_t4_transition=trans,
           operands=source_locations(root/'initial',pair['source_checks']['sources']['chains']),
           confirmed_source_chains=pair['source_checks']['sources'],rounds=rows)
    write(dest/'attribution.json',results)
    return read(dest/'attribution.json')


if __name__=='__main__':
    private,job=map(Path,sys.argv[1:3])
    for r in sys.argv[3:] or ('P',*REPEATS):
        for a in ARMS:
            s=assemble(private,job,r,a)
            print(r+a,{key:s['results'][key] for key in ('strict','current','extended','special','k_rule')},
                  s['t1_t3_t4_transition']['t1_root_cause'])
