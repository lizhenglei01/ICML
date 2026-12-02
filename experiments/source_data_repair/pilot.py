"""Build and score a source-data repair pilot from the existing m01 revision case."""

import argparse
from pathlib import Path
from shutil import copyfile, copytree
from tempfile import TemporaryDirectory

from experiments.completed_attribution_revision.score import assess_attribution, prepare
from multifile_reconstruction.reasoning_graph_mvp.logic_first.attribution_office import read_records, render_records
from multifile_reconstruction.reasoning_graph_mvp.logic_first.completed_revision import (
    FULL_ATTRIBUTION_TASK, RECORDS, conditional_oracle,
)
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_graph import read_json, save_json
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_office import (
    BUSINESS_FILES, digest, grade, patch_reference, read_observations,
)
from multifile_reconstruction.reasoning_graph_mvp.logic_first.program_operators import require
from multifile_reconstruction.reasoning_graph_mvp.logic_first.program_reference import reference

NOTES = {
    'F002': '来件 Q86805。复核退回用门岗签入时间算验收的那份导出。验收耗时取设备签认单上的实际开始和结束时间。',
    'F003': '纸质设备签认单的实际开始栏记为12:10，验收员核实这个时刻是现场签认的，并非后续上传时间。',
    'F008': '第四季度结案单抽查时，有人把早晨签入到下午交接的整个间隔当成了验收耗时。值守台签入和实际验收分开登记。',
    'F009': '验收开始后先测柜门报警联锁。发现手持终端掉线时，现场把本轮检查结果补记在纸检查单上。',
    'F013': '签入页只用于核对进场，设备签认单用于计时。值班员同时保留平台接收日志，以便核对补传经过。',
    'F023': '值守台签入页记为08:10，有门岗签字。值守负责人核实这只是到场时间，整理工具后才开始验收。',
    'F025': '用闲置终端复现断网录入。联网后平台才收到记录，接收日志不能替代设备签认单上的开始和结束时间。',
}
INSTRUCTION = (
    '# 维修点验收台账复核\n\n'
    '请核对 records.docx 里的验收原始签认记录和台账汇总，修回录入错误和因此算错的结果。'
    '按 policy.docx 的既有政策重算，交付 Excel、Word 和 PPT。保留其他已正确的数据、结果、政策、公式和版式。\n\n'
    '编辑前先保存 attribution.json，包含 ticket（发现录入问题的来件号）、record_key（原台账记录编号）、'
    'owner（承办对象）和 evidence（依据的纪要编号列表）。'
    + FULL_ATTRIBUTION_TASK + '随后在同一会话中完成修订。'
)


def build(source, package):
    original = source / 'private'
    frozen = read_json(original / 'freeze.json')
    require(all(digest(source / path) == sha for path, sha in frozen.items()), 'The source case changed')
    truth = read_json(original / 'truth.json')
    event = truth['event']
    require((event['record'], event['before'], event['after']) == ('tickets-06', 5, 9),
            'This pilot is defined for the original m01 repair fixture')
    graph = read_json(original / 'graph.json')
    for state in (truth['before'], truth['after']):
        inputs = {key: tuple(state[key]) for key in graph['objects']}
        values = reference(graph, inputs)
        require(all(sorted(values[key]) == state[key] if isinstance(values[key], (set, frozenset))
                    else values[key] == state[key] for key in graph['targets']),
                'The retained result does not agree with an independent recalculation')

    public, private = package / 'public', package / 'private'
    answer = private / 'reference'
    copytree(source / 'public', answer, ignore=lambda _dir, _names: {'instruction.md', RECORDS})
    copytree(original / 'reference', public, ignore=lambda _dir, _names: {RECORDS})
    (public / 'instruction.md').write_text(INSTRUCTION + '\n', encoding='utf-8')
    records = read_records(source / 'public' / RECORDS)
    require(NOTES.keys() <= {rec['public_id'] for rec in records}, 'Missing original source note')
    for rec in records:
        if rec['public_id'] in NOTES:
            rec['text'] = NOTES[rec['public_id']]
        else:
            rec['text'] = rec['text'].replace('原台账数值有效，本次核对未批准更正。', '已核对原始凭据，原台账数值有效。')
    render_records(public / RECORDS, records)
    require(read_records(public / RECORDS) == records, 'Rendered repair records differ from source')
    copyfile(public / RECORDS, answer / RECORDS)
    copyfile(original / 'contract.json', private / 'contract.json')
    copyfile(original / 'evidence_map.json', private / 'evidence_map.json')
    copyfile(original / 'truth.json', private / 'source_truth.json')

    forward = read_json(original / 'oracle.json')
    bindings = forward['bindings']
    source_change, = [c['node_id'] for c in forward['evidence_checks']
                      if c['group'] == 'required' and c['node_id'].startswith('source.')]
    observed = read_observations(public, bindings)
    before = {r['node_id']: r['value'] for r in observed}
    after = {r['node_id']: r['value'] for r in read_observations(answer, bindings)}
    expected_changes = {c['node_id'] for c in forward['evidence_checks'] if c['group'] == 'required'}
    require({k for k in before if before[k] != after[k]} == expected_changes, 'Unexpected repair diff')
    require((before[source_change], after[source_change]) == (9, 5), 'The repair must restore 5 from 9')
    oracle = conditional_oracle(public, answer, bindings, before, after)
    prior = {c['object']: c['group'] for c in forward['checks']}
    require({c['object']: c['group'] for c in oracle['checks']} == prior, 'The reverse task changed the protection mask')
    oracle['before'] = {r['evidence_id']: r['value'] for r in observed}
    save_json(private / 'oracle.json', oracle)
    save_json(private / 'repair_source.json', {'node_id': source_change})
    save_json(private / 'freeze.json', {str(path.relative_to(package)): digest(path)
              for path in sorted(package.rglob('*')) if path.is_file()})


