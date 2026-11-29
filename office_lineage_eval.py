"""Build the frozen intermediate-table ablation using existing Office business graphs."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from io import BytesIO
from itertools import combinations
from pathlib import Path
import random
from shutil import copy2, copytree
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from docx import Document
from lxml import etree
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from pptx import Presentation
from pptx.util import Inches

from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_agent import freeze_packages
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_office import build_layout, grade, patch_reference, read_observations
from multifile_reconstruction.reasoning_graph_mvp.logic_first.program_operators import OPERATORS
from multifile_reconstruction.reasoning_graph_mvp.logic_first.program_reference import execute_step, reference
from multifile_reconstruction.reasoning_graph_mvp.logic_first.unified_office import publication_status, surfaces
from multifile_reconstruction.reasoning_graph_mvp.logic_first.unified_program import sample
from office_difficulty_eval import NATIVE, apply, independently_evaluate, published
from research_archive import ROOT, digest, read, write

PRIOR = ROOT / 'artifacts' / 'automatic_business_difficulty_20261129' / 'matched'
PROCUREMENT = ROOT / 'artifacts' / 'automatic_business_unified_20261127' / 'case'
# Selection and the exposed table are fixed before any model session.
CASES = {
    'procurement': (PROCUREMENT, 'scored_supplier_categories', 'order_supplier_id', '供应商季度得分表'),
    'hotel': (PRIOR / 'hotel/A', 'quarterly_performance_margins', 'hotel_ref', '酒店季度经营差额表'),
    'inventory': (PRIOR / 'inventory/A', 'review_amount_with_region', 'lot_warehouse_ref', '仓库季度复核金额表'),
}
VARIANTS = ('A', 'B', 'C')
SEED = 20261129


def by_key(rows, key):
    result = {row[key]: row for row in rows}
    if len(result) != len(rows):
        raise ValueError(f'Non-unique business key {key}')
    return result


def suffix(graph, cut, rows):
    """Run only the SQLite rules reachable with the intermediate table as the sole input."""
    state = {cut: rows}
    for rule in graph['productions']:
        if all(key in state for key in rule['inputs']):
            state[rule['output']] = execute_step(
                rule['op'], rule['program_parameters'], [state[key] for key in rule['inputs']])
    if not set(graph['targets']) <= state.keys():
        raise ValueError('The intermediate table is insufficient for the published outputs')
    return state


def spreadsheet(path, rows, title, period, status):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = '业务记录'
    headers = tuple(rows[0])
    sheet.append(headers)
    sheet.freeze_panes = 'B2'
    for cell in sheet[1]:
        cell.fill = PatternFill('solid', fgColor='214B64')
        cell.font = Font(color='FFFFFF', bold=True)
        sheet.column_dimensions[get_column_letter(cell.column)].width = min(46, max(22, len(cell.value) + 3))
    for row in rows:
        sheet.append([str(value) if isinstance(value, Fraction) and value.denominator != 1
                      else int(value) if isinstance(value, Fraction) else value
                      for value in (row[field] for field in headers)])
    sheet.auto_filter.ref = sheet.dimensions
    info = workbook.create_sheet('资料说明')
    for item in [('材料名称', title), ('业务期间', period), ('记录版本', status),
                 ('数值表示', '分数文本 a/b 是精确值，排序或比较前应按数值读取。')]:
        info.append(item)
    info.column_dimensions['B'].width = 65
    workbook.save(path)
    workbook.close()


def read_table(path, expected_period, numeric):
    workbook = load_workbook(path, read_only=False, data_only=False)
    try:
        if workbook.sheetnames != ['业务记录', '资料说明'] or any(
                s.sheet_state != 'visible' or any(c.data_type == 'f' for row in s for c in row)
                for s in workbook):
            raise ValueError(f'Unexpected hidden or executable content in {path.name}')
        if workbook['资料说明']['B2'].value != expected_period:
            raise ValueError(f'Incorrect period marker in {path.name}')
        headers, *data = workbook['业务记录'].values
        return tuple({field: Fraction(str(value)) if field in numeric else value
                      for field, value in zip(headers, row, strict=True)} for row in data)
    finally:
        workbook.close()


def retired_materials(archive, graph, needed_xlsx):
    """Create distinct closed-period exports and closeout reports from sampled prior-period data."""
    archive.mkdir()
    year, quarter = graph['period'].split('-Q')
    stop = int(year) * 4 + int(quarter) - 1
    periods = [f'{number // 4}-Q{number % 4 + 1}' for number in range(stop - 1, stop - 7, -1)]
    rng = random.Random(SEED)
    exports, reports = [], []
    for index, period in enumerate(periods):
        data = sample(graph, rng)
        for source, obj in graph['objects'].items():
            if len(exports) == needed_xlsx:
                break
            path = archive / f'{period}_{obj["label"]}_封存.xlsx'
            spreadsheet(path, data[source], obj['label'], period, '封存批次。仅供历史查询。')
            numeric = {item['id'] for item in obj['fields'] if item['kind'] == 'number'}
            if read_table(path, period, numeric) != data[source]:
                raise ValueError(f'Historical export failed native readback: {path.name}')
            exports.append(path)
        if index >= 4:
            continue
        memo = Document()
        memo.add_heading(f'{period} 季度资料封存交接', 0)
        decision_object = graph['objects'][graph['decision_object']]['label']
        memo.add_paragraph(f'业务对象：{decision_object}。期间已结账，以下索引只用于追溯本期封存批次。')
        table = memo.add_table(rows=0, cols=3)
        for row in [('业务资料', '封存行数', '资料保管'), *[
                (graph['objects'][key]['label'], len(rows), '历史归档') for key, rows in data.items()]]:
            for cell, value in zip(table.add_row().cells, row, strict=True):
                cell.text = str(value)
        name = archive / f'{period}_资料封存交接.docx'
        memo.save(name)
        reports.append(name)
        deck = Presentation()
        slide = deck.slides.add_slide(deck.slide_layouts[5])
        slide.shapes.title.text = f'{period} 已封存数据量与控制合计'
        frame = slide.shapes.add_table(len(data) + 1, 3, Inches(.6), Inches(2), Inches(8.8), Inches(2.6))
        totals = []
        for key, rows in data.items():
            obj = graph['objects'][key]
            field = next((f for f in obj['fields'] if f['kind'] == 'number'), None)
            control = f"{field['label']}：{sum(row[field['id']] for row in rows)}" if field else '主数据目录'
            totals.append((obj['label'], len(rows), control))
        for r, row in enumerate([('业务来源', '记录数', '归档控制合计'), *totals]):
            for c, value in enumerate(row):
                frame.table.cell(r, c).text = str(value)
        name = archive / f'{period}_封存批次量回顾.pptx'
        deck.save(name)
        reports.append(name)
    if len(exports) != needed_xlsx:
        raise ValueError('Insufficient distinct historical exports')
    return exports, reports


def publication_mutations(graph, cut, sources, expected, preferred_source):
    """Find a wrong association with an observable publication consequence."""
    baseline = published(graph, expected)
    for key in sorted(graph['objects'], key=lambda name: name != preferred_source):
        obj = graph['objects'][key]
        rows = sources[key]
        for field in (spec['id'] for spec in obj['fields'] if spec['kind'] == 'reference'):
            for i, j in combinations(range(len(rows)), 2):
                if rows[i][field] == rows[j][field]:
                    continue
                changed = list(rows)
                changed[i], changed[j] = {**rows[i], field: rows[j][field]}, {**rows[j], field: rows[i][field]}
                candidate = reference(graph, {**sources, key: tuple(changed)})
                outputs = published(graph, candidate)
                if outputs[0] != baseline[0] and candidate[cut] != expected[cut]:
                    primary = obj['key']['id']
                    return {'file_table': key, 'field': field, 'records': [rows[i][primary], rows[j][primary]],
                            'wrong_publication': outputs}
    raise ValueError('No wrong association changes the final roster')


def equal_weights(graph, state, cut):
    grouped = defaultdict(list)
    for row in state['scored_orders']:
        grouped[row['order_supplier_id']].append(row['order_avg_score'])
    corrected = tuple({**row, 'supplier_weighted_quality_score':
                       sum(grouped[row['order_supplier_id']]) / len(grouped[row['order_supplier_id']])}
                      for row in state[cut])
    return published(graph, suffix(graph, cut, corrected))


def shared_materials(common, graph, old, new, event):
    placement = {key: 'excel' for key in graph['objects']}
    slots, before, after, _, _, _, event_slot = surfaces(graph, old, new, event, placement)
    chosen = [slot for slot in slots if slot['node_id'] == event_slot or
              slot['node_id'].startswith(('issued.', 'policy.step.')) or
              slot['node_id'] in ('policy.scope', 'policy.publication')]
    labels = graph['nodes']
    roster, *reports = graph['targets']
    status = publication_status(labels[roster]['label'])
    period = graph['period']
    year, quarter = period.split('-Q')
    end = ('03-31', '06-30', '09-30', '12-31')[int(quarter) - 1]
    correction = next(slot['label'] for slot in chosen if slot['node_id'] == event_slot)
    fields = '、'.join(labels[key]['label'] for key in reports)
    prompt = (f'# {graph["title"]}｜{period}\n\n'
              f'报告日期为 {year}-{end}。已生效且只执行一次的更正为「{correction}」'
              f'从 {event["before"]} 改为 {event["after"]}。适用 policy.docx 所列的本期统一复核口径。\n'
              '本期来源材料均已纳入这项更正。现行待编辑报告仍是更正前的版本。'
              '只用报告期间的本期资料计算，不将封存期间混入。按精确值计算，分数文本 a/b 请作为精确分数处理。\n\n'
              f'- review.xlsx：更正已列出的字段，更新每个受影响对象的「{status["label"]}」数字标记。'
              '状态未变化的格保留原值。\n'
              f'- policy.docx：更新「{labels[roster]["label"]}」及 {fields}。'
              '名单按 Unicode 升序排，用英文逗号和空格分隔。\n'
              f'- briefing.pptx：更新「{status["label"]}」原生表格、图表和图表内嵌数据。\n\n'
              f'{status["explanation"]} 保留其他内容和所有来源材料。三份原生文件均原地保存。\n')
    values = {slot['node_id'] for slot in chosen}
    native = build_layout(common, chosen, {key: before[key] for key in values},
                          {key: after[key] for key in values}, prompt, ppt_size='long', title=graph['title'])
    old_roster, new_roster = (state[roster] for state in (old, new))
    wrong = (new_roster - {sorted(new_roster)[0]}) | {sorted(set(graph['entities']) - new_roster)[0]}
    wrong_rows = {key: after[key] for key in values}
    for slot in chosen:
        key = slot['node_id']
        if key.startswith(('issued.excel.', 'issued.ppt.')):
            wrong_rows[key] = slot['label'].split(' · ')[0] in wrong
    wrong_rows['issued.roster'] = ', '.join(sorted(wrong))
    if not new_roster or len(wrong) != len(new_roster) or wrong == new_roster or old_roster == new_roster:
        raise ValueError('The baseline and same-count wrong-member control must be distinguishable')
    oracle = native['oracle']
    negative = common / 'private/wrong-member'
    patch_reference(common / 'private/reference', negative, oracle['bindings'],
                    {key: after[key] for key in values}, wrong_rows, files=dict(zip(('excel', 'word', 'ppt'), NATIVE)))
    result = grade(negative, oracle)
    failed = [entry['object'] for entry in result['checks'] if not entry['pass']]
    semantic = {entry['object'] for entry in result['checks'] if not entry['pass'] and entry['group'] == 'semantic'}
    roster_binding = next(row for row in oracle['bindings'] if row['node_id'] == 'issued.roster')
    changed = new_roster ^ wrong
    for entity in changed:
        checks = [binding['evidence_id'] for binding in oracle['bindings']
                  if binding['label'].split(' · ')[0] == entity and binding['node_id'].startswith('issued.')]
        if not checks or not all(key in semantic for key in checks):
            raise ValueError(f'Same-count control failed to identify {entity}: {failed}')
    if result['pass'] or roster_binding['evidence_id'] not in semantic:
        raise ValueError('The checker accepted the wrong roster with the correct count')
    return {'wrong_roster': sorted(wrong), 'different_objects': sorted(changed), 'failed_checks': failed}


def check_no_current_summary(public, raw, graph, gt):
    """Inspect all accessible OOXML parts plus the outputs being replaced."""
    blank = BytesIO()
    Document().save(blank)
    with ZipFile(blank) as template:
        standard_parts = {name: template.read(name) for name in template.namelist()
                          if name.lower().startswith('customxml/')}
    for path in public.iterdir():
        if path.suffix not in ('.xlsx', '.docx', '.pptx'):
            continue
        with ZipFile(path) as package:
            names = package.namelist()
            for name in names:
                lower = name.lower()
                if lower.startswith('customxml/') and standard_parts.get(name) != package.read(name):
                    raise ValueError(f'Unexpected custom XML {path.name}:{name}')
                if ('externallink' in lower or 'pivotcache' in lower or
                        'vbaproject' in lower or 'comment' in lower):
                    raise ValueError(f'Unexpected secondary content {path.name}:{name}')
            if path.suffix == '.pptx':
                embedded = [name for name in names if '/embeddings/' in name]
                if embedded and path.name != NATIVE[2]:
                    raise ValueError(f'Unexpected chart data source in {path.name}')
            if path.suffix == '.xlsx':
                xml = etree.fromstring(package.read('xl/workbook.xml'))
                if xml.xpath("//*[local-name()='sheet'][@state='hidden' or @state='veryHidden']"):
                    raise ValueError(f'Hidden worksheet in {path.name}')
                if path.name not in NATIVE:
                    workbook = load_workbook(path, read_only=True)
                    try:
                        if workbook['资料说明']['B2'].value == graph['period'] and path.name not in raw:
                            raise ValueError(f'Unregistered current-period source {path.name}')
                    finally:
                        workbook.close()
    oracle = read(public.parent / 'private/oracle.json')
    bindings = [item for item in oracle['bindings'] if item['node_id'].startswith('issued.')]
    old = read_observations(public, bindings)
    roster = next(row['value'] for row in old if row['node_id'] == 'issued.roster')
    if (roster.split(', ') if roster else []) == gt[0]:
        raise ValueError('The to-be-edited document accidentally reveals the final roster')
    return {'ooxml_sources_checked': sum(path.suffix in ('.xlsx', '.docx', '.pptx') for path in public.iterdir()),
            'shared_publication_is_before_correction': True,
            'current_workbooks_are_only_the_declared_raw_sources': True}


def build_case(root, domain):
    path, cut, key, title = CASES[domain]
    graph_path = path / 'private/graph.json'
    graph = read(graph_path)
    original = read(path / 'private/truth.json')
    event = original['event']
    inputs = {node: tuple(original['nodes'][node]['before']) for node in graph['objects']}
    corrected = apply(inputs, event, event['after'])
    old, new = independently_evaluate(graph, inputs), independently_evaluate(graph, corrected)
    gt = published(graph, new)
    if gt != [original['nodes'][graph['targets'][0]]['after'],
              *(str(round(Fraction(original['nodes'][node]['after']), 4)) for node in graph['targets'][1:])]:
        raise ValueError('The re-evaluated graph differs from the archived final answers')
    common = root / 'common'
    control = shared_materials(common, graph, old, new, event)
    assets = root / 'sources'
    assets.mkdir()
    summary = assets / f'{graph["period"]}_{title}.xlsx'
    records = new[cut]
    numbers = {column for column, value in records[0].items() if isinstance(value, (int, Fraction))}
    spreadsheet(summary, records, title, graph['period'], '本期有效，已纳入生效更正。')
    raw_names = {}
    for source, rows in corrected.items():
        label = graph['objects'][source]['label']
        path = assets / f'{graph["period"]}_{label}.xlsx'
        spreadsheet(path, rows, label, graph['period'], '本期有效，已纳入生效更正。')
        raw_names[source] = path.name
    exports, reports = retired_materials(root / 'historical', graph, 17)
    levels = {'A': [summary], 'B': [summary, *exports, *reports],
              'C': [*(assets / name for name in raw_names.values()), *exports[:18 - len(raw_names)], *reports]}
    measure = {}
    for variant, files in levels.items():
        case = root / variant
        copytree(common, case)
        for file in files:
            copy2(file, case / 'public' / file.name)
        contract = freeze_packages({variant: case}, original_oracle=True, supplementary=[file.name for file in files])[variant]
        write(case / 'private/freeze.json', contract)
        rows = len(records) if variant != 'C' else sum(len(r) for r in corrected.values())
        measure[variant] = {'source_files': len(files), 'formats': dict(Counter(file.suffix for file in files)),
                            'source_bytes': sum(file.stat().st_size for file in files), 'editable_files': len(NATIVE),
                            'effective_rows': rows, 'decision_objects': len(graph['entities'])}
    public_c = root / 'C/public'
    rebuilt_inputs = {source: read_table(public_c / raw_names[source], graph['period'],
                                        {item['id'] for item in graph['objects'][source]['fields'] if item['kind'] == 'number'})
                      for source in graph['objects']}
    rebuilt = reference(graph, rebuilt_inputs)
    for variant in ('A', 'B'):
        assets = root / variant / 'public'
        actual = read_table(assets / summary.name, graph['period'], numbers)
        if by_key(actual, key) != by_key(rebuilt[cut], key) or published(graph, suffix(graph, cut, actual)) != gt:
            raise ValueError(f'{variant} does not match C reconstruction and frozen GT')
    if digest(root / 'A/public' / summary.name) != digest(root / 'B/public' / summary.name):
        raise ValueError('A and B summaries differ in bytes')
    if rebuilt_inputs != corrected or published(graph, rebuilt) != gt or (public_c / summary.name).exists():
        raise ValueError('C fails exact raw-file reconstruction or retains its summary')
    if measure['B']['formats'] != measure['C']['formats'] or abs(measure['B']['source_bytes'] - measure['C']['source_bytes']) > .10 * measure['B']['source_bytes']:
        raise ValueError('B and C exceed the source-format and byte-balance limit')
    no_shortcut = check_no_current_summary(public_c, set(raw_names.values()), graph, gt)
    mutation = publication_mutations(graph, cut, rebuilt_inputs, rebuilt, event['source'])
    proof = {'domain': domain, 'origin_graph_sha256': digest(graph_path), 'period': graph['period'],
             'intermediate': title, 'intermediate_key': key, 'intermediate_rows': len(records),
             'group_metrics': measure, 'published': gt, 'association_error': mutation, 'negative_control': control,
             'no_shortcut': no_shortcut, 'summary_sha256': digest(summary),
             'native_shared_sha256': {name: digest(common / 'public' / name) for name in (*NATIVE, 'instruction.md')}}
    if domain == 'procurement':
        counts = Counter(row['batch_order_id'] for row in rebuilt_inputs['delivery_batches'])
        orders = Counter(row['order_supplier_id'] for row in rebuilt_inputs['purchase_orders'])
        if max(counts.values()) < 2 or max(orders.values()) < 2:
            raise ValueError('Procurement data lacks the required two-stage grouping')
        wrong = equal_weights(graph, rebuilt, cut)
        proof.update(orders_with_multiple_batches=sum(n > 1 for n in counts.values()),
                     suppliers_with_multiple_orders=sum(n > 1 for n in orders.values()),
                     simple_mean_publication=wrong, simple_mean_changes_publication=wrong != gt)
    write(root / 'proof.json', proof)
    return proof


def build(out, domains):
    out.mkdir(parents=True, exist_ok=False)
    proof = {}
    for domain in domains:
        try:
            with TemporaryDirectory(dir=out) as temp:
                draft = Path(temp) / domain
                proof[domain] = build_case(draft, domain)
                draft.rename(out / domain)
            # Paths in package freeze records identify their final archive location.
            for variant in VARIANTS:
                path = out / domain / variant / 'private/freeze.json'
                record = read(path)
                write(path, {**record, 'package': str(path.parents[1])})
            print('VALIDATED', domain, flush=True)
        except (KeyError, ValueError, OSError, ArithmeticError) as exc:
            proof[domain] = {'status': 'rejected', 'reason': str(exc)}
            print('REJECTED', domain, str(exc), flush=True)
            break
    packages = {f'{domain}__{variant}': f'{domain}/{variant}' for domain, item in proof.items()
                if item.get('status') != 'rejected' for variant in VARIANTS}
    write(out / 'summary.json', {'builder': 'office_lineage_study', 'seed': SEED,
                                 'passed': set(domains) == set(CASES) and len(packages) == 9,
                                 'cases': proof, 'packages': packages})
    return proof


def freeze_study(source, summary):
    """Reject any material changes between construction and an Agent run."""
    expected = {f'{domain}__{variant}' for domain in CASES for variant in VARIANTS}
    if (not summary['passed'] or set(summary['packages']) != expected
            or set(summary['cases']) != set(CASES)):
        raise ValueError('All nine lineage packages must pass before any model runs')
    frozen = {}
    for task, relative in summary['packages'].items():
        domain, variant = task.split('__')
        case = source / relative
        proof_path = case.parent / 'proof.json'
        proof = read(proof_path)
        record = read(case / 'private/freeze.json')
        assets = record['public_sha256']
        shared = proof['native_shared_sha256']
        additions = tuple(sorted(assets.keys() - shared.keys()))
        checked = freeze_packages({task: case}, original_oracle=True, supplementary=additions)[task]
        if (proof != summary['cases'][domain] or any(assets[k] != v for k, v in shared.items())
                or len(additions) != proof['group_metrics'][variant]['source_files']
                or read(case.parent / 'A/private/freeze.json')['oracle_sha256'] != record['oracle_sha256']
                or any(checked[key] != record[key] for key in ('oracle_sha256', 'reference_sha256', 'public_sha256'))):
            raise ValueError(f'Frozen contract differs for {task}')
        checked.update(layout=variant, topic=domain, scope_in_task=True, supplementary=additions,
                       minimum_depth=None, minimum_files=None, lineage_proof_sha256=digest(proof_path))
        frozen[task] = checked
    return frozen


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--case', action='append', choices=CASES)
    args = parser.parse_args()
    summary = build(args.out.resolve(), args.case or tuple(CASES))
    if any(case.get('status') == 'rejected' for case in summary.values()):
        raise SystemExit(1)
