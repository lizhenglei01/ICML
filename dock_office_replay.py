"""Replay the frozen dock minutes through the native Office delivery stage."""
from __future__ import annotations

import argparse
from datetime import date
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
from shutil import copy2, copytree

from docx import Document
from openpyxl import load_workbook

from multifile_reconstruction.reasoning_graph_mvp.logic_first import hotel_office
from multifile_reconstruction.revision import snapshot
from research_archive import Archive, digest, git, read, refresh_docs, verify_inventory, write

DESKS = {'A': 'desk98', 'B': 'desk25'}
FILES = ('instruction.md', 'records.docx', 'review.xlsx', 'policy.docx', 'briefing.pptx')
PUBLIC_LABEL = 'dock_office_replay'
MODEL = 'GPT-6.2-sol (medium)'


def old_grader(path):
    spec = spec_from_file_location('dock_legacy_grader', path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def record_lines(path):
    return [line for line in path.read_text(encoding='utf-8').splitlines() if line]


def render_records(lines, path):
    document = Document()
    document.add_heading('September procurement meeting records', level=0)
    for line in lines:
        if line.startswith('['):
            document.add_heading(line, level=1)
        else:
            document.add_paragraph(line)
    document.save(path)
    actual = [p.text for p in Document(path).paragraphs][1:]
    if actual != lines:
        raise ValueError('The Word round trip changed the frozen records')


def grade_excel(path, truth, legacy):
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        rows = list(workbook['Register'].values)
        if rows[0] != ('Site', 'Decision', 'Units authorized now', 'Primary next action', 'Action owner',
                       'Due date', 'Decision evidence', 'Action evidence'):
            raise ValueError('The register header changed')
        detail = {}
        for row in rows[1:]:
            if not any(item is not None for item in row):
                continue
            if row[0] not in truth['rows'] or row[0] in detail:
                raise ValueError('Unknown or repeated register site')
            detail[row[0]] = legacy.extract(row[0], row[1:8], truth, workbook.epoch)
        if detail.keys() != truth['rows'].keys():
            raise ValueError('Missing register site')
    finally:
        workbook.close()
    matches = sum(sum(result['correct'].values()) for result in detail.values())
    exact_swap = all(all(detail[site]['actual'][field] == truth['rows'][other]['truth'][field]
                         for field in legacy.FIELDS)
                     for site, other in (('North Dock', 'West Dock'), ('West Dock', 'North Dock')))
    units = [row['actual']['quantity'] for row in detail.values()]
    return {'fields_passed': matches, 'fields_total': 15, 'rows': detail,
            'quantity_total': sum(units) if all(type(unit) is int for unit in units) else None,
            'north_west_swap': exact_swap}


def score(folder, private, expected):
    legacy = old_grader(private / 'legacy_grader.py')
    truth = read(private / 'legacy_truth.json')
    try:
        register = grade_excel(folder / 'review.xlsx', truth, legacy)
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        register = {'fields_passed': 0, 'fields_total': 15, 'error': str(exc)}
    published = hotel_office.grade(folder, read(private / 'oracle.json'))
    records_ok = (folder / 'records.docx').is_file() and digest(folder / 'records.docx') == expected['records.docx']
    return {'register': register, 'published': published, 'records_unchanged': records_ok,
            'pass': register['fields_passed'] == 15 and published['pass'] and records_ok}


def prepare(root, source, workspaces):
    root.mkdir(exist_ok=False, parents=True)
    private = root / 'private'
    private.mkdir()
    freeze = read(source / 'freeze.json')
    needed = ['private/gt.json', 'run.py', 'private/source_check.json']
    needed.extend(f'desks/{desk}/{name}' for desk in DESKS.values()
                  for name in ('records.txt', 'task.txt', 'template.xlsx'))
    for name in needed:
        if digest(source / name) != freeze[name]:
            raise ValueError(f'Original source changed: {name}')
    copy2(source / 'run.py', private / 'legacy_grader.py')
    data = read(source / 'private/gt.json')['s']
    old_report = read(source / 'results.json')
    write(private / 'legacy_results.json', {arm: old_report['s' + arm] for arm in DESKS})
    write(private / 'legacy_truth.json', data)
    sites = sorted(data['rows'])
    legacy = old_grader(private / 'legacy_grader.py')
    verified = {row[0]: row[1:] for key, row in read(source / 'private/source_check.json').items() if key.startswith('s')}
    for site, row in data['rows'].items():
        assert [row['truth'][field] for field in legacy.FIELDS] == verified[site]
    original = source / 'desks/desk98'
    old_instruction = (original / 'task.txt').read_text(encoding='utf-8')
    instruction = old_instruction.replace('Use the meeting records', 'Use records.docx').replace(
        'Deliver one workbook, output.xlsx, using the provided template.', 'Fill the Register sheet in review.xlsx.').replace(
        'The register is the only deliverable.',
        'Then fill the two summary values in policy.docx and the site quantities in the PowerPoint table and its native chart. '
        'Use the completed register to publish those summaries. The pending values are placeholders. '
        'Submit review.xlsx, policy.docx and briefing.pptx in place. Preserve records.docx and the existing layout.')
    slots, before, after = [], {}, {}

    def add(file, key, label, old, new, role='output', **attributes):
        slots.append({'file': file, 'node_id': key, 'label': label, 'role': role, **attributes})
        before[key], after[key] = old, new

    rule = ('Count Register sites with an APPROVE decision. Sum Units authorized now across the Register. '
            'The briefing shows Units authorized now for each site in the Register.')
    add('word', 'rule', 'Summary policy', rule, rule, role='policy')
    add('word', 'approved', 'Sites authorized to purchase', -1,
        sum(entry['truth']['decision'] == 'APPROVE' for entry in data['rows'].values()))
    add('word', 'total', 'Total units authorized now', -1,
        sum(entry['truth']['quantity'] for entry in data['rows'].values()))
    for site in sites:
        add('ppt', site, site, -1, data['rows'][site]['truth']['quantity'],
            chart='Units authorized now by site', series='Units authorized now')
    base = root / 'A'
    native = hotel_office.build_layout(base, slots, before, after, instruction, title='September procurement follow-up')
    oracle = native['oracle']
    # The original Excel register is scored by its frozen evaluator. The native
    # Office evaluator covers the added policy Word and PowerPoint chart.
    oracle['checks'] = [item for item in oracle['checks'] if not item['object'].startswith('review.xlsx:')]
    reference = base / 'private/reference'
    for directory in (base / 'public', reference):
        copy2(original / 'template.xlsx', directory / 'review.xlsx')
    workbook = load_workbook(reference / 'review.xlsx')
    for row in workbook['Register'].iter_rows(min_row=2):
        entry = data['rows'][row[0].value]
        for i, field in enumerate(legacy.FIELDS, 1):
            row[i].value = (date.fromisoformat(entry['truth'][field]) if field == 'date' else entry['truth'][field])
        for cell, fields in zip(row[6:], (legacy.FIELDS[:2], legacy.FIELDS[2:]), strict=True):
            cell.value = ', '.join(sorted({rid for field in fields for rid in entry['support'][field]}))
    workbook.save(reference / 'review.xlsx')
    workbook.close()
    editable_register = re.compile(r'^review\.xlsx:sheet:Register:logical_row:[1-3]:column:[2-8]$')
    oracle['checks'].extend({'object': key, 'group': 'protected', 'expected': expected}
                            for key, expected in snapshot(reference, tuple(oracle['files'])).items()
                            if key.startswith('review.xlsx:') and not editable_register.fullmatch(key))
    oracle['allow_helpers_in'] = ['review.xlsx:sheet:Register:logical_row:']
    write(private / 'oracle.json', oracle)
    copytree(base, root / 'B')
    evaluated = {}
    current_inputs = {}
    for arm, desk in DESKS.items():
        package = root / arm
        supplied = source / 'desks' / desk
        lines = record_lines(supplied / 'records.txt')
        records = [line for line in lines if re.match(r'^F\d{3}\t', line)]
        assert len(records) == 34 and dict(line.split('\t', 1) for line in records) == {
            rid: entry['text'] for rid, entry in data['records'].items()}
        assert digest(supplied / 'template.xlsx') == digest(package / 'public/review.xlsx')
        render_records(lines, package / 'public/records.docx')
        ref = package / 'private/reference'
        copy2(package / 'public/records.docx', ref / 'records.docx')
        hashes = {name: digest(package / 'public' / name) for name in FILES}
        good = score(ref, private, hashes)
        bad = score(package / 'public', private, hashes)
        historical = grade_excel(supplied / 'output.xlsx', data, legacy)
        assert historical['fields_passed'] == old_report['s' + arm]['n_fields_ok']
        assert good['pass'] and not bad['pass']
        workspace = workspaces[arm]
        copytree(package / 'public', workspace)
        current_inputs[arm] = {'hashes': hashes, 'workspace': str(workspace)}
        evaluated[arm] = {'reference': good, 'blank': bad, 'historical': historical}
    for asset in set(FILES) - {'records.docx'}:
        assert current_inputs['A']['hashes'][asset] == current_inputs['B']['hashes'][asset]
    assert evaluated['B']['historical']['north_west_swap'] and evaluated['B']['historical']['quantity_total'] == 2
    write(root / 'preflight.json', evaluated)
    write(root / 'freeze.json', {'arms': current_inputs, 'reference_source': {n: freeze[n] for n in needed},
                                 'oracle_sha256': digest(private / 'oracle.json'), 'model': MODEL})
    print('Prepared 34 records; legacy workbook 15/15 versus 5/15; both native references pass.')


def grade(root, arm):
    frozen = read(root / 'freeze.json')
    info = frozen['arms'][arm]
    public = root / arm / 'public'
    private = root / 'private'
    assert {n: digest(public / n) for n in FILES} == info['hashes']
    assert digest(private / 'oracle.json') == frozen['oracle_sha256']
    submission = root / 'first_submissions' / arm
    submission.mkdir(parents=True, exist_ok=False)
    for name in FILES:
        source = Path(info['workspace']) / name
        if source.is_file() and not source.is_symlink():
            copy2(source, submission / name)
    result = score(submission, private, info['hashes'])
    assert result == score(submission, private, info['hashes'])
    write(submission / 'evaluation.json', result)
    print(arm, result['register']['fields_passed'], result['register'].get('north_west_swap'),
          result['published']['pass'], result['pass'])


def archive(root):
    evidence = Archive(PUBLIC_LABEL, root.name + '_reviewed')
    evidence.add(Path(__file__), 'procedure/dock_office_replay.py', 'procedure')
    evidence.tree(root, 'run', 'frozen_assets_and_results', allowed={'.json', '.py', '.md', '.txt', '.docx', '.xlsx', '.pptx'})
    arms = {arm: read(root / 'first_submissions' / arm / 'evaluation.json') for arm in DESKS}
    reviewed = {}
    for arm, original in arms.items():
        names = ('review.xlsx', 'policy.docx', 'briefing.pptx')
        supplied = snapshot(root / arm / 'public', names)
        actual = snapshot(root / 'first_submissions' / arm, names)
        differences = [item['object'] for item in original['published']['checks'] if not item['pass']]
        representation = [key for key in differences if key.startswith('review.xlsx:')
                          and key in supplied and actual.get(key) == supplied[key]]
        reviewed[arm] = {'template_representation_mismatches': representation,
                         'remaining_failed_checks': [key for key in differences if key not in representation],
                         'all_business_checks_pass': original['register']['fields_passed'] == 15
                         and all(key in representation for key in differences) and original['records_unchanged']}
    diagnostic = root / 'format_diagnostic.json'
    if not diagnostic.exists():
        write(diagnostic, reviewed)
        evidence.add(diagnostic, 'run/format_diagnostic.json', 'format_diagnosis')
    summary = {'model': MODEL, 'arms': {arm: {'fields': row['register']['fields_passed'],
                'north_west_swap': row['register'].get('north_west_swap'), 'total': row['register'].get('quantity_total'),
                'published': row['published']['pass'], 'pass': row['pass'],
                'reviewed_business_pass': reviewed[arm]['all_business_checks_pass']} for arm, row in arms.items()}}
    evidence.seal('旧地磅纪要的 Office 接入对照', 'dock_office_replay', {'base_commit': git('rev-parse', 'HEAD'), 'model': MODEL})
    write(evidence.public / 'test_summary.json', summary)
    lines = ['# 旧地磅纪要的 Office 接入对照', '',
             '沿用旧地磅题 34 条纪要、原编号、原表格和逐仓库答案。原始纪要由既有独立会议与摘录流程生成。'
             '本轮从已完成的纪要开始。A、B 纪要 Word 分别照搬原版分组与混排的逐行顺序。'
             '两份题包的所有其他公开文件相同。新增政策 Word 汇总和 PowerPoint 逐仓数量图，使用仓库现有原生生成器和评分器。'
             'Excel 仍按原地磅题的五个字段逐仓评分，两个证据栏继续记录归属。', '',
             '| 条件 | Excel 业务字段 | 北仓西仓互换 | 批准总量 | 原生 Office 检查通过 |',
             '|---|---:|---|---:|---|',
             '| 旧 A 分组 TXT | 15/15 | 否 | 2 | 未要求 |', '| 旧 B 混排 TXT | 5/15 | 是 | 2 | 未要求 |']
    for arm, row in summary['arms'].items():
        lines.append(f"| 新 {arm} {'分组' if arm == 'A' else '混排'} Word | {row['fields']}/15 | "
                     f"{'是' if row['north_west_swap'] else '否'} | {row['total']} | {'是' if row['published'] else '否'} |")
    if summary['arms']['B']['north_west_swap']:
        lines += ['', '混排首交引用西仓的 F022、F019，把批准 2 台和验收待办填到北仓。'
                  '又引用北仓的 F006、F028、F018，把暂缓和现场测试填到西仓。'
                  'Word 保持正确的 1 个获批仓库和 2 台总量。PPT 表格、图表缓存和内嵌工作簿都把 2 台归在北仓名下。'
                  '同一归属错误从 Excel 传到了 PPT，单验总计会漏过。']
    lines += ['', '两份首交各有 7 项 Excel 包结构扣分。逐项与原模板比较，交件均与原模板完全相同，'
              '差别来自参考工作簿被重存后改变的包结构。原始评分保留。排除这些评分器表示差异，A 的业务检查全部通过，B 仍错。']
    lines += ['', '两次均为 GPT-6.2-sol（medium）独立上下文首交，宿主共享，按任务说明限定公开目录。'
              '同一题每版一次。跨批次同时改变了纪要载体和交付范围，不能据此归因于单个变化。'
              '原生 Office 检查覆盖 Excel 模板保护、Word 的两个汇总值、PPT 表格和原生图表。'
              '题包、提交、真值、原评分复核、模型交付说明和逐项评分均已归档。', '']
    (evidence.public / 'analysis.md').write_text('\n'.join(lines), encoding='utf-8')
    verify_inventory(evidence.private, read(evidence.public / 'manifest.json')['private_archive']['inventory_sha256'])
    refresh_docs()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='cmd', required=True)
    build = commands.add_parser('prepare')
    build.add_argument('root', type=Path)
    build.add_argument('source', type=Path)
    build.add_argument('A', type=Path)
    build.add_argument('B', type=Path)
    grade_parser = commands.add_parser('grade')
    grade_parser.add_argument('root', type=Path)
    grade_parser.add_argument('arm', choices=DESKS)
    archive_parser = commands.add_parser('archive')
    archive_parser.add_argument('root', type=Path)
    args = parser.parse_args()
    if args.cmd == 'prepare':
        prepare(args.root.resolve(), args.source.resolve(), {arm: getattr(args, arm).resolve() for arm in DESKS})
    elif args.cmd == 'grade':
        grade(args.root.resolve(), args.arm)
    else:
        archive(args.root.resolve())
