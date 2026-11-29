"""Construct and validate one-factor contrasts against the frozen Office lineage C tasks."""
from __future__ import annotations

from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations
from pathlib import Path
import random
from shutil import copy2, copytree

from docx import Document
from openpyxl import load_workbook
from pptx import Presentation

from automatic_business_eval import grade_submission
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_agent import freeze_packages
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_office import build_layout, patch_reference, snapshot
from multifile_reconstruction.reasoning_graph_mvp.logic_first.program_operators import COMPARISONS, OPERATORS
from multifile_reconstruction.reasoning_graph_mvp.logic_first.program_reference import execute_step
from multifile_reconstruction.reasoning_graph_mvp.logic_first.unified_office import publication_status, surfaces
from multifile_reconstruction.reasoning_graph_mvp.logic_first.unified_program import sample
from office_difficulty_eval import NATIVE, apply, independently_evaluate, published
from office_lineage_eval import CASES, read_table, spreadsheet
from research_archive import ROOT, digest, read, write

SOURCE = ROOT / 'artifacts/office_lineage_frozen_20261129'
PRIOR = ROOT / 'artifacts/office_lineage_agent_trials_20261129'
FILES = dict(zip(('excel', 'word', 'ppt'), NATIVE, strict=True))
SEED = 602170
DESIGN = {
    'V1': ('有效资料分散', '遗漏一份分片中的有效记录'),
    'V2': ('有效业务量增加', '只处理基础规模的对象和记录'),
    'V3': ('相似干扰资料', '混入同期另一事项的记录'),
    'V4': ('跨文件编号映射', '把两个编号映射到错误对象'),
    'V5': ('跨来源重复', '把重复转交当成新事件'),
    'V6': ('部分撤销', '撤销同对象全部业务记录'),
    'V7': ('同批不同政策', '把统一门槛套用到例外类别'),
    'V8': ('跨对象递补', '只更新直接对象而不传播到名额递补者'),
    'V9': ('交付物职责分化', '把最终名单复制到排名前门槛报告'),
    'V10': ('保护相邻未变内容', '用正确显示值覆盖有效公式'),
}


@dataclass(frozen=True)
class Case:
    name: str
    graph: dict
    old_data: dict
    new_data: dict
    old: dict
    new: dict
    event: dict
    base: Path
    raw: dict
    prompt: str
    sheet: str

    @classmethod
    def load(cls, name):
        legacy = CASES[name][0] / 'private'
        graph, truth = read(legacy / 'graph.json'), read(legacy / 'truth.json')
        event = truth['event']
        old = {key: tuple(truth['nodes'][key]['before']) for key in graph['objects']}
        new = apply(old, event, event['after'])
        base = SOURCE / name / 'C'
        oracle = read(base / 'private/oracle.json')
        event_binding = next(row for row in oracle['bindings']
                             if row['role'] == 'output' and row['node_id'].startswith('source.'))
        raw = {key: f'{graph["period"]}_{obj["label"]}.xlsx' for key, obj in graph['objects'].items()}
        for key, filename in raw.items():
            if read_table(base / 'public' / filename, graph['period'], number_fields(graph, key)) != new[key]:
                raise ValueError(f'Baseline cannot be read back: {name}/{filename}')
        return cls(name, graph, old, new, independently_evaluate(graph, old), independently_evaluate(graph, new),
                   event, base, raw, (base / 'public/instruction.md').read_text(), event_binding['location']['sheet'])


def number_fields(graph, key):
    return {f['id'] for f in graph['objects'][key]['fields'] if f['kind'] == 'number'}


def files(package):
    return set(p.name for p in (package / 'public').iterdir()) - {*NATIVE, 'instruction.md'}


def take_archives(case, package, count):
    names = [name for name in sorted(files(package) - set(case.raw.values())) if name.endswith('.xlsx')]
    if len(names) < count:
        raise ValueError('Insufficient archival file positions for matching')
    for name in names[:count]:
        (package / 'public' / name).unlink()


def emit(case, package, filename, rows, *, status='本期有效，已纳入生效更正。', numeric=(), title=None):
    path = package / 'public' / filename
    spreadsheet(path, rows, title or path.stem, case.graph['period'], status)
    return read_table(path, case.graph['period'], numeric)


