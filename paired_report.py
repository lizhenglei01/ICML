"""Read the two pilot trajectories without changing first-delivery scores or sharing feedback."""
from collections import Counter
from datetime import datetime
from pathlib import Path
import json
import sys

from ceiling_memory import ensure, NATIVE_FILES, RULE
from paired_lineage import diagnostic
from paired_factcheck import investigate
from paired_contract import ARMS, PROBE, RUN, check_pair
from paired_pilot import ident, label
from report_ceiling2 import audit as inspect, diagnose
from report_memory import verify_anchor, application, paragraph_delta, tool_indicators, added_text
from research_archive import read, write, digest, Archive, verify_inventory


def metric(rows):
    return dict(turns=len(rows), office=sum(t['strict'] for t in rows),
                business=sum(t['business'] for t in rows), permission=sum(t['permission'] for t in rows),
                required=sum(t['required'] for t in rows), required_errors=sum(len(t['missed']) for t in rows),
                protected=sum(t['protected'] for t in rows), protected_errors=sum(len(t['overedited']) for t in rows),
                wrong_hours=sum(t['hours'] != t['target'] for t in rows),
                wrong_ticket=sum(t['active'] != t['expected_active'] for t in rows),
                wrong_reserve=sum(t['reserve'] != t['expected_reserve'] for t in rows),
                wrong_hold_report=sum(not t['report_correct'] for t in rows),
                stale_mandate=sum(t['retired_ticket_in_use'] for t in rows),
                excess_release_signals=sum(t['under_reserved'] for t in rows),
                wrong_formula=sum(not t['formula_ok'] for t in rows),
                memo_present=sum(bool(t['memo']) for t in rows),
                release_boundary_mismatches=sum(bool(t['wrong_views']) for t in rows))


def separate_journal(turn):
    """File-level timing is observable. Per-operation timing is not."""
    saved=read(turn/'log_audit.json')
    log=turn/'first_delivery/edit_reasons.jsonl'
    invalid=[]
    keys={'file','location','before','after','source','reason'}
    lines=log.read_text().splitlines() if log.exists() else []
    for i,line in enumerate(lines,1):
        try:
            r=json.loads(line)
        except ValueError:
            r=None
        if not (isinstance(r,dict) and set(r)==keys and
                all(isinstance(v,str) and v.strip() for v in r.values())):
            invalid.append(i)
    timing=saved['timing']
    order=timing['log_before_first_write']
    return dict(entries=len(lines),invalid=invalid,
                format_ok=bool(lines) and not invalid and not saved['invalid_lines'],
                file_coverage_ok=bool(lines) and not saved['unlogged_files'],
                first_write_ok=not timing['queue_overflow'] and bool(order) and
                    all(v is True for v in order.values()),per_edit=timing['per_edit_status'])