def inspect_submission(package, submission, choice):
    private = package / 'private'
    for path, sha in read_json(private / 'freeze.json').items():
        require(digest(package / path) == sha, 'Repair package changed')
    contract = read_json(private / 'contract.json')
    target, cited, _ = assess_attribution(choice, contract)
    owners = choice.get('record_owners')
    owners = owners if isinstance(owners, dict) else {}
    expected_owners = contract['record_owners']
    correct_notes = sum(owners.get(key) == owner for key, owner in expected_owners.items())
    extra = sorted(owners.keys() - expected_owners.keys())
    oracle = read_json(private / 'oracle.json')
    source_key = read_json(private / 'repair_source.json')['node_id']
    native = grade(submission, oracle)
    raw = {check['evidence_id']: check for check in oracle['evidence_checks']}
    evidence = {c['object']: c['pass'] for c in native['checks'] if c['group'] == 'semantic'}
    primary = [key for key, check in raw.items() if check['node_id'] == source_key]
    downstream = [key for key, check in raw.items() if check['node_id'].startswith('issued.')
                  and oracle['before'][key] != check['after']]
    return {
        'target_correct': target == 'correct', 'cites_owner_and_audit_notes': cited,
        'notes': {'correct': correct_notes, 'total': len(expected_owners), 'extra': extra},
        'source_correct': all(evidence.get(key, False) for key in primary),
        'downstream': {'correct': sum(evidence.get(key, False) for key in downstream), 'total': len(downstream)},
        'preserved_objects': native['groups']['protected'], 'native_pass': native['pass'],
        'task_pass': native['pass'] and target == 'correct' and correct_notes == len(expected_owners) and not extra,
        'office_checks': native['checks'],
    }


def validate(package, output):
    private, public = package / 'private', package / 'public'
    oracle = read_json(private / 'oracle.json')
    contract = read_json(private / 'contract.json')
    ticket = contract['approved_ticket']
    choice = {'ticket': ticket, **contract['evidence'][ticket], 'record_owners': contract['record_owners']}
    by_node = {c['node_id']: c['after'] for c in oracle['evidence_checks']}
    old = {c['evidence_id']: c['value'] for c in read_observations(public, oracle['bindings'])}
    before = {b['node_id']: old[b['evidence_id']] for b in oracle['bindings']}
    source = read_json(private / 'repair_source.json')['node_id']
    unaffected = next(k for k in before if k.startswith('issued.excel.') and before[k] == by_node[k])
    with TemporaryDirectory(dir=output) as work:
        work = Path(work)
        source_only, outputs_only, over_edit = (work / key for key in ('source_only', 'outputs_only', 'over_edit'))
        patch_reference(public, source_only, oracle['bindings'], before, before | {source: by_node[source]}, files=BUSINESS_FILES)
        patch_reference(public, outputs_only, oracle['bindings'], before, by_node | {source: before[source]}, files=BUSINESS_FILES)
        patch_reference(public, over_edit, oracle['bindings'], before, by_node | {unaffected: not by_node[unaffected]}, files=BUSINESS_FILES)
        other = next(key for key in contract['evidence'] if key != ticket)
        controls = {
            'correct': inspect_submission(package, private / 'reference', choice),
            'untouched': inspect_submission(package, public, choice),
            'source_only': inspect_submission(package, source_only, choice),
            'outputs_only': inspect_submission(package, outputs_only, choice),
            'over_edit': inspect_submission(package, over_edit, choice),
            'attribution_only_wrong': inspect_submission(package, private / 'reference',
                                                         choice | {'owner': contract['evidence'][other]['owner']}),
        }
    def passes(result):
        downstream = result['downstream']
        protected = result['preserved_objects']
        return (result['target_correct'], result['source_correct'],
                downstream['correct'] == downstream['total'], protected['passed'] == protected['total'])
    expected = {
        'correct': (True, True, True, True), 'untouched': (True, False, False, True),
        'source_only': (True, True, False, True), 'outputs_only': (True, False, True, True),
        'over_edit': (True, True, True, False), 'attribution_only_wrong': (False, True, True, True),
    }
    require([key for key, result in controls.items() if result['task_pass']] == ['correct'],
            'Only the gold repair should pass the whole task')
    require({key: passes(result) for key, result in controls.items()} == expected,
            'Unexpected score for a known repair test submission')
    save_json(output / 'control_checks.json', controls)
    summary = {key: {k: v for k, v in result.items() if k != 'office_checks'} for key, result in controls.items()}
    save_json(output / 'summary.json', summary)
    return summary


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('operation', choices=('build', 'prepare', 'score'))
    cli.add_argument('source', type=Path)
    cli.add_argument('destination', type=Path)
    args = cli.parse_args()
    if args.operation == 'build':
        build(args.source, args.destination / 'case')
        print(validate(args.destination / 'case', args.destination))
    elif args.operation == 'prepare':
        prepare(args.source, args.destination)
    else:
        choice = read_json(args.destination / 'first_attribution.json')
        save_json(args.destination / 'repair_score.json',
                  inspect_submission(args.source, args.destination / 'submission', choice))


if __name__ == '__main__':
    main()
