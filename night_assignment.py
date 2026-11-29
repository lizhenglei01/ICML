"""Matched attribution tasks driven by independent frozen Office business graphs."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta
from fractions import Fraction
from pathlib import Path
import random
from shutil import copy2
from zipfile import ZipFile

from docx import Document
from openpyxl import load_workbook

from multifile_reconstruction.reasoning_graph_mvp.logic_first.business_view import unit_text
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_office import (
    BUSINESS_FILES, build_layout, equal_value, grade, patch_reference, read_observations, structural_key,
)
from multifile_reconstruction.reasoning_graph_mvp.logic_first.program_operators import OPERATORS
from multifile_reconstruction.reasoning_graph_mvp.logic_first.unified_office import publication_status
from office_difficulty_eval import apply, independently_evaluate, published
from office_lineage_eval import read_table, spreadsheet
from research_archive import ROOT, digest, read, write


CASE_POOL = {
    'procurement': (41711, 41712, 41713),
    'hotel': (41721, 41722, 41723),
    'inventory': (41731, 41732, 41733),
    'logistics': (41741, 41742, 41743),
    'finance': (41751, 41752, 41753),
    'procurement_quality': (41761, 41762, 41763),
}
MATCHED = ROOT / 'artifacts/automatic_business_difficulty_20261129/matched'
QUALITY = ROOT / 'artifacts/automatic_business_unified_20261127/case/private'
# Different source graphs and tables, rather than relabels of a common graph.
SOURCES = {
    **{case: MATCHED / case / 'A/private' for case in CASE_POOL if case != 'procurement_quality'},
    'procurement_quality': QUALITY,
}
SEMANTICS = {
    'procurement': ('purchase_orders', 'order_supplier_id', '交付单',
                    '滨河接货区', '河畔卸货口', '按新清单混托且补贴双码', '混托双码交付', '常规分箱交付'),
    'hotel': ('monthly_operations', 'hotel_ref', '运营归集单',
              '西港会务中心', '西港会议层', '同批团房退订后转公共账', '会务公账结转', '散客账补录'),
    'inventory': ('closing_lots', 'lot_warehouse_ref', '盘点补登单',
                  '南站周转场', '南站临时库位', '补贴破损标签后再封箱', '破签重封复点', '整箱盲盘'),
    'logistics': ('service_observations', 'route_ref', '站点留存条',
                  '产业园中转点', '园区卸车台', '中途换冷藏箱并二次测温', '冷藏转运双次测温', '常温直送'),
    'finance': ('closing_batches', 'reporting_unit_ref', '结账交接单',
                '前海共享台', '前海结账窗口', '预收款作原路冲销后再确认', '预收反冲后确认', '当期直接入账'),
    'procurement_quality': ('delivery_batches', 'batch_order_id', '验收复检单',
                            '北站质检台', '北站复验窗口', '内外封签拆开后分别复检', '双层封签分项复检', '外观抽检'),
}
PENDING = '待核归属'
REGISTER = '受理登记.xlsx'
EVIDENCE = '来件复核.docx'


def _with_owner(data, source, index, field, owner):
    rows = list(data[source])
    rows[index] = {**rows[index], field: owner}
    return {**data, source: tuple(rows)}


def _world(graph, data, source, field, rng):
    objects = graph['objects']
    target = next(item['target'] for item in objects[source]['fields'] if item['id'] == field)
    key = objects[target]['key']['id']
    owners = [row[key] for row in data[target]]
    indices = list(range(len(data[source])))
    rng.shuffle(indices)
    counts = Counter(row[field] for row in data[source])
    for index in indices:
        if counts[data[source][index][field]] < 2:
            continue  # Both counterfactual worlds keep their common groups populated.
        for wrong in rng.sample(owners, len(owners)):
            true = data[source][index][field]
            if wrong == true:
                continue
            try:
                observed = independently_evaluate(graph, data)
                other = independently_evaluate(graph, _with_owner(data, source, index, field, wrong))
                correct, alternate = published(graph, observed), published(graph, other)
            except (ValueError, KeyError, ArithmeticError):
                continue
            if correct[0] and alternate[0] and correct != alternate:
                return target, index, true, wrong, correct, alternate
    raise ValueError('No single reassignment changes a final business result without dropping a group')


def _rename_transactions(graph, data, source, rng):
    """Make every ID from this source opaque and update its inbound references."""
    primary = graph['objects'][source]['key']['id']
    numbers = rng.sample(range(10000, 99999), len(data[source]))
    mapping = {row[primary]: f'R{number}' for row, number in zip(data[source], numbers, strict=True)}
    result = {}
    for key, rows in data.items():
        columns = {field['id'] for field in graph['objects'][key]['fields']
                   if field['kind'] == 'reference' and field['target'] == source}
        if key == source:
            columns.add(primary)
        changed = [{name: mapping[value] if name in columns else value for name, value in row.items()}
                   for row in rows]
        rng.shuffle(changed)
        result[key] = tuple(changed)
    return result


def _render_evidence(case, public, graph, record, owners, rng):
    _, _, channel, site, alias, observation, service, alternate = SEMANTICS[case]
    true, wrong = owners
    occurrence = datetime(2025, 12, 12, 10, 15)

    def entry(owner, revision, status, effect, range_name, start='09:00', end='11:30'):
        return {
            '对象编号': owner, '版本': revision, '批复状态': status,
            '生效时间': effect, '作业点': site, '作业范围': range_name,
            '时段起': start, '时段止': end,
        }

    before = (occurrence - timedelta(days=1)).strftime('%Y-%m-%d %H:%M')
    current = (occurrence - timedelta(hours=2)).strftime('%Y-%m-%d %H:%M')
    future = (occurrence + timedelta(hours=2)).strftime('%Y-%m-%d %H:%M')
    rows = [
        entry(true, 1, '已批复', before, alternate),
        entry(true, 2, '已批复', current, service),
        entry(true, 3, '待批复', current, alternate),
        entry(wrong, 1, '已批复', before, service),
        entry(wrong, 2, '已批复', current, alternate),
        entry(wrong, 3, '已批复', future, service),
    ]
    rng.shuffle(rows)
    spreadsheet(public / REGISTER, rows, '作业承办对象历史批复', graph['period'],
                '保留各版及待批复记录，按业务发生时点核对。')
    document = Document()
    document.add_heading(f'{channel}｜现场留存件', 0)
    document.add_paragraph(
        f'记录号：{record}；发生时点：{occurrence:%Y-%m-%d %H:%M}；作业点简称：{alias}；'
        f'现场记述：{observation}。'
    )
    document.add_paragraph(
        '一线凭证只记作业，不记负责对象。收件组复核后在季度发布表填负责对象编号。'
    )
    document.save(public / EVIDENCE)
    return {
        'scene': f'现场的「{alias}」为登记用名「{site}」；'
                 f'现场记述「{observation}」归入作业范围「{service}」。',
        'receipt': {'record': record, 'occurred_at': occurrence.isoformat(), 'site': site,
                    'scope': service, 'observed_prose': observation},
    }


def _evidence_proof(public, graph, record, expected):
    from re import fullmatch

    terms = [paragraph.text for paragraph in Document(public / BUSINESS_FILES['word']).paragraphs
             if '现场术语' in paragraph.text]
    scene, = terms
    meanings = fullmatch(r'.*现场的「([^」]+)」为登记用名「([^」]+)」；'
                         r'现场记述「([^」]+)」归入作业范围「([^」]+)」。', scene)
    if not meanings:
        raise ValueError('No reproducible site and scope mapping in the public policy')
    alias, site, observation, service = meanings.groups()
    receipt = Document(public / EVIDENCE).paragraphs[1].text
    parsed = fullmatch(
        r'记录号：([^；]+)；发生时点：([^；]+)；作业点简称：([^；]+)；现场记述：(.+)。',
        receipt,
    )
    if not parsed or parsed[1] != record or parsed.groups()[2:] != (alias, observation):
        raise ValueError('The rendered receipt does not identify the frozen incident')
    timestamp = datetime.fromisoformat(parsed[2])
    rows = read_table(public / REGISTER, graph['period'], {'版本'})
    owners = sorted({row['对象编号'] for row in rows})
    candidates = {}
    for owner in owners:
        approved = [row for row in rows if row['对象编号'] == owner and row['批复状态'] == '已批复'
                    and datetime.fromisoformat(row['生效时间']) <= timestamp]
        if len({row['版本'] for row in approved}) != len(approved) or not approved:
            raise ValueError('Approval history does not resolve a single current version')
        current = max(approved, key=lambda row: row['版本'])
        failures = []
        if current['作业点'] != site:
            failures.append('作业点不匹配')
        if not current['时段起'] <= timestamp.strftime('%H:%M') <= current['时段止']:
            failures.append('发生时点不属于授权时段')
        if current['作业范围'] != service:
            failures.append(f"截至发生时点最新已批复版本的范围为「{current['作业范围']}」，现场实际为「{service}」")
        candidates[owner] = {
            'current_approval': {**current, '版本': int(current['版本'])},
            'contradictions': failures,
            'relevant_clues': [f'作业点 {site}', f'发生时点 {timestamp:%Y-%m-%d %H:%M}', f'作业范围 {service}'],
            'plausible_decoy_versions': [int(row['版本']) for row in rows if row['对象编号'] == owner
                                        and row['作业范围'] == service and row != current],
        }
    valid = [owner for owner, proof in candidates.items() if not proof['contradictions']]
    if len(owners) != 2 or valid != [expected] or not all(
            candidates[owner]['plausible_decoy_versions'] for owner in owners if owner != expected):
        raise ValueError('The public evidence does not support exactly one owner plus a plausible alternative')
    return candidates


def _policy(graph, source, field, record, scene):
    roster, *numbers = graph['targets']
    titles = {key: node['label'] for key, node in graph['nodes'].items()}
    status = publication_status(titles[roster])
    policy = [
        ('归属口径', '对受理登记的每个对象，只取在现场发生时点之前或同时生效的已批复版本中版本号最高者。'
         '候选对象须同时匹配作业点、获准作业范围、当天授权时段。待批复及未生效的不参与匹配。'),
        ('现场术语', scene),
        ('录入说明', f'来件复核所列 {record} 是唯一一笔未定归属的记录。在 {source} 补入其 {field} 后，'
         '与现成的其余业务记录一起走下面的常规计算。原始证据表保持不变，只在发布表填写。'),
        ('数值与范围', '复核报表和简报的初始标记均为待填写占位，0 不代表已经完成归属判断。'
         '计算中不先舍入，最终金额保留至多四位小数，正中用四舍六入五成双。'),
        ('名单发布', status['explanation'] + '名单用英文逗号加空格分隔，按编号 Unicode 升序。'),
        ('账册说明', '、'.join(f'{key} 对应「{item["label"]}」' for key, item in graph['objects'].items()) + '。'),
        *[(f'计算口径 {i + 1:02}',
           f'{OPERATORS[rule["op"]].describe(rule["inputs"], rule["program_parameters"])}'
           f'结果记为 {rule["output"]}（{titles[rule["output"]]}）。')
          for i, rule in enumerate(graph['productions'])],
    ]
    slots, defaults = [], {}

    def add(node, file, role, label, empty, **extra):
        slots.append({'node_id': node, 'file': file, 'role': role, 'label': label, **extra})
        defaults[node] = empty

    for i, (label, value) in enumerate(policy):
        add(f'policy.{i}', 'word', 'policy', label, value)
    add('owner', 'excel', 'output', f'{record} 归属对象编号', PENDING)
    for i, entity in enumerate(graph['entities']):
        label = f'{entity} · {status["label"]}'
        add(f'issued.excel.{i}', 'excel', 'output', label, False, boolean_encoding='numeric')
        add(f'issued.ppt.{i}', 'ppt', 'output', label, False,
            chart=status['legend'], series=status['label'], category=entity)
    add('issued.roster', 'word', 'output', titles[roster], '待发布')
    for i, key in enumerate(numbers):
        unit = graph['nodes'][key]['unit']
        label = titles[key]
        if unit and '（' not in label:
            label += f'（{unit_text(unit)}）'
        add(f'issued.report.{i}', 'word', 'output', label, -1)
    return slots, defaults, status


def _values(graph, defaults, owner, results):
    roster, *numbers = results
    output = {**defaults, 'owner': owner, 'issued.roster': ', '.join(roster)}
    for i, entity in enumerate(graph['entities']):
        output[f'issued.excel.{i}'] = output[f'issued.ppt.{i}'] = entity in roster
    for i, scalar in enumerate(numbers):
        output[f'issued.report.{i}'] = Fraction(scalar)
    return output


def _read_assets(graph, data, source, field, index, public):
    raw_names = {}
    readback = {}
    for key, rows in data.items():
        label = graph['objects'][key]['label']
        filename = f'{key}.xlsx'
        raw_names[key] = filename
        actual = list(rows)
        if key == source:
            actual[index] = {**actual[index], field: PENDING}
        spreadsheet(public / filename, actual, label, graph['period'], '已归集原始资料，待核单列')
        numeric = {column['id'] for column in graph['objects'][key]['fields'] if column['kind'] == 'number'}
        readback[key] = read_table(public / filename, graph['period'], numeric)
        if readback[key] != tuple(actual):
            raise ValueError(f'Office readback changed a source table: {key}')
    return raw_names, readback


def _leak_audit(public, source, field, index, readback, record, native):
    if readback[source][index][field] != PENDING or not record.startswith('R'):
        raise ValueError('Raw row must have a neutral record ID and a masked owner')
    if any(record in path.name for path in public.iterdir()):
        raise ValueError('A file name leaks an individual record')
    for path in public.glob('*.xlsx'):
        workbook = load_workbook(path)
        try:
            for sheet in workbook:
                if (sheet.sheet_state != 'visible' or any(col.hidden for col in sheet.column_dimensions.values())
                        or any(row.hidden for row in sheet.row_dimensions.values())):
                    raise ValueError(f'Hidden rows of evidence in {path.name}')
                # Only the unrelated built-in archive count is formula-bearing.
                for row in sheet:
                    for cell in row:
                        if cell.data_type == 'f' and (path.name != BUSINESS_FILES['excel'] or
                                                     'Archive check' not in sheet.title or
                                                     not str(cell.value).startswith('=SUM(')):
                            raise ValueError(f'Accessible computed attribution in {path.name}: {cell.coordinate}')
        finally:
            workbook.close()
        with ZipFile(path) as archive:
            if any('/externalLinks/' in name or 'pivotCache' in name for name in archive.namelist()):
                raise ValueError('Accessible external pivot or formula material')
    observations = read_observations(public, [item for item in native['bindings'] if item['role'] == 'output'])
    for item in observations:
        key, value = item['node_id'], item['value']
        wanted = PENDING if key == 'owner' else ('待发布' if key == 'issued.roster' else
                                                (-1 if key.startswith('issued.report.') else False))
        if not equal_value(value, wanted):
            raise ValueError('A prefilled report carries information about the correct output')
    return {
        'masked_field': field, 'record_id': record, 'opaque_source_ids': True,
        'raw_row_order_independently_shuffled': True, 'file_names_only_identify_doc_or_table': True,
        'visible_only': True, 'formula_scope': 'unrelated archive count only',
        'native_summary_readback': 'all output slots are explicit placeholders',
    }


def _checks_group(checks):
    report = {}
    for name in ('attribution', 'downstream', 'native', 'protected'):
        selected = [item for item in checks if item['group'] == name]
        report[name] = {'passed': sum(item['pass'] for item in selected), 'total': len(selected),
                        'pass': bool(selected) and all(item['pass'] for item in selected)}
    return report


def score_submission(root: Path, submission: Path) -> dict:
    root, submission = Path(root), Path(submission)
    oracle = read(root / 'private/oracle.json')
    provenance = read(root / 'private/attribution.json')
    full_grade = grade(submission, oracle)
    output_keys = set(provenance['native_output_objects'])
    checks = [
        {**item, 'group': 'native' if item['group'] in {'required', 'structure'} or item['object'] in output_keys
         else 'protected'}
        for item in full_grade['checks'] if item['group'] != 'semantic'
    ]
    asset_status = []
    for filename, expected in provenance['support_sha256'].items():
        path = submission / filename
        actual = digest(path) if path.is_file() and not path.is_symlink() else None
        check = {'group': 'protected', 'object': filename, 'pass': actual == expected,
                 'expected': expected, 'observed': actual}
        checks.append(check)
        asset_status.append(check['pass'])
    for item in oracle['files']:
        checks.append({'group': 'native', 'object': f'{item} present',
                       'pass': (submission / item).is_file() and not (submission / item).is_symlink()})
    truth = {item['evidence_id']: item for item in oracle['evidence_checks']}
    observed = {}
    for binding in (item for item in oracle['bindings'] if item['role'] == 'output'):
        key, evidence_id = binding['node_id'], binding['evidence_id']
        error = None
        try:
            result, = read_observations(submission, [binding])
            actual = result['value']
        except Exception as exc:
            # A different output file can still prove assignment even if another will not parse.
            actual, error = None, type(exc).__name__
        item = {'group': 'attribution' if key == 'owner' else 'downstream',
                'object': evidence_id, 'file': binding['file'], 'location': binding['location'],
                'expected': truth[evidence_id]['after'], 'observed': actual,
                'pass': error is None and equal_value(actual, truth[evidence_id]['after'])}
        if error:
            item['read_error'] = error
        checks.append(item)
        observed[key] = actual
    groups = _checks_group(checks)
    owner = observed['owner']
    report_nodes = ['issued.roster', *(f'issued.report.{i}' for i in range(len(provenance['correct_output']) - 1))]
    actual_report = [observed[key] for key in report_nodes]
    wrong = provenance['wrong_output']
    wrong_report = [', '.join(wrong[0]), *(float(Fraction(value)) for value in wrong[1:])]
    match_wrong = all(equal_value(value, expected) for value, expected in zip(actual_report, wrong_report, strict=True))
    if owner == provenance['incorrect_owner'] and match_wrong:
        reason = 'observed_misattribution_and_matching_wrong_world'
    elif owner == provenance['incorrect_owner']:
        reason = 'observed_misattribution_downstream_not_confirmed'
    elif match_wrong:
        reason = 'wrong_world_numbers_without_attribution_evidence'
    elif owner == provenance['correct_owner'] and not groups['downstream']['pass']:
        reason = 'correct_owner_downstream_divergence'
    elif not groups['attribution']['pass'] or not groups['downstream']['pass']:
        reason = 'unresolved'
    else:
        reason = 'none'
    return {
        'pass': full_grade['pass'] and all(asset_status) and all(item['pass'] for item in checks),
        'groups': groups, 'checks': checks, 'diagnostics': [{
            'attribution': {'record': provenance['record'], 'expected': provenance['correct_owner'],
                            'observed': owner, 'wrong_candidate': provenance['incorrect_owner']},
            'published_observed': actual_report, 'published_after_wrong_owner': wrong_report,
            'consistent_with_wrong_owner': match_wrong, 'mechanism': reason,
        }],
    }


def build_case(case_id: str, root: Path, seed: int) -> dict:
    root = Path(root)
    if seed not in CASE_POOL[case_id]:
        raise ValueError('Seed was not registered')
    existing = SOURCES[case_id]
    graph, truth = read(existing / 'graph.json'), read(existing / 'truth.json')
    source, field, *_ = SEMANTICS[case_id]
    rng = random.Random(seed)
    original = {key: tuple(truth['nodes'][key]['before']) for key in graph['objects']}
    original = apply(original, truth['event'], truth['event']['after'])
    data = _rename_transactions(graph, original, source, rng)
    target, index, owner, wrong, expected, counterfactual = _world(
        graph, data, source, field, rng,
    )
    source_pk = graph['objects'][source]['key']['id']
    record = data[source][index][source_pk]
    scene_site, scene_alias, observation, service = SEMANTICS[case_id][3:7]
    scene = f'现场的「{scene_alias}」为登记用名「{scene_site}」；现场记述「{observation}」归入作业范围「{service}」。'
    slots, placeholders, status = _policy(graph, source, field, record, scene)
    expected_values = _values(graph, placeholders, owner, expected)
    wrong_values = _values(graph, placeholders, wrong, counterfactual)
    editable = list(BUSINESS_FILES.values())
    report_labels = '、'.join(graph['nodes'][name]['label'] for name in graph['targets'])
    target_name = graph['objects'][target]['label']
    base_prompt = (
        f'# {graph["title"]}｜归属复核\n\n'
        f'复核期为 {graph["period"]}。请根据来源台账、{REGISTER}、{EVIDENCE}和 '
        f'{BUSINESS_FILES["word"]} 的业务口径，为记录 {record} 核对唯一承办对象（{target_name}）。'
        f'将其按核实归属纳入本期，其他记录按提供的字段取用。\n\n'
        f'1. 在 {BUSINESS_FILES["excel"]} 的发布表填「{record} 归属对象编号」，并更新每个对象的「{status["label"]}」；'
        '用数值 1 表示进入名单，0 表示没有进入。\n'
        f'2. 在 {BUSINESS_FILES["word"]} 的发布结论更新 {report_labels}。保留原有标签和规则段落。\n'
        f'3. 在 {BUSINESS_FILES["ppt"]} 更新同一名单的数值标记，包括原生表格、图表缓存、内嵌数据。'
        '保留其他内容及版式。\n\n'
        '初版发布文件的 0 标记、-1 汇总及待填写字段均为占位。'
        '只有这三份发布文件可编辑；原始台账、凭证及受理登记保持原样。\n'
    )
    clue = f'\n本期复核范围给定：记录 {record} 属于对象编号 {owner}。\n'
    # B is the common prompt. A appends just one clue paragraph.
    build_layout(root / 'B', slots, placeholders, expected_values, base_prompt,
                 title=graph['title'], ppt_size='long')
    public = root / 'B/public'
    private = root / 'private'
    (root / 'B/private').rename(private)
    oracle = read(private / 'oracle.json')
    evidence = _render_evidence(case_id, public, graph, record, (owner, wrong), rng)
    candidates = _evidence_proof(public, graph, record, owner)
    raw, readback = _read_assets(graph, data, source, field, index, public)
    truth_after_readback = published(graph, independently_evaluate(
        graph, _with_owner(readback, source, index, field, owner),
    ))
    wrong_after_readback = published(graph, independently_evaluate(
        graph, _with_owner(readback, source, index, field, wrong),
    ))
    if truth_after_readback != expected or wrong_after_readback != counterfactual or truth_after_readback == wrong_after_readback:
        raise ValueError('Both attribution worlds must replay from actual public sources and differ on publication')
    leak = _leak_audit(public, source, field, index, readback, record, oracle)
    supportive = sorted(set(raw.values()) | {REGISTER, EVIDENCE})
    support_sha = {filename: digest(public / filename) for filename in supportive}
    info = {
        'case': case_id, 'seed': seed, 'record': record, 'source': source, 'owner_field': field,
        'correct_owner': owner, 'incorrect_owner': wrong, 'candidate_evidence': candidates,
        'receipt': evidence['receipt'], 'correct_output': expected, 'wrong_output': counterfactual,
        'target_order': graph['targets'], 'support_sha256': support_sha,
        'native_output_objects': sorted({key for item in oracle['bindings'] if item['role'] == 'output'
                                         for key in structural_key(public, item)}),
        'base_graph_sha256': digest(existing / 'graph.json'),
        'base_data_sha256': digest(existing / 'truth.json'),
    }
    write(private / 'attribution.json', info)
    write(private / 'graph.json', graph)
    write(private / 'private_ownership.json', {'source': source, 'record_id': record,
          'field': field, 'correct_value': owner, 'wrong_value': wrong,
          'world_difference_only': [source, record, field]})
    reference, negative = private / 'reference', private / 'negative'
    patch_reference(public, negative, oracle['bindings'], placeholders, wrong_values, files=BUSINESS_FILES)
    for directory in reference, negative:
        for filename in supportive:
            copy2(public / filename, directory / filename)
    positive, wrong_grade, no_change = (score_submission(root, directory)
                                         for directory in (reference, negative, public))
    if (not positive['pass'] or wrong_grade['pass'] or no_change['pass'] or
            wrong_grade['groups']['attribution']['pass'] or wrong_grade['groups']['downstream']['pass'] or
            not wrong_grade['groups']['protected']['pass'] or
            wrong_grade['diagnostics'][0]['mechanism'] != 'observed_misattribution_and_matching_wrong_world'):
        raise ValueError('Reference or counterfactual attribution control scored incorrectly')
    write(private / 'control_scores.json', {'correct': positive, 'wrong_owner': wrong_grade, 'unmodified': no_change})
    other = root / 'A/public'
    other.mkdir(parents=True)
    for path in public.iterdir():
        copy2(path, other / path.name)
    (other / 'instruction.md').write_text(base_prompt + clue, encoding='utf-8')
    if (other / 'instruction.md').read_text() != (public / 'instruction.md').read_text() + clue or any(
            digest(other / path.name) != digest(path) for path in public.iterdir() if path.name != 'instruction.md'):
        raise ValueError('Attribution variants must differ only in the registered prompt clue')
    return {
        'accepted': True, 'case': case_id, 'seed': seed, 'editable_files': editable,
        'input_lineage': {key: info[key] for key in ('base_graph_sha256', 'base_data_sha256')},
        'candidate_evidence': candidates, 'record': record, 'leak_audit': leak,
        'readback': 'public Office files reconstructed correct and wrong owner worlds',
        'downstream_change': {'correct': expected, 'wrong': counterfactual,
                              'different': [node for node, left, right in zip(graph['targets'], expected, counterfactual, strict=True)
                                            if left != right]},
        'acceptance_controls': {key: report['groups'] for key, report in
                                zip(('correct', 'wrong', 'unchanged'), (positive, wrong_grade, no_change), strict=True)},
    }