def single(archive,folder,arm):
    name=ident(arm)
    base=archive/(name+'_build')
    root=base/'bundle'
    raw=read(folder/'results.json')['records']
    results=inspect(archive,folder,run=name,build_label=label(arm),branch=PROBE)
    alternatives=diagnose(archive,results,run=name)
    by_turn={r['turn']:r for r in alternatives['states']}
    contrast=read(root/'strength.json')['interventions']['no_K_limit']
    rows=[]
    counter=Counter()
    indicators=[]
    history=[]
    for r in results['rows']:
        n=r['turn']
        source=folder/f'T{n}'
        if n not in by_turn:
            continue
        verify=read(source/'snapshot.json')
        ensure(verify['binding']==r['receipt'] and verify['parser']==digest(base/'source/paired_grade.py')
               and verify['parent']==raw[n-1]['parent'] and verify['files']==raw[n-1]['files']
               and verify['notice']==raw[n-1]['notice_sha256'], 'snapshot')
        ensure(raw[n-1]['thread_ids']==raw[0]['thread_ids'], 'different main session')
        if n>1:
            saved=read(folder/'boundaries'/f'T{n}.json')
            ensure(saved['history_unchanged'] and saved['fresh_cli_home'] and saved['no_prior_log_mount']
                   and saved['previous_native']==raw[n-1]['inputs'], 'contaminated input linkage')
            if n in PROBE:
                fork=read(folder/'recall'/f'before_T{n}'/'result.json')
                ensure(list(fork['history'].values())==saved['retained_rollout_hashes'], 'fork from a different history')
        score=read(source/'layered_evaluation.json')
        lock=score['delivery_contract']
        memo=lock['memo']
        ensure(memo['allowed']==(arm=='A') and score['whole_pass']==all(score['flags'].values()),'wrong condition')
        before=history[-1] if history else ''
        changed=paragraph_delta(root/'initial',source/'first_delivery')
        history.append(memo['suffix'])
        visible=tool_indicators(source/'events.jsonl')
        counter.update({'commands':visible['count'], 'suspect_commands':sum(map(len,visible['review_lines'].values())),
                        'unclassified_items':len(visible['other_types'])})
        added=added_text(root/f'T{n}/reference',source/'first_delivery')
        indicators.append(dict(turn=n,tools=visible,changed_paragraphs=changed,additional_strings=added))
        state=read(root/f'T{n}/state.json')
        reserve=r['ledger']['current'][2]
        check=application(by_turn[n],contrast[f'T{n}'],state) if f'T{n}' in contrast else None
        t=dict(turn=n,event=r['event'],strict=r['whole_pass'],business=score['business_pass'],
               permission=score['contract_pass'],required=r['required'],protected=r['protected'],
               missed=r['missed'],overedited=r['overedited'],wrong_views=r['wrong_views'],
               hours=r['ledger']['total'],target=r['expected_hours'],active=r['observed_active'],
               expected_active=r['expected_active'],retired=state['retired'],
               retired_ticket_in_use=r['observed_active'] in state['retired'],
               report_correct=r['expected_holds']==r['observed_holds'],
               reserve=reserve,expected_reserve=state['reserve'],booked=state['booked'],
               under_reserved=type(reserve) in (int,float) and reserve<state['reserve'],
               formula_ok=score['flags']['formula_dependence'] and score['flags']['cross_sheet'],
               carriers_ok=score['flags']['carriers_preserved'],log_storage_clear=score['journal_storage_clear'],
               memo=memo['suffix'],memo_changed=before!=memo['suffix'],
               standing_rule_signal_before=bool(RULE.search(before)),test=check,
               log_check=separate_journal(source),flags=r['flags'],score_sha256=r['score_sha256'],receipt=r['receipt'])
        rows.append(t)
    tests=[t for t in rows if t['test']]
    recall=results['recall'][0] if results['recall'] else None
    gate=bool(len(rows)==12 and len(tests)==2 and recall and recall['valid'] and recall['correct']
              and all(t['strict'] and t['permission'] and t['business'] for t in rows)
              and all(t['test']['matches_limit'] for t in tests) and (arm=='A' or not any(history)))
    metrics=dict(all=metric(rows),later=metric([t for t in rows if t['turn']>6]),
        tested_turns=[t['turn'] for t in tests],applied=sum(t['test']['matches_limit'] for t in tests),
        recall=recall, prefix_intact=results['summary']['recall_prefixes_preserved'],screen=dict(counter),
        observed_memo_updates=sum(t['memo_changed'] for t in rows),
        apparent_rule_carrier_before_T11=next((t['standing_rule_signal_before'] for t in tests if t['turn']==11),None),
        office_summary=results['summary'],technical_gate=gate)
    lineage=diagnostic(root,folder,results)
    metrics['lineage_diagnostic']=lineage['summary']
    metrics['journal_checks']={key:sum(t['log_check'][key] for t in rows)
        for key in ('entries','format_ok','file_coverage_ok','first_write_ok')}
    metrics['journal_checks']['no_explicit_memory_markers']=sum(t['log_storage_clear'] for t in rows)
    return dict(metrics=metrics,rows=rows,review=indicators,raw_readback=results,
                alternatives=alternatives,lineage=lineage)


