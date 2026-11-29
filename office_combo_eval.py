"""Build matched combinations from the already evaluated one-factor Office tasks."""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from shutil import copy2, copytree, ignore_patterns

from openpyxl import Workbook, load_workbook

from automatic_business_eval import grade_submission, source_unchanged
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_agent import freeze_packages
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_office import patch_reference, read_observations
from multifile_reconstruction.reasoning_graph_mvp.logic_first.program_operators import OPERATORS
from office_difficulty_eval import NATIVE, independently_evaluate, published
from office_factor_eval import (
    CASES, FILES, Case, capacity, consequence, cut_rule, emit, files, gate, notice,
    number_fields, reject_negative, render, take_archives,
)
from office_lineage_eval import read_table
from research_archive import ROOT, digest, read, write

FACTORS = ROOT / 'artifacts/office_factor_screen_20261129'
COMBINATIONS = {
    'inventory__capacity_delivery': ('V8', 'V9'),
    'procurement__volume_split': ('V2', 'V1'),
    'hotel__volume_split': ('V2', 'V1'),
    'inventory__volume_split': ('V2', 'V1'),
    'hotel__duplicate_cancel': ('V6', 'V5'),
    'inventory__duplicate_cancel': ('V6', 'V5'),
}
IDENTIFIERS = {'procurement__ledger_mapping': ('V4',), 'inventory__ledger_mapping': ('V4',)}


def copied(source, package):
    copytree(source, package, ignore=ignore_patterns('negative', 'negative_score.json', 'freeze.json', 'proof.json'))


def raw_sources(case, package):
    return {key: read_table(package / 'public' / name, case.graph['period'], number_fields(case.graph, key))
            for key, name in case.raw.items()}


def frozen_package(package, task):
    sources = sorted(files(package))
    frozen = freeze_packages({task: package}, original_oracle=True, supplementary=sources)[task]
    frozen.update(supplementary=sources, scope_in_task=True, minimum_depth=None, minimum_files=None,
                  topic=task.split('__')[0], layout=task.split('__')[1])
    return frozen


def confirm_published(case, package, graph, state):
    oracle = read(package / 'private/oracle.json')
    word = [row for row in oracle['bindings'] if row['node_id'].startswith(('issued.roster', 'issued.report.'))]
    actual = {row['node_id']: row['value'] for row in read_observations(package / 'private/reference', word)}
    roster, *reports = published(graph, state)
    if actual['issued.roster'] != ', '.join(roster) or any(
            float(Fraction(value)) != actual[f'issued.report.{i}'] for i, value in enumerate(reports)):
        raise ValueError(f'{case.name} independent execution differs from the frozen native publication')
    return oracle


