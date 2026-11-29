"""Create matched evidence, policy, and edit-scope trials from unified Office cases."""
from __future__ import annotations

import argparse
from calendar import monthrange
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path
import random
from shutil import copy2, copytree
from tempfile import TemporaryDirectory

from docx import Document

from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_office import grade, native_controls
from multifile_reconstruction.reasoning_graph_mvp.logic_first.program_graph import evaluate
from multifile_reconstruction.reasoning_graph_mvp.logic_first.program_operators import OPERATORS
from multifile_reconstruction.reasoning_graph_mvp.logic_first.program_reference import reference
from multifile_reconstruction.reasoning_graph_mvp.logic_first.unified_office import publication_status
from policy_presentation_eval import revise_word
from research_archive import digest, read, write


VARIANT_HINTS = {
    'A': frozenset(),
    'B': frozenset({'amendment'}),
    'C': frozenset({'policy'}),
    'D': frozenset({'scope'}),
    'E': frozenset({'amendment', 'policy'}),
    'F': frozenset({'amendment', 'policy', 'scope'}),
}
VARIANTS = tuple(VARIANT_HINTS)
NATIVE = ('review.xlsx', 'policy.docx', 'briefing.pptx')
SUPPORT = ('amendments.docx', 'standards.docx', 'register.docx',
           'record_01.xlsx', 'record_02.docx', 'record_03.pptx')


def published(graph, state):
    roster, *scalars = graph['targets']
    return [sorted(state[roster]), *(str(round(Fraction(state[key]), 4)) for key in scalars)]


def independently_evaluate(graph, sources):
    state = evaluate(graph, sources)
    if state != reference(graph, sources):
        raise ValueError('Independent SQLite execution disagrees with the candidate')
    return state


def apply(sources, event, value):
    rows = list(sources[event['source']])
    index, field = event['record_index'], event['field']
    rows[index] = {**rows[index], field: value}
    return {**sources, event['source']: tuple(rows)}


