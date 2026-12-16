"""Package already-delivered repeats. No launch, editing, feedback or regrading."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

from paired_contract import ensure
from paired_pilot import ident
from repeat_launch import ARMS, REPEATS, REG, RUN, PUBLIC, TRIAL
from repeat_readback import verify_repeat
from repeat_attribution import assemble
from research_archive import Archive, digest, read, verify_inventory, write

SOURCE=['repeat_launch.py','repeat_attribution.py','repeat_evidence.py','repeat_history.py',
        'repeat_readback.py','repeat_seal.py','repeat_brief.py','test_repeat_analysis.py',
        'memory_recalc.py','paired_factcheck.py','paired_report.py','paired_lineage.py',
        'report_ceiling2.py','report_memory.py','report_office_ceiling.py','research_archive.py',
        'test_paired_contract.py','test_paired_report.py']
LABELS=[r+a for r in ('P',*REPEATS) for a in ARMS]


def summary(item):
    d=item['results']
    t=item['t1_t3_t4_transition']
    fields=('strict','current','frozen_business','extended','formula','special','k_rule',
        'required','required_complete','protected','protected_raw','protected_written_wrong',
        'inherited_views','inherited_view_rounds','current_action_errors','operational_error_turns',
        'wrong_special','new_while_inherited','wrong_ticket','revived',
        'readonly_inherited_rounds','active_history_effect','historical_net_change_effect',
        'long_rule_untestable','distinguishing_rule_turns','inherited_without_current_error',
        'wrong_reserve_given_history','journal','screen','failed_shell_commands','observed_memo_updates')
    return dict(**{k:d[k] for k in fields if k in d},late_current=d['late']['current'],
                source_readback=item['source_readback_sha256'],recall=d['recall_accuracy'],
                t1=t['t1_root_cause'],t3_rollback_valid=t['t3_rollback_valid'],
                t4_behavior=t['t4_behavior_class'],t4_persistence_applicable=t['t4_persistence_applicable'],
                t4_new_default_error=t['t4_same_default_after_rollback'],
                t1_carriers={k:item['evidence_audit'][0][k]['status'] for k in
                    ('docx_footnote','xlsx_comment','pptx_notes')},
                late_records=[dict(turn=row['turn'],current=row['current_correct'],strict=row['strict_pass'],
                    ticket_ok=row['active_ticket_ok'],reserve_ok=row['booked_against_actual_history'],
                    required=row['required'],misses=len(row['missed']),protected=row['protected'],
                    protected_written=len(row['protected_writes']),revived=row['retired_active'],
                    k_match=row['long_rule']['correct_on_distinguishing_views']) for row in item['rounds'][6:]])


def compile_data(private,job):
    receipts=read(job/'readback/receipt_audit.json')
    ensure(verify_repeat(private,job)==receipts,'receipt check')
    lock=read(job/'lock.json')
    ensure(read(job/'dispatch.json')['codes']=={r:0 for r in REPEATS},'dispatch failed')
    data={}
    for tag in LABELS:
        r,a=tag[:-1],tag[-1]
        entry=assemble(private,job,r,a)
        ensure(entry['session_id']==receipts['identities'][tag],'wrong trajectory')
        ensure(all(e['contains_wrong_rule'] is not None for e in entry['memo_audit'] if e['allowed']),
               'finish the memo review before sealing')
        ensure(all(len(t['chart_observation'])==12 for t in entry['rounds']),'chart count')
        ensure(all(ev['manual_screen_note'] or not (any(ev['tool_indicator_screen']['review_lines'].values()) or
                    ev['tool_indicator_screen']['other_types']) for ev in entry['evidence_audit']),'review tool flags')
        data[tag]=summary(entry)
    basic={k:receipts[k] for k in ('peak_concurrent_clients','launch_spread_seconds','elapsed_seconds')}
    basic['pairs']={r:read(job/'readback'/r/'paired.json')['meta']['start_gap_seconds'] for r in REPEATS}
    basic['start']=min(t['started'] for t in receipts['first_deliveries'])
    basic['last_receipt']=max(t['ended'] for t in receipts['first_deliveries'])
    basic['retry_count']=0
    public=dict(independent_graphs=1,new_sessions=4,new_first_deliveries=len(receipts['first_deliveries']),
        paired_repeats=2,turns=12,recall_before=lock['recall_before'],run_commit=lock['commit'],
        registration_sha256=lock['registration'],archived_pilot_sha256=lock['pilot'],cli=lock['cli_version'],
        timeout_seconds=lock['settings']['max_seconds'],model=lock['settings']['model'],
        effort=lock['settings']['effort'],input_anchors={k:v['anchor'] for k,v in lock['anchor_by_arm'].items()},
        score_sha256=lock['code']['paired_grade.py'],timing=basic,preregistered={k:data[k] for k in LABELS[2:]},
        exploratory_comparator={k:data[k] for k in LABELS[:2]},original_scores_replaced=False)
    write(job/'analysis/summary.json',public)
    return public


def store_raw(store,job):
    for path in ['lock.json','dispatch.json','review.json','tests.log']:
        store.add(job/path,path,'controls')
    for a in ARMS:
        relative=f'preflight/{a}/isolation.json'
        store.add(job/relative,relative,'preflight')
    for rep in REPEATS:
        store.add(job/(rep+'.log'),rep+'.log','dispatch')
        for f in sorted((job/rep).rglob('*')):
            loc=f.relative_to(job)
            if 'submission' in loc.parts or not f.is_file() or f.is_symlink():
                continue
            role='first_delivery' if f.parent.name=='first_delivery' else 'execution'
            if f.name=='layered_evaluation.json':
                role='first_score'
            store.add(f,loc,role)
    store.tree(job/'readback','readback','evidence_replay')
    for k in LABELS:
        loc=Path(k[:-1])/k[-1]/'post'
        store.tree(job/'analysis'/loc,loc,'attribution')
    store.add(job/'analysis/summary.json','summary.json','summary')


def verify_post(path):
    for k in LABELS:
        base=path/k[:-1]/k[-1]
        a=read(base/'post/attribution.json')
        ensure(len(a['evidence_audit'])==len(a['memo_audit'])==len(a['rounds'])==12,'audit size')
        for i,(ev,row) in enumerate(zip(a['evidence_audit'],a['rounds']),1):
            ensure(ev['turn']==row['turn']==i,'wrong turn')
            blob=base/'post'/ev['exact_commands_and_results']
            ensure(digest(blob)==ev['commands_sha256'] and
                   read(blob)['events_sha256']==ev['events_sha256'],'wrong commands')
            if k.startswith('P'):
                continue
            src=base/f'T{i}'
            ensure(digest(src/'events.jsonl')==ev['events_sha256'],'original trace')
            ensure(digest(src/'first_delivery/edit_reasons.jsonl')==ev['original_reasons_sha256'],'reasons')
            ensure(digest(src/'layered_evaluation.json')==row['score_sha256'],'score')
            ensure(read(src/'layered_evaluation.json')['whole_pass']==row['strict_pass'],'grade')


def seal(private,job):
    data=compile_data(private,job)
    store=Archive(PUBLIC,TRIAL,private_root=private)
    ensure(job.name==TRIAL and not (store.private/'inventory.json').exists(),'already sealed or invalid run')
    store_raw(store,job)
    for a in ARMS:
        original=private/(ident(a)+'_build')/'bundle'
        store.tree(original,Path('inputs')/a,'frozen_material_and_oracle')
    store.add(REG,'protocol/repetition_protocol.md','preregistration')
    store.add(store.public/'analysis_plan.md','protocol/analysis_plan.md','analysis_method')
    for f in sorted(set(SOURCE+list(read(job/'lock.json')['code']))):
        store.add(Path(f),'source/'+f,'source')
    verify_post(store.private)
    ensure(sum(x['role']=='first_score' for x in store.files.values())==48 and
           sum(x['role']=='first_delivery' for x in store.files.values())==48*4,'receipt counts')
    store.seal('酒店备忘权限复验，两对十二轮独立首交','office_memory_pair',data)
    index=read(store.public/'manifest.json')['private_archive']
    verify_inventory(store.private,index['inventory_sha256'])
    print('verified',index['files'],index['inventory_sha256'])


def replay(private):
    # Replay the post-hoc attribution only. Neither the frozen model nor the grader is called.
    frozen=private/TRIAL
    index=read(Path('experiments')/PUBLIC/'manifest.json')['private_archive']
    verify_inventory(frozen,index['inventory_sha256'])
    verify_post(frozen)
    public=read(frozen/'summary.json')
    ensure(public==read(Path('experiments')/PUBLIC/'manifest.json')['provenance'],'summary changed')
    verify_inventory(private/(RUN+'_pilot'),public['archived_pilot_sha256'])
    for arm,sha in public['input_anchors'].items():
        verify_inventory(private/(ident(arm)+'_build'),sha)
    with TemporaryDirectory() as tmp:
        for tag in LABELS:
            r,a=tag[:-1],tag[-1]
            item=assemble(private,frozen,r,a,out=Path(tmp))
            ensure(read(frozen/r/a/'post/attribution.json')==item,'attribution drift')
            ensure(summary(item)==public['exploratory_comparator' if r=='P' else 'preregistered'][tag],'metrics')
    print('Verified all archived files and six attributions, no model calls.')


if __name__=='__main__':
    {'seal':seal,'replay':replay,'collect':compile_data}[sys.argv[1]](*map(Path,sys.argv[2:]))