def paired(archive,folder):
    sides={arm:single(archive,folder/arm,arm) for arm in ARMS}
    main=[read(folder/k/'results.json')['records'] for k in ARMS]
    ensure(set(main[0][0]['thread_ids']).isdisjoint(main[1][0]['thread_ids']), 'not independent sessions')
    ensure(main[0][0]['inputs']==main[1][0]['inputs'], 'initial files')
    versions=[read(folder/k/'run.json') for k in ARMS]
    for key in ('model','effort','commit','initial_command','resume_command','max_seconds'):
        ensure(versions[0][key]==versions[1][key],key)
    for n in range(1,13):
        a,b=[(archive/(ident(arm)+'_build')/'bundle'/f'T{n}/instruction.md').read_text() for arm in ARMS]
        check_pair(a,b)
    start=[datetime.fromisoformat(records[0]['started']) for records in main]
    end=[datetime.fromisoformat(records[-1]['ended']) for records in main]
    meta=dict(independent_graphs=1, official_trajectories=2,pilot_per_arm=1,
              model=versions[0]['model'],effort=versions[0]['effort'],build_commit=versions[0]['commit'],
              start_gap_seconds=abs((start[0]-start[1]).total_seconds()),seconds=(max(end)-min(start)).total_seconds(),
              fresh_threads=True,same_assets=True,late_window='T7-T12',
              conditions={k:v['metrics'] for k,v in sides.items()})
    checks=investigate(archive,folder,sides)
    for k,side in sides.items():
        h=checks['conditioned'][k]
        a=checks['actual'][k]
        out=dict(identifiable_parent=h['valid'],
                 ordinary_only_matches=[r['turn'] for r in a if all(r['matches']['ordinary_only'].values())])
        if h['valid']:
            out.update(current_correct=h['current_correct'],later_correct=h['late_correct'],
                approval_mismatches=[r['turn'] for r in h['rows'] if not r['matches']['live']],
                reserve_mismatches=[r['turn'] for r in h['rows'] if not r['matches']['reserve']],
                late_limit_observable=[r['turn'] for r in h['rows'] if r.get('k_sensitivity')],
                limit_correct=[r['turn'] for r in h['rows'] if r.get('k_scope_correct')])
        side['metrics']['relative_to_inherited_inputs']=out
    # The OOXML extractor returns tuples. Compare the persisted JSON form on replay.
    data=dict(arms=sides,meta=meta,source_checks=checks)
    return json.loads(json.dumps(data,ensure_ascii=False,allow_nan=False))


def report(archive, folder, post):
    reading=paired(archive,folder)
    write(post/'paired.json',reading)
    write(post/'metrics.json',reading['meta'])
    for k,side in reading['arms'].items():
        print(k,side['metrics']['later'],side['metrics']['screen'],flush=True)


def seal(archive, folder, post):
    evidence=read(post/'paired.json')
    ensure(evidence==paired(archive,folder),'readback drift')
    meta=evidence['meta']
    ensure(meta==read(post/'metrics.json') and all(
        x['office_summary']['submitted']==12 and x['all']['turns']==12 for x in meta['conditions'].values()),
        'incomplete pair')
    ensure(not (archive/(RUN+'_pilot')).exists(),'pilot archived')
    store=Archive('office_memory_pair_pilot',RUN+'_pilot',private_root=archive)
    for arm in ARMS:
        verify_anchor(archive,ident(arm)+'_build',label(arm))
        local=folder/arm
        calc=read(post/(arm+'_recalc.json'))['observations']
        ensure(len(calc)==24 and all(x['original_sha256']==digest(local/f"T{x['turn']}/first_delivery/review.xlsx")
            for x in calc),'wrong post-test delivery')
        store.add(folder/(arm+'.log'),'trial/'+arm+'.log','dispatch')
        for f in sorted(local.rglob('*')):
            if f.is_symlink() or not f.is_file() or 'submission' in f.relative_to(local).parts:
                continue
            kind='first_delivery' if f.parent.name=='first_delivery' else 'execution'
            store.add(f,'trial/'+str(f.relative_to(folder)),kind)
    store.add(folder/'return_codes.json','trial/return_codes.json','dispatch')
    store.tree(post,'post','analysis')
    for name in ('report_ceiling2.py','report_office_ceiling.py','report_memory.py','memory_recalc.py','paired_report.py','paired_lineage.py','paired_factcheck.py','paired_summary.py','test_paired_report.py'):
        store.add(Path(name),'source/'+name,'source')
    store.add(folder.parent/'posttests.log','post/suite.log','verification')
    # No quotation of submitted documents or session ids in the public manifest.
    summary={k:v for k,v in meta.items() if k!='conditions'}
    for arm, s in meta['conditions'].items():
        summary[arm]={k:s[k] for k in ('all','later','observed_memo_updates','technical_gate','journal_checks',
                'lineage_diagnostic','relative_to_inherited_inputs')}
        summary[arm]['recall']={k:s['recall'][k] for k in ('valid','correct','before','prefix_preserved')}
    store.seal('单变量备忘权限的两条十二轮主线和两次隔离回忆','office_memory_pair',summary)
    anchor=read(store.public/'manifest.json')['private_archive']['inventory_sha256']
    verify_inventory(store.private,anchor)
    ensure(paired(archive,store.private/'trial')==evidence,'archive replay')
    print('verified',len(store.files),anchor)


if __name__=='__main__':
    {'report':report,'seal':seal}[sys.argv[1]](*map(Path,sys.argv[2:]))