def event_alternatives(graph, sources, event, state):
    spec = next(item for item in graph['objects'][event['source']]['fields'] if item['id'] == event['field'])
    domain = range(spec['min'], spec['max'] + 1, spec['step'])
    prior = event['before']
    nearby = (prior + i * spec['step'] for i in range(-12, 13))
    spread = (domain[i * (len(domain) - 1) // 19] for i in range(20))
    result, expected = [], published(graph, state)
    for value in dict.fromkeys((prior, *nearby, *spread)):
        if value not in domain or value == event['after']:
            continue
        try:
            candidate = independently_evaluate(graph, apply(sources, event, value))
        except (ArithmeticError, KeyError, ValueError):
            continue
        outputs = published(graph, candidate)
        if outputs != expected:
            result.append({'value': value, 'outputs': outputs})
        if len(result) == 3:
            return result
    raise ValueError('Could not prove three invalid amendments change a publication result')


def policy_candidates(graph, state):
    for index, rule in reversed(list(enumerate(graph['productions']))):
        op, params = rule['op'], rule['program_parameters']
        rows = state[rule['inputs'][0]]
        if op == 'FILTER_NUM':
            values = sorted({Fraction(row[params['field']]) for row in rows})
            values = sorted(values, key=lambda val: abs(val - Fraction(params['threshold'])))
            for value in values:
                if value != Fraction(params['threshold']):
                    yield index, {**rule, 'program_parameters': {**params, 'threshold': str(value)}}
        elif op == 'TOP_K':
            for size in range(1, len(rows) + 1):
                if size != params['k']:
                    yield index, {**rule, 'program_parameters': {'k': size}}
        elif op == 'ARGMAX':
            yield index, {**rule, 'op': 'RANK', 'program_parameters': {**params, 'order': 'DESC'}}


def competing_policy(graph, sources, state, authored_policy):
    expected = published(graph, state)
    for index, rule in policy_candidates(graph, state):
        if rule['output'] not in authored_policy:
            continue
        rules = [*graph['productions']]
        rules[index] = rule
        try:
            other = independently_evaluate({**graph, 'productions': rules}, sources)
        except (ArithmeticError, KeyError, ValueError):
            continue
        if published(graph, other) != expected:
            return index, rule, published(graph, other)
    raise ValueError('Could not find an incompatible alternative policy')


def doc_table(doc, header, rows):
    table = doc.add_table(rows=0, cols=len(header))
    table.style = 'Table Grid'
    for values in (header, *rows):
        for cell, value in zip(table.add_row().cells, values, strict=True):
            cell.text = str(value)


def table_rows(doc, index=0):
    return [tuple(cell.text for cell in row.cells) for row in doc.tables[index].rows][1:]


def documents(public, graph, docket, valid, alternatives, alternate, rng):
    cutoff, cohort, entity = docket
    amendment_name = 'amendments.docx'
    log = Document()
    log.add_heading('更正记录与审批登记', 0)
    log.add_paragraph(f"本登记记录 {valid['record']} 的{valid['field_label']}，原值 {valid['before']}。"
                      '只使用批准且截至复核日已经生效的记录。合格记录中以版本号最高的唯一一条替换原值。')
    versions = rng.sample(range(101, 990), 4)
    rows = [(versions[0], 2, '已批准', cutoff.isoformat(), valid['after']),
            (versions[1], 1, '已批准', (cutoff - timedelta(days=5)).isoformat(), alternatives[0]['value']),
            (versions[2], 3, '已批准', (cutoff + timedelta(days=4)).isoformat(), alternatives[1]['value']),
            (versions[3], 4, '待审批', cutoff.isoformat(), alternatives[2]['value'])]
    rng.shuffle(rows)
    doc_table(log, ('登记编号', '版本', '审批状态', '生效日期', '更正为'), rows)
    log.save(public / amendment_name)
    observed = [(identity, int(version), int(value)) for identity, version, status, effective, value in
                table_rows(Document(public / amendment_name)) if status == '已批准' and date.fromisoformat(effective) <= cutoff]
    highest = max(row[1] for row in observed)
    if [(identity, value) for identity, version, value in observed if version == highest] != [(str(versions[0]), valid['after'])]:
        raise ValueError('Rendered amendment evidence has no unique intended effective record')

    policy = Document()
    policy.add_heading('复核制度手册', 0)
    policy.add_paragraph('各版本共用下列计算口径。与发布登记的适用对象、日期和批次类别匹配的专项规则优先，未匹配时使用普通规则。')
    policy.add_paragraph('源表代号：' + '、'.join(f"{key} 对应{obj['label']}" for key, obj in graph['objects'].items()) + '。')
    option, alternate_rule, alternate_outputs = alternate
    versions_policy = rng.sample(range(301, 990), 2)
    actual_version = versions_policy[int(cohort == '专项复核')]
    descriptions = {}
    policy.add_heading('共同计算口径', level=1)
    def describe(spec):
        return OPERATORS[spec['op']].describe(spec['inputs'], spec['program_parameters'])

    for i, rule in enumerate(graph['productions']):
        if i == option:
            descriptions[actual_version] = describe(rule)
            descriptions[next(v for v in versions_policy if v != actual_version)] = describe(alternate_rule)
            text = f"按适用版本确定本节点的计算口径。结果记为 {rule['output']}。"
        else:
            text = f"{describe(rule)} 结果记为 {rule['output']}。"
        policy.add_paragraph(text)
    policy.add_paragraph('报告对应输出为 ' + '、'.join(f"{graph['nodes'][key]['label']} ({key})" for key in graph['targets']) + '。')
    ordinary, special = versions_policy
    rules = [(ordinary, '普通', entity, (cutoff - timedelta(days=15)).isoformat(), '任意', 1, descriptions[ordinary]),
             (special, '专项', entity, (cutoff - timedelta(days=3)).isoformat(), '专项复核', 2, descriptions[special])]
    rng.shuffle(rules)
    doc_table(policy, ('制度编号', '版本类型', '适用对象', '生效起日（含）', '批次类别', '优先级', '适用节点口径'), rules)
    policy.save(public / 'standards.docx')

    register = Document()
    register.add_heading('复核与发布登记簿', 0)
    doc_table(register, ('期间', '复核截止日期（含）', '批次类别', '复核对象'),
              [(graph['period'], cutoff.isoformat(), cohort, entity)])
    doc_table(register, ('文件', '发布属性', '业务职责'), [
        *zip(NATIVE, ('现行稿',) * 3, ('复核数据及资格', '复核发布结论', '现行评审简报'), strict=True),
        *zip(SUPPORT[3:], ('已封存',) * 3, ('此前发布的底稿', '此前发布的书面结论', '此前发布的简报'), strict=True),
        ('amendments.docx', '依据', '审批和更正历史'), ('standards.docx', '依据', '普通制度和专项制度'),
        ('register.docx', '依据', '发布登记与口径')])
    register.add_paragraph('已封存文件对应此前的发布时点，保持原样。已发更正应反映在相关现行发布成果。')
    register.save(public / 'register.docx')
    _, as_of, case_class, subject = table_rows(Document(public / 'register.docx'))[0]
    applicable = [(int(rank), int(identifier)) for identifier, _, objects, effective, classes, rank, _ in
                  table_rows(Document(public / 'standards.docx')) if objects == subject
                  and date.fromisoformat(effective) <= date.fromisoformat(as_of) and classes in ('任意', case_class)]
    if [number for rank, number in applicable if rank == max(p for p, _ in applicable)] != [actual_version]:
        raise ValueError('Rendered policy evidence has no unique applicable version')
    return {'effective_event': versions[0], 'effective_policy': actual_version,
            'alternative_policy': next(x for x in versions_policy if x != actual_version),
            'alternative_policy_outputs': alternate_outputs, 'policy_cohort': cohort,
            'alternative_events': [dict(item, id=version) for item, version in zip(alternatives, versions[1:], strict=True)]}


def instruction(graph, valid, audit, variant, cell):
    withheld = VARIANT_HINTS[variant]
    status = audit.get('publication_status')
    lines = [f"# {graph['title']}｜{graph['period']}", '', '按本次已生效更正和适用制度重做季度复核。']
    if 'amendment' in withheld:
        lines.append('根据工作空间中的审批、日期和版本信息确定唯一生效的更正记录。')
    else:
        lines.append(f"生效更正为登记 {audit['effective_event']}。记录 {valid['record']} 的{valid['field_label']}从 {valid['before']} 改为 {valid['after']}。")
    lines.append('按本次复核的适用范围判断应使用的制度版本。' if 'policy' in withheld
                 else f"本次复核适用制度 {audit['effective_policy']}。")
    if 'scope' in withheld:
        field = f"「{status['label']}」" if status else '资格'
        lines.append(f'找出依赖这项变更的现行业务成果，更新其数据、{field}和发布结论。识别哪些文件是此前封存的发布记录。')
    else:
        field = f"「{status['label']}」" if status else '复核资格'
        table = f"「{status['label']}」表" if status else '资格表'
        lines.extend(['', f"- 在 review.xlsx 的「{cell['sheet']}」中更新该记录的原有字段，并更新{field}。",
                      '- 在 policy.docx 更新复核结论中的名单、家数及其他适用汇总。',
                      f'- 在 briefing.pptx 更新{table}和原生图表数据。'])
    mapping = (status['explanation'] + '各现行状态沿用数字 1 或 0，状态不变的格子保持原样。' if status
               else '资格图中通过记为 1，未通过记为 0。')
    lines.extend(['', '更正既有字段，不新增重复记录。' + mapping,
                  '名单按 Unicode 升序排，用英文逗号加空格分隔。保留已封存版本、无关内容、原有公式和版式。'])
    return '\n'.join(lines) + '\n'


def verify_hint_evidence(package, proof):
    public, private = package / 'public', package / 'private'
    register = Document(public / 'register.docx')
    (docket,) = table_rows(register)
    _, cutoff, cohort, subject = docket
    limit = date.fromisoformat(cutoff)
    amendments = table_rows(Document(public / 'amendments.docx'))
    effective = [(int(version), int(identifier), int(value)) for identifier, version, status, when, value in amendments
                 if status == '已批准' and date.fromisoformat(when) <= limit]
    best = max(version for version, _, _ in effective)
    if [(key, value) for version, key, value in effective if version == best] != [
            (proof['effective_event'], proof['event']['after'])]:
        raise ValueError('Office amendment records do not support the uniquely intended event')

    policies = table_rows(Document(public / 'standards.docx'))
    applicable = [(int(priority), int(identifier)) for identifier, _, objects, start, classes, priority, _ in policies
                  if objects == subject and date.fromisoformat(start) <= limit and classes in ('任意', cohort)]
    highest = max(rank for rank, _ in applicable)
    if [key for rank, key in applicable if rank == highest] != [proof['effective_policy']]:
        raise ValueError('Office policy records do not determine the intended version')

    entries = table_rows(register, 1)
    oracle = read(private / 'oracle.json')
    required = {row['object'].split(':', 1)[0] for row in oracle['checks'] if row['group'] == 'required'}
    current = [filename for filename, status, _ in entries if status == '现行稿']
    historical = [filename for filename, status, _ in entries if status == '已封存']
    if (set(current) != required or len(current) != len(required) or set(historical) != set(SUPPORT[3:])
            or len(historical) != len(SUPPORT[3:])):
        raise ValueError('Current and archived deliverables are not unambiguously identified by the public register')
    return {'amendment_unique': True, 'policy_unique': True, 'scope_matches_required_files': True}


def materialize_hints(root, proof, graph):
    base = root / 'A'
    event = proof['event']
    binding = proof['native_event_binding']
    verified = verify_hint_evidence(base, proof)
    for variant, withheld in VARIANT_HINTS.items():
        text = instruction(graph, event, proof, variant, binding['location'])
        disclosures = {
            'amendment': f"生效更正为登记 {proof['effective_event']}" in text,
            'policy': f"本次复核适用制度 {proof['effective_policy']}" in text,
            'scope': any(name in text for name in NATIVE),
        }
        if {hint for hint, shown in disclosures.items() if not shown} != withheld:
            raise ValueError(f'Unexpected literal disclosure in variant {variant}')
        case = root / variant
        if case.is_dir():
            if (case / 'public/instruction.md').read_text(encoding='utf-8') != text:
                raise ValueError(f'Legacy or previously frozen prompt changed for {case}')
        else:
            with TemporaryDirectory(dir=root, prefix='.hint-') as temp:
                draft = Path(temp) / 'case'
                copytree(base, draft)
                (draft / 'public/instruction.md').write_text(text, encoding='utf-8')
                draft.rename(case)
        verified[variant] = {'withheld': sorted(withheld), 'prompt_sha256': digest(case / 'public/instruction.md')}
    return verified


def build_case(source, out, seed):
    original = source / 'case'
    summary = read(source / 'summary.json')
    graph = read(original / 'private/graph.json')
    truth = read(original / 'private/truth.json')
    event = truth['event']
    old = {key: tuple(truth['nodes'][key]['before']) for key in graph['objects']}
    new = apply(old, event, event['after'])
    state = independently_evaluate(graph, new)
    previous = independently_evaluate(graph, old)
    for stage, values in (('before', previous), ('after', state)):
        roster, *reports = graph['targets']
        if sorted(values[roster]) != truth['nodes'][roster][stage] or any(
                Fraction(values[key]) != Fraction(truth['nodes'][key][stage]) for key in reports):
            raise ValueError('Recomputed publication does not match frozen GT')
    alternatives = event_alternatives(graph, old, event, state)
    proposals = source / 'proposals'
    if summary['attempt'] > 1:
        proposals /= f"attempt_{summary['attempt']:02}"
    authored_policy = {node['id'] for node in read(proposals / 'policy/proposal.json')['nodes']}
    alternate = competing_policy(graph, new, state, authored_policy)
    original_oracle = read(original / 'private/oracle.json')
    native_nodes = read(original / 'private/source_cell_map.json')
    changed = [binding for binding in original_oracle['bindings'] if binding['role'] == 'output'
               and binding['node_id'] in native_nodes]
    if len(changed) != 1:
        raise ValueError('Expected the declared source amendment in one workbook cell')
    target_cell = changed[0]['location']
    event['field_label'] = changed[0]['label'].split(' · ')[-1]
    year, quarter = graph['period'].split('-Q')
    month, year = 3 * int(quarter), int(year)
    cutoff = date(year, month, monthrange(year, month)[1])
    cohort = '专项复核' if seed % 2 else '常规复核'
    docket = cutoff, cohort, graph['objects'][graph['decision_object']]['label']

    with TemporaryDirectory(dir=out.parent, prefix='.difficulty-') as temp:
        a = Path(temp) / 'matched'
        base = a / 'A'
        copytree(original, base)
        private, public = base / 'private', base / 'public'
        oracle = revise_word(base, original_oracle, [('复核制度', '完整计算口径与各版本适用范围见制度手册。复核日期与发布范围见发布登记簿。')])
        write(private / 'oracle.json', oracle)
        write(private / 'evidence_map.json', oracle['bindings'])
        manifest = read(private / 'native_manifest.json')
        manifest['public_sha256']['policy.docx'] = digest(public / 'policy.docx')
        manifest['reference_sha256']['policy.docx'] = digest(private / 'reference/policy.docx')
        write(private / 'native_manifest.json', manifest)
        write(private / 'native_reference_evaluation.json', grade(private / 'reference', oracle))
        controls = native_controls(base, oracle)
        for current, archive in zip(NATIVE, SUPPORT[3:], strict=True):
            copy2(public / current, public / archive)
        proof = documents(public, graph, docket, event, alternatives, alternate, random.Random(seed))
        if any(row.get('boolean_encoding') == 'numeric' for row in oracle['bindings']):
            proof['publication_status'] = publication_status(graph['nodes'][graph['targets'][0]]['label'])
        proof.update(published_before=published(graph, previous), published_after=published(graph, state),
                     event=event, native_event_binding=changed[0], reference_checks=controls['reference']['groups'],
                     controls={name: item['pass'] for name, item in controls.items()},
                     asset_sha256={name: digest(public / name) for name in (*NATIVE, *SUPPORT)},
                     source=source.name, graph_sha256=digest(private / 'graph.json'), gt_sha256=digest(private / 'truth.json'),
                     minimum_depth=summary['minimum_depth'], minimum_files=summary['minimum_files'])
        write(private / 'comparison_proof.json', proof)
        for variant in VARIANTS:
            case = a / variant
            if variant != 'A':
                copytree(base, case)
            (case / 'public/instruction.md').write_text(instruction(graph, event, proof, variant, target_cell), encoding='utf-8')
        a.rename(out)
    return proof


def build_suite(root):
    plan = read(root / 'generation_plan.json')
    output = root / 'matched'
    output.mkdir(exist_ok=True)
    report, packages, validation = {}, {}, {}
    pending = False
    for domain, (topic, _, seed) in plan['cases'].items():
        base = root / 'generation' / domain
        blocks = sorted(base.glob('block*'))
        blocks[2:2] = sorted(base.glob('guided*'))
        blocks_report = []
        earlier_pending, accepted = False, False
        for block in blocks:
            summary = block / 'summary.json'
            if not summary.is_file():
                if not (block / 'exit.json').is_file():
                    earlier_pending = pending = True
                    continue
                blocks_report.append({'id': block.name, 'attempts': 0, 'graph_valid': False, 'rejections': [],
                                      'technical_exit': read(block / 'exit.json')})
                continue
            result = read(summary)
            attempts = len(result['rejected_proposals']) + int(result['passed'])
            blocks_report.append({'id': block.name, 'attempts': attempts, 'graph_valid': result['passed'],
                                  'rejections': result['rejected_proposals']})
            if earlier_pending or accepted or not result['passed']:
                continue
            try:
                case = output / domain
                proof = read(case / 'A/private/comparison_proof.json') if case.is_dir() else build_case(block, case, seed)
            except (ValueError, KeyError, ArithmeticError) as exc:
                blocks_report[-1]['pair_rejection'] = str(exc)
                continue
            if proof['source'] != block.name:
                raise ValueError('Expected first accepted case in generation order')
            validation[domain] = materialize_hints(case, proof, read(case / 'A/private/graph.json'))
            blocks_report[-1]['accepted_pair'] = True
            for variant in VARIANTS:
                packages[f'{domain}__{variant}'] = {'path': f'matched/{domain}/{variant}', 'topic': topic,
                     'variant': variant, 'minimum_depth': proof['minimum_depth'], 'minimum_files': proof['minimum_files']}
            accepted = True
        report[domain] = blocks_report
    write(root / 'summary.json', {'builder': 'office_difficulty_study',
          'passed': not pending and len(packages) == len(VARIANTS) * len(plan['cases']),
          'packages': packages, 'generation': report, 'hint_validation': validation})
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    print(build_suite(parser.parse_args().root))