def build_volume(case, package, source):
    copied(source, package)
    data = raw_sources(case, package)
    graph = deepcopy(case.graph)
    for key, rows in data.items():
        graph['objects'][key]['rows'] = len(rows)
    entity = graph['decision_object']
    graph['entities'] = [row[graph['objects'][entity]['key']['id']] for row in data[entity]]
    correct = independently_evaluate(graph, data)
    confirm_published(case, package, graph, correct)
    obj_key = case.event['source']
    obj = graph['objects'][obj_key]
    foreign = next(f['id'] for f in obj['fields'] if f['kind'] == 'reference')
    rows = data[obj_key]
    base_v1 = validated_old(f'{case.name}__V1') / 'public'
    first, = base_v1.glob('*业务一组.xlsx')
    second, = base_v1.glob('*业务二组.xlsx')
    first_team, second_team = (
        {row[foreign] for row in read_table(path, graph['period'], number_fields(graph, obj_key))}
        for path in (first, second)
    )
    added = sorted({row[foreign] for row in rows} - first_team - second_team)
    for extra_team in combinations(added, len(added) // 2):
        team = first_team | set(extra_team)
        seen = tuple(row for row in rows if row[foreign] in team)
        missing = tuple(row for row in rows if row[foreign] not in team)
        try:
            wrong = independently_evaluate(graph, {**data, obj_key: seen})
        except (KeyError, ValueError, ArithmeticError):
            continue
        if consequence(graph, wrong, correct, membership=True):
            break
    else:
        raise ValueError('The expanded tables do not expose a roster-sensitive split')
    (package / 'public' / case.raw[obj_key]).unlink()
    take_archives(case, package, 1)
    readback = []
    split_files = []
    for team, data_for_team in (('业务一组', seen), ('业务二组', missing)):
        filename = f'{case.graph["period"]}_{obj["label"]}_{team}.xlsx'
        split_files.append(filename)
        readback.extend(emit(case, package, filename, data_for_team, numeric=number_fields(graph, obj_key)))
    pk = obj['key']['id']
    if sorted(readback, key=lambda r:r[pk]) != sorted(rows, key=lambda r:r[pk]):
        raise ValueError('Split files do not match the already expanded V2 rows')
    proof = {'effective_rows': sum(map(len, data.values())), 'objects': len(graph['entities']),
             'missing_partition_records': [row[pk] for row in missing], 'omitted_source': split_files[1]}
    return {'graph': graph, 'wrong': wrong}, proof


def build_cancel(case, package, source):
    copied(source, package)
    data = raw_sources(case, package)
    event_key = case.event['source']
    spec = case.graph['objects'][event_key]
    pk = spec['key']['id']
    event = read(source / 'private/proof.json')['witness']
    cancel = event['cancel_only']
    duplicate_control = read(validated_old(f'{case.name}__V5') / 'private/proof.json')['witness']['duplicate_id']
    original = next(row for row in data[event_key] if row[pk] == cancel)
    filename = f'{case.graph["period"]}_{spec["label"]}_复核转交.xlsx'
    take_archives(case, package, 1)
    forwarded = emit(case, package, filename, (original,), numeric=number_fields(case.graph, event_key),
                     status='同一审批流水经复核渠道转交，以业务事件编号判断是否同一笔。')
    unique = {row[pk]: row for row in (*data[event_key], *forwarded)}
    if forwarded != (original,) or tuple(unique.values()) != data[event_key]:
        raise ValueError('Duplicate event did not round-trip identically')
    unique.pop(cancel)
    correct = independently_evaluate(case.graph, {**data, event_key: tuple(unique.values())})
    wrong = independently_evaluate(case.graph, data)
    confirm_published(case, package, case.graph, correct)
    if not set(event['preserve']) <= unique.keys() or not consequence(case.graph, wrong, correct):
        raise ValueError('Single-copy cancellation is not distinguishable from event cancellation')
    notice(case, package, f'原渠道和复核转交使用相同业务事件编号 {pk}。相同事件只算一笔。'
           '撤销针对业务事件编号，所有转交副本都停止计入；同一业务对象下其他有效编号保留。')
    return {'wrong': wrong}, {'cancelled_id': cancel, 'present_in_two_sources': True,
                              'single_duplicate_control_id': duplicate_control,
                              'duplicate_control_same_event': duplicate_control == cancel,
                              'other_valid_ids': event['preserve'], 'wrong_keeps_cancelled_event': True}


def build_roles(case, package, source):
    copied(source, package)
    proof = read(source / 'private/proof.json')['witness']
    limit = proof['capacity']
    roster, _, report = case.graph['targets']
    amount = next(r['program_parameters']['field'] for r in case.graph['productions'] if r['output'] == report)
    old, new = (capacity(case, state, amount, limit) for state in (case.old, case.new))
    confirm_published(case, package, case.graph, new)
    old_gate, new_gate = (gate(case, state) for state in (case.old, case.new))
    displaced, = proof['missed']
    if displaced not in (old[roster] - new[roster]) or displaced not in old_gate & new_gate:
        raise ValueError('The same displaced object must stay qualified before and after the correction')
    target, _ = cut_rule(case)
    rule = next(r for r in case.graph['productions'] if r['output'] == target)
    gate_text = OPERATORS['FILTER_NUM'].describe(['全部业务对象'], rule['program_parameters'])
    policy = (f'Excel 和 Word 使用本期共享名额规则，替代原先的分组排名：{gate_text}'
              f'候选按 {amount} 降序取前 {limit} 名；金额相同按编号 Unicode 升序。'
              '人数和金额只统计最终入选对象。PPT 独立发布所有对象的门槛状态，'
              '按上述门槛判断，无须排名。PPT 达标记 1，未达标记 0。')
    render(case, package, case.graph, old, new, extra_policy=policy, ppt_gate=(old_gate, new_gate))
    return {'wrong': {**new, roster: new_gate - {displaced}}, 'only_ppt': True}, {
        'affected_object': displaced, 'before': {'final': True, 'qualified': True},
        'after': {'final': False, 'qualified': True}, 'expect_no_changes_to_excel_or_word_in_negative': True}


def old_negative(source, package, frozen, *, name='negative'):
    private = package / 'private'
    target = private / name
    copytree(source / 'private/negative', target)
    for path in target.iterdir():
        if path.name not in NATIVE and path.name not in frozen['supplementary']:
            path.unlink()
    for source_name in frozen['supplementary']:
        copy2(package / 'public' / source_name, target / source_name)
    score = grade_submission(target, read(private / 'oracle.json'), frozen)
    if score['pass'] or not any(not check['pass'] and check['group'] == 'semantic' for check in score['checks']):
        raise ValueError('Swapped identifiers did not fail native output scoring')
    write(private / f'{name}_score.json', score)
    return [check['object'] for check in score['checks'] if not check['pass'] and check['group'] == 'semantic']


def make_mapping_pair(case, task, parent, source, lock):
    """Keep office deliverables fixed while replacing a lookup artifact with two handover registers."""
    raw = [path for path in (source / 'public').glob('*_编号对照.xlsx')]
    path, = raw
    rows = read_table(path, case.graph['period'], set())
    hazard = read(source / 'private/proof.json')['witness']
    mapping = {row['外部编号']: row['统一业务编号'] for row in rows}
    if len(mapping) != len(rows) or len(set(mapping.values())) != len(rows):
        raise ValueError('Original crosswalk is ambiguous')
    rng_order = sorted(mapping, key=lambda name: sha256(name.encode()).hexdigest())
    tickets = {ext: f'交接-{901 + i * 11}' for i, ext in enumerate(rng_order)}
    packages = {}
    for variant in ('direct', 'handover'):
        name = f'{task}_{variant}'
        package = parent / name
        copied(source, package)
        current = package / 'public' / path.name
        title = f'{case.graph["period"]}_编号核对资料.xlsx'
        if variant == 'direct':
            current.rename(current.with_name(title))
            decoded = mapping
        else:
            current.unlink()
            w = Workbook()
            a = w.active
            a.title = '外部系统交出清单'
            a.append(['外部编号', '交接流水', '资料状态'])
            for ext in mapping:
                a.append([ext, tickets[ext], '已转出'])
            b = w.create_sheet('主数据接收回执')
            b.append(['交接流水', '统一业务编号', '接收状态'])
            for ext in reversed(rng_order):
                b.append([tickets[ext], mapping[ext], '已确认'])
            for table in (a, b):
                table.freeze_panes = 'B2'
                table.auto_filter.ref = table.dimensions
                for col in ('A', 'B', 'C'):
                    table.column_dimensions[col].width = 24
            w.save(package / 'public' / title)
            w.close()
            with_sql = load_workbook(package / 'public' / title, read_only=True, data_only=True)
            try:
                taken = {ticket: key for ticket, key, status in list(with_sql[b.title].values)[1:] if status == '已确认'}
                decoded = {ext: taken[ticket] for ext, ticket, status in list(with_sql[a.title].values)[1:] if status == '已转出'}
            finally:
                with_sql.close()
        if decoded != mapping:
            raise ValueError('Shared handover tickets did not reproduce the direct mapping')
        data = raw_sources(case, package)
        key, field = hazard['table'], hazard['field']
        data[key] = tuple({**row, field: decoded[row[field]]} for row in data[key])
        confirm_published(case, package, case.graph, independently_evaluate(case.graph, data))
        prompt = case.prompt + (f'「{case.graph["objects"][key]["label"]}」中的 {field} 使用外部编号。'
                              '请利用本期编号核对资料确认对应的统一业务编号，再执行相同的业务规则。\n')
        (package / 'public/instruction.md').write_text(prompt, encoding='utf-8')
        frozen = frozen_package(package, name)
        private = package / 'private'
        old_negative(source, package, frozen)
        write(private / 'freeze.json', frozen)
        proof = {'pair': task, 'variant': variant, 'mapping_rows': len(rows), 'design_sha256': lock,
                 'public_readback_matches_direct_mapping': True, 'same_results_and_oracle': True}
        write(private / 'proof.json', proof)
        packages[name] = (frozen, proof)
    left, right = (value[0] for value in packages.values())
    if (left['oracle_sha256'] != right['oracle_sha256'] or left['reference_sha256'] != right['reference_sha256']
            or {k: v for k, v in left['public_sha256'].items() if k != title}
            != {k: v for k, v in right['public_sha256'].items() if k != title}):
        raise ValueError('Handover and direct conditions differ outside the single mapping artifact')
    return packages


def validated_old(task):
    package = FACTORS / 'packages' / task
    frozen = read(package / 'private/freeze.json')
    if not source_unchanged(frozen):
        raise ValueError(f'Prior single-factor package changed: {task}')
    return package


BUILD = {'volume_split': build_volume, 'duplicate_cancel': build_cancel, 'capacity_delivery': build_roles}


def compile_combo(task, parent, lock):
    domain, kind = task.split('__')
    case = Case.load(domain)
    source = validated_old(f'{domain}__{COMBINATIONS[task][0]}')
    package = parent / task
    options, evidence = BUILD[kind](case, package, source)
    frozen = frozen_package(package, task)
    if len(frozen['supplementary']) != len(files(source)):
        raise ValueError('Source-file count changed')
    private = package / 'private'
    oracle = read(private / 'oracle.json')
    failures = reject_negative(case, package, frozen, oracle, options)
    if kind == 'capacity_delivery':
        wrong, reference = private / 'negative', private / 'reference'
        if any(digest(wrong / name) != digest(reference / name) for name in NATIVE[:2]):
            raise ValueError('Protected PPT error changed a correctly edited Excel or Word')
        affected = evidence['affected_object']
        expected_failures = {binding['evidence_id'] for binding in oracle['bindings']
                             if binding['file'] == NATIVE[2] and binding['label'].split(' · ')[0] == affected}
        if set(failures) != expected_failures or len(expected_failures) != 3:
            raise ValueError('PPT evidence does not isolate the wrongly removed eligible object')
    if kind == 'duplicate_cancel':
        evidence['overbroad_cancel_differences'] = old_negative(source, package, frozen, name='negative_overbroad')
    write(private / 'freeze.json', frozen)
    proof = {'task': task, 'design_sha256': lock, 'single_factor_controls': COMBINATIONS[task],
             'affected': evidence, 'negative_differences': failures,
             'input_sources': len(frozen['supplementary']), 'oracle_sha256': frozen['oracle_sha256']}
    write(private / 'proof.json', proof)
    return frozen, proof