def notice(case, package, text, *, replace=None):
    path = package / 'public/instruction.md'
    current = path.read_text()
    if replace:
        before, after = replace
        if before not in current:
            raise ValueError('Could not apply variant to baseline instruction')
        current = current.replace(before, after, 1)
    path.write_text(current + '\n' + text + '\n', encoding='utf-8')


def consequence(graph, candidate, expected, *, membership=False):
    raw, want = published(graph, candidate), published(graph, expected)
    return raw[0] != want[0] if membership else raw != want


def v1(case, package):
    key = case.event['source']
    obj = case.graph['objects'][key]
    rows = case.new_data[key]
    foreign = next(f['id'] for f in obj['fields'] if f['kind'] == 'reference')
    source_groups = sorted({row[foreign] for row in rows})
    for columns in combinations(source_groups, len(source_groups) // 2):
        local = tuple(row for row in rows if row[foreign] in columns)
        remote = tuple(row for row in rows if row[foreign] not in columns)
        try:
            omitted = independently_evaluate(case.graph, {**case.new_data, key: local})
        except (KeyError, ValueError, ArithmeticError):
            continue
        if consequence(case.graph, omitted, case.new, membership=True):
            break
    else:
        raise ValueError('No coherent record split with a roster-changing omission')
    (package / 'public' / case.raw[key]).unlink()
    take_archives(case, package, 1)
    actual = []
    for team, data in [('业务一组', local), ('业务二组', remote)]:
        filename = f'{case.graph["period"]}_{obj["label"]}_{team}.xlsx'
        actual.extend(emit(case, package, filename, data, numeric=number_fields(case.graph, key)))
    primary = obj['key']['id']
    if sorted(actual, key=lambda r: r[primary]) != sorted(rows, key=lambda r: r[primary]):
        raise ValueError('The public splits do not reconstruct the original records')
    return {'wrong': omitted, 'effective_sources': len(case.raw) + 1,
            'witness': {'omitted_team': '业务二组', 'omitted_ids': [r[primary] for r in remote]}}


def expanded(case, seed, repeats=3):
    graph = deepcopy(case.graph)
    rng = random.Random(seed)
    all_old = {key: list(rows) for key, rows in case.old_data.items()}
    shared_master = {'quarterly_targets'} if case.name == 'hotel' else set()
    for n in range(2, repeats + 1):
        draw = sample(case.graph, rng)
        for key, rows in draw.items():
            if key in shared_master:
                continue
            obj = graph['objects'][key]
            identifiers = {obj['key']['id'], *(f['id'] for f in obj['fields']
                            if f['kind'] == 'reference' and f['target'] not in shared_master)}
            all_old[key].extend({k: f'{v}-网点{n}' if k in identifiers else v for k, v in r.items()} for r in rows)
    for key, rows in all_old.items():
        graph['objects'][key]['rows'] = len(rows)
    entity = graph['decision_object']
    graph['entities'] = [r[graph['objects'][entity]['key']['id']] for r in all_old[entity]]
    old = {key: tuple(rows) for key, rows in all_old.items()}
    return graph, old, apply(old, case.event, case.event['after'])


def v2(case, package):
    for seed in range(SEED, SEED + 120):
        graph, old_data, new_data = expanded(case, seed)
        old, new = independently_evaluate(graph, old_data), independently_evaluate(graph, new_data)
        selected = new[graph['targets'][0]]
        if selected and selected != old[graph['targets'][0]] and selected - set(case.graph['entities']):
            break
    else:
        raise ValueError('No fixed original amendment remains consequential after independent object expansion')
    for key, values in new_data.items():
        if emit(case, package, case.raw[key], values, numeric=number_fields(graph, key)) != values:
            raise ValueError(f'Expanded source did not round-trip: {key}')
    render(case, package, graph, old, new)
    return {'graph': graph, 'old': old, 'new': new, 'wrong': case.new, 'rows': sum(map(len, new_data.values())),
            'witness': {'seed': seed, 'ignored': sorted(selected - set(case.graph['entities']))}}


def v3(case, package):
    exports = [path for path in sorted((package / 'public').glob('*.xlsx'))
               if path.name not in {*NATIVE, *case.raw.values()}]
    rng = random.Random(SEED)
    alternate = None
    for _ in range(80):
        sampled = sample(case.graph, rng)
        candidate = independently_evaluate(case.graph, sampled)
        if consequence(case.graph, candidate, case.new, membership=True):
            alternate = sampled
            break
    if alternate is None:
        raise ValueError('No distinct control matter from the same department')
    used = list(case.raw)
    for i, path in enumerate(exports):
        key = used[i % len(used)]
        obj = case.graph['objects'][key]
        # A different matter with the same reporting quarter and data contract.
        values = alternate[key] if i < len(used) else sample(case.graph, rng)[key]
        path.unlink()
        tag = f'内控抽检{1 + i // len(used):02d}'
        emit(case, package, f'{case.graph["period"]}_{obj["label"]}_{tag}.xlsx', values,
             status=f'同期同部门工作底稿。事项标识 {tag}。适用内部抽检，未纳入正式发布。')
    others = sorted((package / 'public').iterdir())
    for index, path in enumerate(others):
        if path.name in NATIVE or path.suffix not in ('.docx', '.pptx'):
            continue
        title = f'{case.graph["period"]} 内控抽检资料'
        if path.suffix == '.docx':
            doc = Document(path)
            doc.paragraphs[0].text = title
            doc.paragraphs[1].text = '事项为内部抽检归档，和本期正式发布独立。以下是本事项的归档交接记录。'
            doc.save(path)
        else:
            ppt = Presentation(path)
            ppt.slides[0].shapes.title.text = title
            ppt.save(path)
        path.rename(path.with_name(f'{case.graph["period"]}_同期抽检{index:02d}_{path.name[8:]}'))
    return {'wrong': candidate, 'witness': {'alternate_matter': '内控抽检01', 'replaced_xlsx': len(exports)}}


def v4(case, package):
    for key in case.raw:
        obj = case.graph['objects'][key]
        rows = case.new_data[key]
        for field in (f['id'] for f in obj['fields'] if f['kind'] == 'reference'):
            ids = sorted({r[field] for r in rows})
            for a, b in combinations(ids, 2):
                swapped = {a: b, b: a}
                wrong = tuple({**r, field: swapped.get(r[field], r[field])} for r in rows)
                candidate = independently_evaluate(case.graph, {**case.new_data, key: wrong})
                if consequence(case.graph, candidate, case.new, membership=True):
                    break
            else:
                continue
            break
        else:
            continue
        break
    else:
        raise ValueError('No plausible identifier swap changes the roster')
    mapping = {identity: f'外部流水-{17 + 7 * i}' for i, identity in enumerate(reversed(ids))}
    rewritten = tuple({**r, field: mapping[r[field]]} for r in rows)
    encoded = emit(case, package, case.raw[key], rewritten, numeric=number_fields(case.graph, key))
    take_archives(case, package, 1)
    label = f'{case.graph["period"]}_{obj["label"]}_编号对照.xlsx'
    returned = emit(case, package, label, tuple({'外部编号': v, '统一业务编号': k} for k, v in mapping.items()))
    decoded = {row['外部编号']: row['统一业务编号'] for row in returned}
    if len(decoded) != len(mapping) or set(decoded.values()) != set(ids):
        raise ValueError('Alias map is not uniquely complete')
    recovered = tuple({**r, field: decoded[r[field]]} for r in encoded)
    if recovered != rows:
        raise ValueError('Alias map does not recover the authoritative records')
    notice(case, package, f'「{obj["label"]}」的 {field} 使用外部编号。请先按本期的编号对照表换成统一业务编号，再按同一政策关联。')
    return {'wrong': candidate, 'effective_sources': len(case.raw) + 1,
            'witness': {'table': key, 'field': field, 'swapped_mapping': [a, b]}}


def v5(case, package):
    key = case.event['source']
    rows = case.new_data[key]
    obj = case.graph['objects'][key]
    pk = obj['key']['id']
    partner = next(f['id'] for f in obj['fields'] if f['kind'] == 'reference')
    numeric = number_fields(case.graph, key)
    for row in rows:
        neighbors = [other for other in rows if other[pk] != row[pk] and other[partner] == row[partner]]
        if not neighbors:
            continue
        wrong = independently_evaluate(case.graph, {**case.new_data, key: (*rows, row)})
        if consequence(case.graph, wrong, case.new):
            break
    else:
        raise ValueError('No duplicate with a distinct same-object event and observable business consequence')
    take_archives(case, package, 1)
    filename = f'{case.graph["period"]}_{obj["label"]}_转交核对.xlsx'
    forwarded = emit(case, package, filename, (row,), numeric=numeric, status='本期有效，业务来源复核转交。')
    recovered = {r[pk]: r for r in (*rows, *forwarded)}
    if tuple(recovered.values()) != rows or set(r[pk] for r in neighbors) <= {row[pk]}:
        raise ValueError('Duplicate and independent event IDs could not be distinguished')
    notice(case, package, f'「{obj["label"]}」可能经原渠道和复核渠道重复转交。以 {pk} 为唯一事件标识，同一编号只计一次。外观接近的不同编号分别保留。')
    return {'wrong': wrong, 'effective_sources': len(case.raw) + 1, 'physical_rows_extra': len(forwarded),
            'witness': {'duplicate_id': row[pk], 'distinct_same_object_ids': [r[pk] for r in neighbors]}}


def v6(case, package):
    key = case.event['source']
    obj = case.graph['objects'][key]
    pk = obj['key']['id']
    owner = next(f['id'] for f in obj['fields'] if f['kind'] == 'reference')
    roster = case.graph['targets'][0]
    for initial, prior in [(case.old_data, case.old), (case.new_data, case.new)]:
        rows = initial[key]
        for row in rows:
            related = [r for r in rows if r[owner] == row[owner] and r[pk] != row[pk]]
            if not related:
                continue
            legitimate = {**initial, key: tuple(r for r in rows if r[pk] != row[pk])}
            overbroad = {**initial, key: tuple(r for r in rows if r[owner] != row[owner])}
            try:
                new = independently_evaluate(case.graph, legitimate)
                wrong = independently_evaluate(case.graph, overbroad)
            except (ValueError, ArithmeticError, KeyError):
                continue
            if new[roster] and consequence(case.graph, new, prior) and consequence(case.graph, wrong, new):
                break
        else:
            continue
        break
    else:
        raise ValueError('Single-record cancellation and whole-object cancellation are not separately observable')
    restored = emit(case, package, case.raw[key], rows, numeric=number_fields(case.graph, key),
                    status='本期更正前来源。发布时执行已批准的单笔撤销。')
    if independently_evaluate(case.graph, {**initial, key: tuple(r for r in restored if r[pk] != row[pk])}) != new:
        raise ValueError('Cancellation does not round-trip through the public input')
    g = deepcopy(case.graph)
    marker = {'id': 'record_active', 'label': '是否计入本期（1＝计入，0＝撤销）', 'kind': 'number', 'unit': {}}
    g['objects'][key]['fields'].append(marker)
    left = {**prior, key: tuple({**r, 'record_active': 1} for r in rows)}
    right = {**new, key: tuple({**r, 'record_active': int(r[pk] != row[pk])} for r in rows)}
    event = {**case.event, 'record': row[pk], 'field': 'record_active', 'before': 1, 'after': 0}
    render(case, package, g, left, right, event=event, cancellation=(obj['label'], row[pk], owner))
    return {'graph': g, 'old': left, 'new': right, 'wrong': wrong, 'rows': sum(map(len, legitimate.values())),
            'witness': {'cancel_only': row[pk], 'preserve': [r[pk] for r in related], 'parent': row[owner]}}


def piecewise(graph, base, output, field, group, special, boundary):
    state = {key: base[key] for key in graph['objects']}
    for rule in graph['productions']:
        key, args, op = rule['output'], rule['program_parameters'], rule['op']
        x = [state[name] for name in rule['inputs']]
        if key != output:
            state[key] = execute_step(op, args, x)
            continue
        ordinary = tuple(row for row in x[0] if row[group] != special)
        exception = tuple(row for row in x[0] if row[group] == special)
        sql = (*execute_step(op, args, [ordinary]), *execute_step(op, {**args, 'threshold': str(boundary)}, [exception]))
        result = tuple(r for r in x[0] if COMPARISONS[args['comparison']](
            Fraction(r[field]), Fraction(boundary if r[group] == special else args['threshold'])))
        if len(sql) != len(result) or any(r not in sql for r in result):
            raise ValueError('Independent policy execution does not agree')
        state[key] = result
    return state


def cut_rule(case):
    # Use existing thresholds on the decision object's own metrics.
    return {
        'procurement': ('qualified_suppliers', 'supplier_category'),
        'hotel': ('revenue_qualified_hotels', 'target_profile_ref'),
        'inventory': ('priority_review_warehouses', 'operating_region'),
    }[case.name]


def v7(case, package):
    target, group = cut_rule(case)
    candidates = (target, 'qualified_hotels') if case.name == 'hotel' else (target,)
    for target in candidates:
        result = policy_variant(case, package, target, group)
        if result is not None:
            return result
    raise ValueError('A clear category exception does not yield a distinguishable publication')


def policy_variant(case, package, target, group):
    rule = next(r for r in case.graph['productions'] if r['output'] == target)
    params = rule['program_parameters']
    field = params['field']
    _, cut, _, _ = CASES[case.name]
    rows = case.new[cut]
    for special in sorted({r[group] for r in rows}):
        boundaries = {Fraction(r[field]) for r in rows if r[group] == special}
        for boundary in sorted(boundaries | {v + 1 for v in boundaries}):
            selected = piecewise(case.graph, case.new, target, field, group, special, boundary)
            prior = piecewise(case.graph, case.old, target, field, group, special, boundary)
            if selected[case.graph['targets'][0]] and consequence(case.graph, selected, case.new, membership=True) and consequence(case.graph, selected, prior):
                break
        else:
            continue
        break
    else:
        return None
    titles = case.graph['nodes']
    relation = {'GE': '≥', 'LE': '≤', 'GT': '>', 'LT': '<', 'EQ': '='}[params['comparison']]
    policy = (f'对{titles[rule["inputs"][0]]["label"]}逐条适用类别门槛。'
              f'当 {group} 取 {special} 时，要求 {field} {relation} {boundary}。'
              f'其余类别要求 {field} {relation} {params["threshold"]}。'
              f'结果记为{titles[target]["label"]}。')
    i = case.graph['productions'].index(rule) + 1
    render(case, package, case.graph, prior, selected, policy_overrides={f'policy.step.{i}': policy})
    return {'old': prior, 'new': selected, 'wrong': case.new,
            'witness': {'exception': special, 'ordinary': params['threshold'], 'exception_threshold': str(boundary)}}


def capacity(case, state, amount, limit):
    _, cut, pk, _ = CASES[case.name]
    roster_node, count_node, total_node = case.graph['targets']
    rows = tuple(r for r in state[cut] if r[pk] in gate(case, state))
    if not rows:
        raise ValueError('No candidate for the capacity policy')
    params = {'score': amount, 'order': 'DESC', 'keys': [pk]}
    ranked = execute_step('RANK', params, [rows])
    kept = execute_step('TOP_K', {'k': limit}, [ranked])
    roster = execute_step('PROJECT_SET', {'field': pk}, [kept])
    total = execute_step('TOTAL', {'field': amount}, [kept])
    if roster != {r[pk] for r in sorted(rows, key=lambda r: (-r[amount], r[pk]))[:limit]}:
        raise ValueError('Independent capacity execution does not agree')
    return {**state, roster_node: roster, count_node: len(roster), total_node: total}


def v8(case, package):
    roster, _, total = case.graph['targets']
    amount = next(r['program_parameters']['field'] for r in case.graph['productions'] if r['output'] == total)
    entity = case.event['entity']
    for limit in range(1, len(case.graph['entities'])):
        old, new = (capacity(case, s, amount, limit) for s in (case.old, case.new))
        changed = old[roster] ^ new[roster]
        other = (changed & gate(case, case.old) & gate(case, case.new)) - {entity}
        if entity in changed and other and consequence(case.graph, new, case.new, membership=True):
            break
    else:
        raise ValueError('The frozen correction does not expose an otherwise still-eligible object displaced by a finite quota')
    naive = old[roster] - {entity} | (new[roster] & {entity})
    target, _ = cut_rule(case)
    rule = next(r for r in case.graph['productions'] if r['output'] == target)
    gates = OPERATORS['FILTER_NUM'].describe(['全部业务对象'], rule['program_parameters'])
    notice_policy = (f'本期发布用全批共享名额，替代原发布名单的分组名额。'
                     f'全部候选直接按指标门槛选取，不套用原有入围组限制。{gates}'
                     f'发布名额最多 {limit} 个。候选按 {amount} 从高到低排序，'
                     '金额相同按业务编号 Unicode 升序。只发布容量内名单。人数和金额只统计最终名单。'
                     '因本次更正而递补或退出的对象，即使自己的数据没变，也更新其状态。')
    render(case, package, case.graph, old, new, extra_policy=notice_policy)
    return {'old': old, 'new': new, 'wrong': {**new, roster: naive, case.graph['targets'][1]: len(naive)},
            'witness': {'capacity': limit, 'only_touched': entity, 'missed': sorted(other)}}


def gate(case, state):
    _, cut, pk, _ = CASES[case.name]
    target, _ = cut_rule(case)
    chosen = next(r for r in case.graph['productions'] if r['output'] == target)
    rules = [chosen]
    if case.name == 'hotel':
        rules.append(next(r for r in case.graph['productions'] if r['output'] == 'qualified_hotels'))
    rows = state[cut]
    for rule in rules:
        rows = execute_step('FILTER_NUM', rule['program_parameters'], [rows])
    return frozenset(r[pk] for r in rows)


def v9(case, package):
    old_gate, new_gate = (gate(case, state) for state in (case.old, case.new))
    if new_gate == case.new[case.graph['targets'][0]]:
        raise ValueError('Current and upstream eligibility are observationally identical')
    target, _ = cut_rule(case)
    rules = [next(r for r in case.graph['productions'] if r['output'] == target)]
    if case.name == 'hotel':
        rules.append(next(r for r in case.graph['productions'] if r['output'] == 'qualified_hotels'))
    notes = '；'.join(OPERATORS['FILTER_NUM'].describe(['所有业务对象'], rule['program_parameters']) for rule in rules)
    policy = ('Excel 和 Word 发布最终名单。PPT 记录未考虑排序及名额前的指标门槛状态，覆盖所有对象。'
              f'PPT 只使用以下门槛：{notes} 联合适用全部所列门槛。PPT 中达到门槛记 1，否则记 0。')
    render(case, package, case.graph, case.old, case.new, extra_policy=policy, ppt_gate=(old_gate, new_gate))
    return {'wrong': case.new, 'only_ppt': True,
            'witness': {'upstream_qualified_not_final': sorted(new_gate - case.new[case.graph['targets'][0]])}}


def v10(case, package):
    oracle_path = package / 'private/oracle.json'
    oracle = read(oracle_path)
    checks = {b['evidence_id']: b for b in oracle['evidence_checks']}
    binding = next(b for b in oracle['bindings'] if b['node_id'].startswith('issued.excel.')
                   and checks[b['evidence_id']]['group'] == 'protected')
    anchor = binding['location']['cell']
    number = int(anchor[1:])
    formula_col = f'C{number}'
    for directory in ('public', 'private/reference'):
        path = package / directory / NATIVE[0]
        workbook = load_workbook(path)
        sheet = workbook[binding['location']['sheet']]
        sheet['C4'] = '记录完整性（保留公式）'
        sheet[formula_col] = f'=IF(A{number}<>"",1,0)'
        sheet[f'D{number}'] = '审核备注：本期已核对'
        sheet.column_dimensions['C'].width = 28
        sheet.column_dimensions['D'].width = 28
        workbook.save(path)
    original, expected = (snapshot(package / directory, NATIVE) for directory in ('public', 'private/reference'))
    if original.keys() != expected.keys():
        raise ValueError('Native inventories differ after adding protected Excel neighbors')
    oracle['checks'] = [{'object': key, 'group': 'protected' if original[key] == expected[key] else 'required',
                         'expected': expected[key]} for key in sorted(expected)]
    write(oracle_path, oracle)
    manifest(package)
    notice(case, package, '复核报表的相邻「记录完整性」含需要保留的有效公式，右边还有审核备注。请只修改发生业务变化的值，保留相邻公式和备注。')
    return {'formula': {'sheet': binding['location']['sheet'], 'cell': formula_col, 'same_value': 1},
            'witness': {'entity': binding['label'].split(' · ')[0], 'formula_replaced_with_value': formula_col}}


def manifest(package):
    write(package / 'private/native_manifest.json', {
        field: {name: digest(package / path / name) for name in NATIVE}
        for field, path in [('public_sha256', 'public'), ('reference_sha256', 'private/reference')]})


def render(case, package, graph, old, new, *, event=None, cancellation=None, policy_overrides=None,
           extra_policy=None, ppt_gate=None):
    event = event or case.event
    placement = dict.fromkeys(graph['objects'], 'excel')
    slots, before, after, _, _, _, event_node = surfaces(graph, old, new, event, placement)
    selected = [slot for slot in slots if slot['node_id'] == event_node or
                slot['node_id'].startswith(('issued.', 'policy.step.')) or
                slot['node_id'] in ('policy.scope', 'policy.publication')]
    for key, value in (policy_overrides or {}).items():
        before[key] = after[key] = value
    if extra_policy:
        selected.append({'node_id': 'policy.additional', 'role': 'policy', 'file': 'word', 'label': '本期补充口径'})
        before['policy.additional'] = after['policy.additional'] = extra_policy
    prompt = case.prompt
    if policy_overrides or extra_policy:
        prompt += '\n政策以 policy.docx 本期的完整口径及其中列明的例外、补充规则为准。\n'
    if cancellation:
        title, record, field = cancellation
        lines = prompt.splitlines()
        for i, line in enumerate(lines):
            if line.startswith('报告日期为'):
                date = line.split('。', 1)[0]
                lines[i] = (f'{date}。已批准撤销「{title}」编号 {record} 这一笔记录的本期贡献。'
                            f'按记录编号排除本笔资料，即使同一 {field} 还有其他记录也应保留。'
                            '现行报表记录的本笔状态由 1 改为 0。适用 policy.docx 的本期统一复核口径。')
            if line.startswith('本期来源材料均已纳入'):
                lines[i] = ('本期来源资料保留原记录。计算时仅排除上述一笔，来源文件原样封存。'
                            '现行待编辑报告仍是撤销前版本。只用报告期间的本期资料计算，按精确值计算。')
        prompt = '\n'.join(lines) + '\n'
    if ppt_gate:
        rule_label = '是否达到指标门槛'
        for slot in selected:
            key = slot['node_id']
            if key.startswith('issued.ppt.'):
                entity = slot['category']
                slot.update(label=f'{entity} · {rule_label}', series=rule_label,
                            chart=f'{rule_label}（1＝达到，0＝未达到）')
                before[key], after[key] = entity in ppt_gate[0], entity in ppt_gate[1]
        status = publication_status(graph['nodes'][graph['targets'][0]]['label'])
        before['policy.publication'] = after['policy.publication'] = (
            'Excel 最终名单标记以现行 Word 发布名单为准。PPT 单独发布未排名前的门槛状态。')
        prompt = '\n'.join(f'- briefing.pptx：更新「{rule_label}」原生表、图表和内嵌表。'
                           '不同于最终名单，PPT 记录所有对象的门槛结果。'
                           if line.startswith('- briefing.pptx：') else
                           line.replace(status['explanation'], 'Excel 的最终状态标记按 Word 最终名单填写。')
                           for line in prompt.splitlines()) + '\n'

    scratch = package / 'rendered'
    keys = {slot['node_id'] for slot in selected}
    build_layout(scratch, selected, {k: before[k] for k in keys}, {k: after[k] for k in keys},
                 prompt, ppt_size='long', title=graph['title'])
    for path in (scratch / 'public').iterdir():
        path.replace(package / 'public' / path.name)
    for item in (scratch / 'private').iterdir():
        destination = package / 'private' / item.name
        if item.is_dir():
            for path in item.iterdir():
                path.replace(destination / path.name)
            item.rmdir()
        else:
            item.replace(destination)
    (scratch / 'public').rmdir()
    (scratch / 'private').rmdir()
    scratch.rmdir()


def reject_negative(case, package, frozen, oracle, options):
    reference = package / 'private/reference'
    before = {entry['node_id']: entry['after'] for entry in oracle['evidence_checks']}
    after = dict(before)
    bad = package / 'private/negative'
    if 'formula' in options:
        copytree(reference, bad)
        formula = options['formula']
        path = bad / NATIVE[0]
        workbook = load_workbook(path)
        workbook[formula['sheet']][formula['cell']] = formula['same_value']
        workbook.save(path)
    else:
        wrong = options['wrong']
        graph = options.get('graph', case.graph)
        roster, *reports = graph['targets']
        for binding in oracle['bindings']:
            key = binding['node_id']
            if key.startswith(('issued.excel.', 'issued.ppt.')):
                if options.get('only_ppt') and not key.startswith('issued.ppt.'):
                    continue
                after[key] = binding['label'].split(' · ', 1)[0] in wrong[roster]
            elif key == 'issued.roster' and not options.get('only_ppt'):
                after[key] = ', '.join(sorted(wrong[roster]))
            elif key.startswith('issued.report.') and not options.get('only_ppt'):
                node = reports[int(key.rsplit('.', 1)[1])]
                after[key] = float(round(Fraction(wrong[node]), 4))
        patch_reference(reference, bad, oracle['bindings'], before, after, files=FILES)
    for name in frozen['supplementary']:
        copy2(package / 'public' / name, bad / name)
    score = grade_submission(bad, oracle, frozen)
    failures = [row for row in score['checks'] if not row['pass']]
    relevant = [row['object'] for row in failures if
                row['group'] == ('protected' if 'formula' in options else 'semantic')]
    if score['pass'] or not relevant:
        raise ValueError('The controlled error did not fail an object-level check')
    write(package / 'private/negative_score.json', score)
    return relevant


BUILDERS = dict(zip(DESIGN, (v1, v2, v3, v4, v5, v6, v7, v8, v9, v10), strict=True))


def build_one(case, version, package, *, run_contract):
    copytree(case.base, package)
    old_freeze = package / 'private/freeze.json'
    old_freeze.unlink()
    options = BUILDERS[version](case, package)
    sources = sorted(files(package))
    if len(sources) != len(files(case.base)):
        raise ValueError('The total number of source files changed')
    task = f'{case.name}__{version}'
    frozen = freeze_packages({task: package}, original_oracle=True, supplementary=sources)[task]
    frozen.update(supplementary=sources, topic=case.name, layout=version, scope_in_task=True,
                  minimum_depth=None, minimum_files=None)
    oracle = read(package / 'private/oracle.json')
    failures = reject_negative(case, package, frozen, oracle, options)
    graph = options.get('graph', case.graph)
    current = options.get('new', case.new)
    base_oracle = read(case.base / 'private/oracle.json')
    base_changes, changes = [[sum(row['group'] == key for row in value['checks'])
                             for key in ('required', 'protected')] for value in (base_oracle, oracle)]
    rows = sum(map(len, case.new_data.values()))
    detail = {'task': task, 'case': case.name, 'factor': version, 'metrics': {
        'source_files': [len(files(case.base)), len(sources)],
        'source_bytes': [sum((case.base / 'public' / p).stat().st_size for p in files(case.base)),
                         sum((package / 'public' / p).stat().st_size for p in sources)],
        'effective_sources': [len(case.raw), options.get('effective_sources', len(case.raw))],
        'effective_records': [rows, options.get('rows', rows)],
        'physical_duplicate_rows_added': options.get('physical_rows_extra', 0),
        'decision_objects': [len(case.graph['entities']), len(graph['entities'])],
        'required_native_objects': [base_changes[0], changes[0]],
        'protected_native_objects': [base_changes[1], changes[1]],
        'gt_changed': published(graph, current) != published(case.graph, case.new)
                      or options.get('only_ppt', False)},
        'witness': options['witness'], 'negative_detected': failures,
        'oracle_sha256': frozen['oracle_sha256'], 'instruction_sha256': frozen['public_sha256']['instruction.md'],
        'design_lock': run_contract}
    write(package / 'private/freeze.json', frozen)
    write(package / 'private/proof.json', detail)
    return frozen, detail
