"""Build grouped/mixed native Office tasks from the same verified source packets."""
from __future__ import annotations

from collections import Counter
from datetime import date, datetime
from shutil import copy2, copytree
import re
from zipfile import BadZipFile, ZipFile

from docx import Document
from lxml import etree
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from ...build import digest
from ...revision import snapshot
from .attribution_context import resolve_context, write_context_packet
from .attribution_materials import authored_records, field_label, resolve_public, select
from .business_view import unit_text
from .hotel_graph import read_json, save_json
from .hotel_office import BUSINESS_FILES, build_layout, equal_value, grade, native_controls, serial
from .program_graph import evaluate
from .program_office import check_reference, encode_groups
from .program_operators import require
from .program_reference import reference

BOOK, WORD, PPT = BUSINESS_FILES.values()
RECORDS = 'records.docx'
SHEET = '逐对象核对'
ROW_PREFIX = f'{BOOK}:sheet:{SHEET}:logical_row:'
PENDING = '待核对'
ROSTER_PLACEHOLDER = '待填写'
PENDING_NUMBER = -999999999
VERSIONS = ('A', 'B')
PUBLIC_NAMES = (BOOK, WORD, PPT, RECORDS, 'instruction.md')
RECORD_LINE = re.compile(r'^(F\d{3,}) 【(概述|决定|问题|待办)】 (.+)$')
PROCUREMENT_LINE = re.compile(r'^(F\d{3,})\t(.+)$')
PROCUREMENT_TITLE = 'Procurement meeting records'
EVIDENCE_ID = re.compile(r'F\d{3,}')
ARRANGEMENT_FIELDS = ('来件决定', '主要待办', '负责岗位', '截止日期')
DOC_TICKET = re.compile(r'Q\d{5}')
APPROVAL = re.compile(r'已批准将(.+)由 (-?\d+) 改为 (-?\d+)。')
INTRO = {
    'fields': '同一来件的受理渠道和交接批次可以与登记核对。批准更正的内容按纪要执行。',
    'context': '本期来件涉及多项交接事项。批准更正的内容按纪要执行。',
}


def projections(graph, target, schema):
    """Expose only graph outputs with one numeric row per decision key."""
    decision = graph['decision_object']
    keys = schema['keys']
    if len(keys) != 1 or schema['columns'][keys[0]]['type'] != 'key:' + decision:
        return []
    return [{'node': target, 'key': keys[0], 'column': col,
             'label': f"{graph['nodes'][target]['label']}｜{col}（{unit_text(spec['unit'])}）"}
            for col, spec in schema['columns'].items() if spec['type'] == 'number']


def metric_values(state, metrics):
    return [{row[metric['key']]: row[metric['column']] for row in state[metric['node']]}
            for metric in metrics]


def render_records(path, records, entities=None, *, evidence_mode='context'):
    doc = Document()
    procurement = evidence_mode == 'procurement-replay'
    doc.add_heading(PROCUREMENT_TITLE if procurement else '本期业务交接纪要', 0)
    if not procurement:
        doc.add_paragraph(INTRO[evidence_mode])
    groups = [records] if entities is None else [[item for item in records if item['owner_key'] == owner] for owner in entities]
    for group in groups:
        if entities is not None:
            prefix = 'Site: ' if procurement else '交接对象：'
            doc.add_heading(prefix + group[0]['owner_key'], level=1)
        for item in group:
            separator = '\t' if procurement else f" 【{item['section']}】 "
            doc.add_paragraph(item['public_id'] + separator + item['text'])
    doc.save(path)


def read_records(path):
    doc = Document(path)
    require(not doc.tables and all(not paragraph.runs or all(run.font.hidden is not True for run in paragraph.runs)
                                  for paragraph in doc.paragraphs), 'Unexpected table or hidden text in source material')
    procurement = bool(doc.paragraphs) and doc.paragraphs[0].text == PROCUREMENT_TITLE
    prefix = 'Site: ' if procurement else '交接对象：'
    pattern = PROCUREMENT_LINE if procurement else RECORD_LINE
    headings = {PROCUREMENT_TITLE} if procurement else {'本期业务交接纪要', *INTRO.values()}
    group, records = None, []
    for paragraph in doc.paragraphs:
        if paragraph.style.name == 'Heading 1':
            require(paragraph.text.startswith(prefix), 'Unexpected ownership heading')
            group = paragraph.text.removeprefix(prefix)
        elif match := pattern.fullmatch(paragraph.text):
            if procurement:
                rid, text = match.groups()
                section = None
            else:
                rid, section, text = match.groups()
            records.append({'public_id': rid, 'section': section, 'text': text, 'heading': group})
        else:
            require(paragraph.text in headings, 'Public source contains an undeclared paragraph')
    require(len({item['public_id'] for item in records}) == len(records), 'Repeated public record ID')
    return records


def verify_pair(root, *, public_names=PUBLIC_NAMES):
    public = {arm: root / arm / 'public' for arm in VERSIONS}
    hashes = {arm: {name: digest(folder / name) for name in public_names} for arm, folder in public.items()}
    require(all(set(p.name for p in folder.iterdir()) == set(public_names) for folder in public.values()),
            'Unexpected asset in a public workspace')
    require(all(hashes['A'][name] == hashes['B'][name] for name in public_names if name != RECORDS),
            'Only the record document may differ')
    a, b = (read_records(public[arm] / RECORDS) for arm in VERSIONS)

    def record_key(item):
        return (item['public_id'], item['section'], item['text'])

    require(Counter(map(record_key, a)) == Counter(map(record_key, b)), 'The two versions changed the underlying record set')
    require([item['public_id'] for item in b] == [f'F{i:03}' for i in range(1, len(b) + 1)]
            and all(item['heading'] is None for item in b) and all(item['heading'] is not None for item in a),
            'A must be grouped and B must have neutral sequential IDs and no groups')
    positions = {item['public_id']: i for i, item in enumerate(b)}
    for owner in {item['heading'] for item in a}:
        within = [positions[item['public_id']] for item in a if item['heading'] == owner]
        require(within == sorted(within), 'A changes within-group order')
    require([item['public_id'] for item in a] != [item['public_id'] for item in b], 'Seeded presentation did not mix the groups')
    return hashes, a, b


def public_surfaces(graph, old, new, event, fk, aliases, packets):
    from .unified_office import surfaces

    # This condition manipulates the presentation of ownership, not the number
    # of evidence files. Both arms keep tabular observations in Excel.
    placement = dict.fromkeys(graph['objects'], 'excel')
    slots, before, after, _, cells, policies, event_node = surfaces(graph, old, new, event, placement)
    source = event['source']
    source_spec = graph['objects'][source]
    owner_nodes = set()
    chosen = {item['index'] for item in packets}
    for slot in slots:
        node = slot['node_id']
        if node in cells:
            _, obj, index, _, identity, column = cells[node]
            if obj == source:
                spec = next(field for field in source_spec['fields'] if field['id'] == column)
                slot['label'] = f"{source_spec['label']} · {aliases[identity]} · {field_label(spec)}"
                if column == fk and index in chosen:
                    owner_nodes.add(node)
                    before[node] = PENDING
                    slot['role'] = 'output'
        if not node.startswith('issued.'):
            continue
        if type(after[node]) is bool:
            slot.pop('boolean_encoding', None)
            before[node], after[node] = -1, int(after[node])
        elif node == 'issued.roster':
            require(after[node] != ROSTER_PLACEHOLDER, 'Roster collides with placeholder')
            before[node] = ROSTER_PLACEHOLDER
        else:
            require(after[node] != PENDING_NUMBER, 'Report collides with placeholder')
            before[node] = PENDING_NUMBER
    require(len(owner_nodes) == len(packets), 'Could not mask all tested links')
    return slots, before, after, cells, policies, event_node, owner_nodes


def approved_revision(proof):
    approvals = [(ticket, match.groups()) for ticket, record in proof.items()
                 if (match := APPROVAL.fullmatch(record['note']))]
    require(len(approvals) == 1, 'Public material must contain exactly one readable approved correction')
    ticket, (label, before, after) = approvals[0]
    return ticket, label, int(before), int(after)


def sources_from_office(observed, cells, policies, revision, event_node, owner_nodes, aliases, proof, edited):
    values = {item['node_id']: item['value'] for item in observed}
    require(all(values.get(node) == text for node, text in policies.items()), 'Policy native readback differs')
    tables = {}
    for node, (_, source, index, pk, identity, field) in cells.items():
        value = values[node]
        if node in owner_nodes:
            expected = proof[aliases[identity]]['link']
            require(value == (expected if edited else PENDING), 'Native evidence leaks or changes a tested link')
            value = expected
        if node == event_node:
            ticket, _, before, after = revision
            require(aliases[identity] == ticket and value == (after if edited else before),
                    'Public correction does not match the native source')
            value = after
        tables.setdefault(source, {}).setdefault(index, {pk: identity})[field] = value
    return {key: tuple(rows[i] for i in sorted(rows)) for key, rows in tables.items()}


def write_reconciliation(path, headers, rows, populate):
    workbook = load_workbook(path)
    sheet = workbook.create_sheet(SHEET)
    sheet.freeze_panes = 'B2'
    sheet.append(headers)
    for key, entry in rows.items():
        fields = entry['fields']
        sheet.append([key, *fields, ', '.join(entry['evidence'])] if populate else [key, *[None] * (len(headers) - 1)])
    for index, label in enumerate(headers, 1):
        sheet.column_dimensions[get_column_letter(index)].width = max(20, min(55, len(label) * 2 + 4))
    workbook.save(path)
    workbook.close()


def extend_native_oracle(package, oracle):
    """Refresh the native inventory for the extra sheet; score its rows by key."""
    private, public = package / 'private', package / 'public'
    fixed = snapshot(private / 'reference', oracle['files'])
    old = snapshot(public, oracle['files'])
    require(fixed.keys() - {k for k in fixed if k.startswith(ROW_PREFIX)} ==
            old.keys() - {k for k in old if k.startswith(ROW_PREFIX)}, 'Reconciliation changed the native inventory')
    # Preserve the header and sheet structure. The row checker owns data cells.
    oracle['checks'] = [
        {'object': key, 'group': 'required' if old.get(key) != expected else 'protected', 'expected': expected}
        for key, expected in sorted(fixed.items()) if not key.startswith(ROW_PREFIX) or key.startswith(ROW_PREFIX + '0:')
    ]
    oracle['allow_helpers_in'] = [ROW_PREFIX]
    save_json(private / 'oracle.json', oracle)
    names = tuple(oracle['files'])
    manifest = read_json(private / 'native_manifest.json')
    for key, folder in (('public_sha256', public), ('reference_sha256', private / 'reference')):
        manifest[key] = {file: digest(folder / file) for file in names}
    save_json(private / 'native_manifest.json', manifest)


def read_reconciliation(path, headers):
    workbook = load_workbook(path, data_only=False)
    try:
        sheet = workbook[SHEET]
        require(sheet.max_column == len(headers), 'Reconciliation table width changed')
        content = iter(sheet.values)
        require(list(next(content)) == headers, 'Reconciliation headers changed')
        rows = {}
        for row in content:
            if not any(value is not None for value in row):
                continue
            key, *values, citations = row
            require(isinstance(key, str) and key not in rows, 'Missing, duplicate or invalid business key')
            rows[key] = (values, citations)
        return rows
    finally:
        workbook.close()


def result_groups(checks):
    groups = {}
    for item in checks:
        group = groups.setdefault(item['group'], {'passed': 0, 'total': 0})
        group['passed'] += int(item['pass'])
        group['total'] += 1
    return groups


def grade_submission(directory, oracle, contract):
    score = grade(directory, oracle)
    checks = score['checks']
    result = []
    try:
        actual = read_reconciliation(directory / BOOK, contract['headers'])
    except (KeyError, ValueError, IndexError, TypeError, OSError, StopIteration, BadZipFile) as exc:
        checks.append({'group': 'reconciliation_structure', 'object': SHEET, 'pass': False, 'error': str(exc)})
        actual = {}
    expected = contract['rows']
    if unexpected := sorted(actual.keys() - expected.keys()):
        checks.append({'group': 'reconciliation_structure', 'object': SHEET, 'pass': False, 'unknown_keys': unexpected})
    cited_records = contract['evidence_text']
    record_path = directory / RECORDS
    # Reference and submissions carry the same protected reference material.
    checks.append({'group': 'protected', 'object': RECORDS, 'pass': record_path.is_file()
                   and not record_path.is_symlink() and digest(record_path) == contract['records_sha256']})
    for owner, truth in expected.items():
        values, raw = actual.get(owner, ([None] * (len(contract['headers']) - 2), None))
        field_checks = []
        for field, wanted, found in zip(contract['headers'][1:-1], truth['fields'], values, strict=True):
            if field == '截止日期' and isinstance(found, (date, datetime)):
                found = found.date().isoformat() if isinstance(found, datetime) else found.isoformat()
            item = {'group': 'business_by_object', 'object': owner, 'field': field,
                    'expected': wanted, 'observed': found, 'pass': equal_value(found, wanted)}
            field_checks.append(item)
        cited = EVIDENCE_ID.findall(str(raw or ''))
        valid_text = raw is None or isinstance(raw, str) and not re.sub(r'[\s,，、;；]+', '', EVIDENCE_ID.sub('', raw))
        expected_evidence = truth['evidence']
        if truth.get('alternate_evidence') and set(truth['alternate_evidence']) == set(cited):
            expected_evidence = truth['alternate_evidence']
        missing = sorted(set(expected_evidence) - set(cited))
        extra = sorted(set(cited) - set(expected_evidence))
        evidence = {'group': 'evidence_by_object', 'object': owner,
                    'expected': expected_evidence, 'observed': cited, 'missing': missing, 'unexpected': extra,
                    'quoted_records': [cited_records.get(rid, {'public_id': rid, 'unknown': True}) for rid in cited],
                    'pass': bool(valid_text and not missing and not extra and len(cited) == len(set(cited)))}
        culprit = None
        business_wrong = [i for i, item in enumerate(field_checks) if not item['pass']]
        if business_wrong:
            candidates = [other for other, row in expected.items() if other != owner
                          and row['evidence'] and set(row['evidence']) <= set(cited)
                          and all(equal_value(values[i], row['fields'][i]) for i in business_wrong)]
            if len(candidates) == 1:
                culprit = candidates[0]
        checks.extend(field_checks + [evidence])
        result.append({'object': owner, 'business_pass': not business_wrong, 'evidence_pass': evidence['pass'],
                       'misattribution_matching_business_fields': culprit,
                       'diagnosis': 'corroborated_wrong_object' if culprit else
                       'cause_undetermined' if business_wrong else 'citation_only' if not evidence['pass'] else 'correct'})
    return {'pass': bool(checks) and all(item['pass'] for item in checks), 'checks': checks,
            'groups': result_groups(checks), 'objects': result,
            'business_by_object_pass': all(row['business_pass'] for row in result),
            'citation_pass': all(row['evidence_pass'] for row in result)}


def check_no_shortcut(public, proof, bindings, owners):
    """Inspect public OOXML, including chart packages hidden behind Office UI."""
    require(not any(DOC_TICKET.search(p.name) for p in public.iterdir()), 'A filename contains an individual ticket')
    prompt = (public / 'instruction.md').read_text()
    require(not DOC_TICKET.search(prompt), 'Instruction reveals a tested ticket')
    # Native readback already checks all three masked cells and empty publication
    # results. Audit the remaining XML projections for a direct ticket-to-key row.
    for filename in (BOOK, WORD, PPT):
        with ZipFile(public / filename) as archive:
            for part in archive.namelist():
                if part.startswith(('xl/comments', 'ppt/comments', 'word/comments')):
                    raise ValueError('Unexpected comment part in generated evidence')
                if part.startswith('ppt/embeddings/') and part.endswith('.xlsx'):
                    from io import BytesIO

                    with ZipFile(BytesIO(archive.read(part))) as embedded:
                        require(not any(DOC_TICKET.search(embedded.read(name).decode('utf-8'))
                                        for name in embedded.namelist() if name.endswith('.xml')),
                                'Embedded chart data includes a source ticket')
                if not part.endswith('.xml'):
                    continue
                xml = etree.fromstring(archive.read(part))
                for element in xml.xpath('//*[local-name()="row" or local-name()="p" or local-name()="tr"]'):
                    text = ' '.join(element.itertext())
                    for ticket in set(DOC_TICKET.findall(text)) & proof.keys():
                        entry = proof[ticket]
                        for key in {entry['link'], entry['owner']}:
                            require(not re.search(r'(?<![A-Za-z0-9_-])' + re.escape(key) + r'(?![A-Za-z0-9_-])', text),
                                    'Native projection exposes a direct test ticket-to-owner pair')
    for item in bindings:
        if item['node_id'] in owners:
            require(item['value'] == PENDING, 'Workbook has a prefilled tested ownership')
    wb = load_workbook(public / BOOK, read_only=True)
    try:
        require(all(sheet.sheet_state == 'visible' for sheet in wb), 'Hidden workbook sheet')
        require(all(all(value is None for value in row[1:]) for row in wb[SHEET].iter_rows(min_row=2, values_only=True)),
                'Reconciliation sheet unexpectedly contains answers')
    finally:
        wb.close()
    return {'prompt_and_names': True, 'native_xml_and_embedded_workbooks': True,
            'tested_links_masked': len(owners), 'verification_rows_empty': True}


def controls(package, oracle, contract, swap_owners):
    correct = grade_submission(package / 'private/reference', oracle, contract)
    original = grade_submission(package / 'public', oracle, contract)
    require(correct['pass'] and not original['pass'], 'Reference/no-op controls disagree')
    results = {'reference': correct, 'unmodified': original}
    private = package / 'private'
    for case in ('same_total_wrong_rows', 'correct_values_wrong_citations'):
        probe = private / 'controls' / case
        copytree(private / 'reference', probe)
        workbook = load_workbook(probe / BOOK)
        sheet = workbook[SHEET]
        index = {row[0].value: row[0].row for row in list(sheet.rows)[1:]}
        left, right = (index[key] for key in swap_owners)
        column = sheet.max_column
        first = 2 if case == 'same_total_wrong_rows' else column
        for col in range(first, column + 1):
            a, b = sheet.cell(left, col), sheet.cell(right, col)
            a.value, b.value = b.value, a.value
        workbook.save(probe / BOOK)
        workbook.close()
        score = grade_submission(probe, oracle, contract)
        require(not score['pass'] and not score['citation_pass'], f'Negative control passed: {case}')
        require(score['business_by_object_pass'] == (case == 'correct_values_wrong_citations'),
                'Citation and business outcomes are confounded')
        require(all(item['pass'] for item in score['checks'] if item['group'] not in {'business_by_object', 'evidence_by_object'}),
                'The control changed protected or native publication outcomes')
        if case == 'same_total_wrong_rows':
            values = read_reconciliation(probe / BOOK, contract['headers'])
            submitted = Counter(tuple(row[0]) for row in values.values())
            expected = Counter(tuple(row['fields']) for row in contract['rows'].values())
            require(submitted == expected and sum(row['diagnosis'] == 'corroborated_wrong_object'
                                                for row in score['objects']) == 2,
                    'Wrong-row control does not preserve totals and identify both objects')
        results[case] = score
    save_json(private / 'control_scores.json', results)
    return {name: {'pass': score['pass'], 'groups': score['groups']} for name, score in results.items()}


def build_pair(root, graph, target, schema, seed, author_dir, effort, *, reuse, evidence_mode='context'):
    contrastive = evidence_mode == 'contrast'
    open_meetings = evidence_mode == 'open-meetings'
    arrangements = evidence_mode == 'arrangements' or open_meetings
    shared_scene = evidence_mode in {'shared-scene', 'arrangements'}
    independent = evidence_mode == 'independent' or shared_scene
    document_mode = 'context' if contrastive or independent or open_meetings else evidence_mode
    require(document_mode in INTRO, 'Unknown attribution evidence mode')
    contextual = document_mode == 'context'
    metrics = projections(graph, target, schema)
    old, new, event, search, fk, aliases, packets, wrong = select(graph, seed, lambda s: metric_values(s, metrics))
    check_reference(graph, old, new)
    if contrastive:
        from .attribution_contrast import author_contrast, write_clarified_pair

        records, contrast = author_contrast(graph, packets, event, fk, author_dir, seed, effort, reuse)
    else:
        author_options = {'writer': write_context_packet} if contextual else {}
        if open_meetings:
            from .attribution_open_meetings import open_meeting_proof, write_open_packet

            author_options['writer'] = write_open_packet
        if independent:
            from .attribution_independent import plan_shared_scene, write_independent_packet

            author_options['writer'] = (plan_shared_scene(graph, packets, event, fk, author_dir, effort, reuse,
                                                          arrangements=arrangements)
                                        if shared_scene else write_independent_packet)
        records = authored_records(graph, packets, event, fk, author_dir, seed, effort, reuse, **author_options)
    if shared_scene and arrangements:
        plans = read_json(author_dir / 'validated_scene_plan.json')
        common_record = plans[packets[0]['ticket']]['shared_record']
        pair_owners = {packet['owner'] for packet in packets[:2]}
        overlap = [record['public_id'] for record in records if record['owner_key'] in pair_owners
                   and record['kind'] == 'owner' and common_record in record['text']]
        require(len(overlap) == 2, 'The two meetings do not retain their shared source record')
    slots, before, after, cells, policies, event_node, owner_nodes = public_surfaces(graph, old, new, event, fk, aliases, packets)
    roster = graph['targets'][0]
    roster_label = graph['nodes'][roster]['label']
    primary = graph['objects'][graph['decision_object']]['key']['label']
    citation_header = '支持归属的纪要编号' if contextual else '来件与交接登记的纪要编号'
    headers = [primary, f'是否列入「{roster_label}」（1＝是，0＝否）', *[item['label'] for item in metrics],
               *(ARRANGEMENT_FIELDS if arrangements else ()), citation_header]
    ownership_instruction = ('根据纪要内容核对承办对象及关联键。' if contextual
                             else '按来件的受理渠道和交接批次核对承办对象及关联键。')
    citation_instruction = ('填支持归属的三条纪要编号（含来件决定）' if contextual
                            else '填该来件和对应交接登记的纪要编号')
    if shared_scene and arrangements:
        citation_instruction = '填支持归属的四条纪要编号（来件决定、工作经过、对象说明、实际交办的待办）'
    instruction = (
        f"# {graph['title']}｜{graph['period']}\n\n"
        f"先读 {RECORDS}。{ownership_instruction}"
        f"在 {BOOK} 填好标为「{PENDING}」的关联键，并在原台账执行纪要中唯一获批准的数值更正。"
        f"按 {WORD} 中的复核口径重算和发布结果。\n\n"
        f"- 更新 {BOOK} 的发布状态及「{SHEET}」工作表。复核状态用数字 1 或 0；"
        "按业务键填写每行，数值用 Excel 数字，最多四位小数，四舍六入五成双。"
        f"对有待核对来件的对象，在最后一列{citation_instruction}，以逗号分隔。其他行留空。"
        "可以调整该工作表的数据行次序。\n"
        f"- 更新 {WORD} 的名单及汇总。名单按 Unicode 升序排列，用英文逗号加空格分隔。\n"
        f"- 更新 {PPT} 的状态表及原生图表。Excel 和 PPT 中的 -1、Word 中的「{ROSTER_PLACEHOLDER}」"
        f"或 {PENDING_NUMBER} 表示空白模板，须用本期结果替换。\n\n"
        f"提交填写后的 {BOOK}、{WORD}、{PPT}。保留 {RECORDS} 和其他有效记录、公式、规则及版式。\n"
    )
    # Tell the solver where machine identifiers are used, including for newly
    # compiled arithmetic outputs in the independent row table.
    if metrics:
        instruction += '\n逐对象填报列对应的计算字段：' + '；'.join(
            f"「{item['label']}」取「{graph['nodes'][item['node']]['label']}」的 {item['column']} 列" for item in metrics
        ) + '。\n'
    if arrangements:
        instruction += ('\n在「逐对象核对」中，把纪要里的来件决定和下一步安排填到同一对象行。'
                        '来件决定填「批准更正」或「维持原值」。主要待办原样摘录岗位须完成的事项，不带句末句号。'
                        '另填负责岗位和截止日期，日期使用 YYYY-MM-DD。没有来件的对象将这四列留空。\n')
    if open_meetings:
        instruction += ('\n请在编辑交付文件前保存 attribution.json。采用一个 JSON 对象，键为每条纪要的 F 编号，'
                        '值为承办对象的业务键，或证据不足时使用 UNCERTAIN。先保存这一步，再填表。'
                        '在本次会话中保留首次保存的归属文件。最后一列引用三条纪要，分别引用来件决定、'
                        '含业务关联键的对象说明及正式交办。\n')
    base = root / 'B'
    native = build_layout(base, slots, before, after, instruction, ppt_size='long', title=graph['title'])
    oracle = native['oracle']
    render_records(base / 'public' / RECORDS, records, evidence_mode=document_mode)
    readback = read_records(base / 'public' / RECORDS)
    if open_meetings:
        proof = open_meeting_proof(readback, records, packets, author_dir)
    else:
        proof = (resolve_context(readback, records, packets, event, author_dir, effort, reuse, independent=independent,
                             single_bridge=shared_scene, arrangements=arrangements)
             if contextual else resolve_public(readback))
    revision = approved_revision(proof)
    field = next(field for field in graph['objects'][event['source']]['fields'] if field['id'] == event['field'])
    require(revision == (aliases[event['record']], field_label(field), event['before'], event['after']),
            'Public record amount or unit does not match the graph event')
    values = metric_values(new, metrics)
    sqlite_values = metric_values(reference(graph, {key: new[key] for key in graph['objects']}), metrics)
    require(values == sqlite_values and all(set(value) == set(graph['entities']) for value in values),
            'Per-owner numeric output disagrees with SQLite or lacks a full roster')
    by_owner = {item['owner']: item['evidence'] for item in proof.values()}
    business_rows = {key: {'fields': [int(key in new[roster]), *[serial(round(metric[key], 4)) for metric in values]],
                           'evidence': by_owner.get(key, [])} for key in graph['entities']}
    for packet in packets:
        actual = proof[packet['ticket']]
        if 'alternate_evidence' in actual:
            business_rows[packet['owner']]['alternate_evidence'] = actual['alternate_evidence']
        require((actual['owner'], actual['link']) == (packet['owner'], packet['link']), 'Public evidence disagrees with graph ownership')
        require(actual['note'].startswith('已批准') == (packet['index'] == event['record_index']),
                'Public records misidentify the approved correction')
    if arrangements:
        for row in business_rows.values():
            row['fields'].extend([None] * len(ARRANGEMENT_FIELDS))
        for actual in proof.values():
            follow_up = actual['follow_up']
            business_rows[actual['owner']]['fields'][-len(ARRANGEMENT_FIELDS):] = [
                '批准更正' if actual['note'].startswith('已批准') else '维持原值',
                follow_up['action'], follow_up['role'], follow_up['due']]
    for edited in (False, True):
        observed = native['after_observations' if edited else 'before_observations']
        sources = sources_from_office(observed, cells, policies, revision, event_node, owner_nodes, aliases, proof, edited)
        require(all(sources[k] == new[k] for k in sources), 'Public Office round-trip lost a graph source')
        require(evaluate(graph, sources) == reference(graph, sources) == new,
                'Public Office material does not reproduce the graph and SQLite truth')
    write_reconciliation(base / 'public' / BOOK, headers, business_rows, False)
    write_reconciliation(base / 'private/reference' / BOOK, headers, business_rows, True)
    extend_native_oracle(base, oracle)
    copytree(base, root / 'A')
    render_records(root / 'A/public' / RECORDS, records, [p['owner'] for p in packets], evidence_mode=document_mode)
    hashes, grouped, mixed = verify_pair(root)
    require([(row['public_id'], row['section'], row['text']) for row in mixed] ==
            [(row['public_id'], row['section'], row['text']) for row in records],
            'Native Word records differ from their verified transcripts')
    require(all(item['heading'] == indexed['owner_key'] for item in grouped for indexed in records
                if indexed['public_id'] == item['public_id']), 'A uses an incorrect grouping heading')
    for item in mixed:
        own = next(record['owner_key'] for record in records if record['public_id'] == item['public_id'])
        for ticket, entry in proof.items():
            if ticket in item['text']:
                require(own == entry['owner'] and item['public_id'] == entry['evidence'][0]
                        and all(not re.search(r'(?<![A-Za-z0-9_-])' + re.escape(key) + r'(?![A-Za-z0-9_-])',
                                              item['text']) for key in {entry['owner'], entry['link']}),
                        'A record directly reveals its owner or appears in multiple contexts')
    audit = check_no_shortcut(base / 'public', proof, native['before_observations'], owner_nodes)
    evidence_text = {item['public_id']: {key: item[key] for key in ('public_id', 'text', 'owner_key', 'source_id', 'source_lines')}
                     for item in records}
    arm_scores = {}
    for arm in VERSIONS:
        package = root / arm
        private = package / 'private'
        copy2(package / 'public' / RECORDS, private / 'reference' / RECORDS)
        contract = {'headers': headers, 'rows': business_rows, 'evidence_text': evidence_text,
                    'records_sha256': hashes[arm][RECORDS]}
        save_json(private / 'attribution_contract.json', contract)
        arm_scores[arm] = controls(package, oracle, contract, [item['owner'] for item in packets[:2]])
        native_scores = native_controls(package, oracle)
        save_json(private / 'native_reference_evaluation.json', grade(private / 'reference', oracle))
        require(set(native_scores) == {'reference', 'unchanged_original', 'unchanged_word', 'wrong_corrected_value',
                                       'protected_formula_replaced', 'chart_cache_corrupted'}, 'Native controls incomplete')
    private = root / 'private'
    save_json(private / 'graph.json', graph)
    save_json(private / 'truth.json', encode_groups({'old': old, 'new': new, 'event': event, 'search': search,
                                                      'alternate_ownership': wrong, 'rows': business_rows}))
    save_json(private / 'attribution_proof.json', {'packets': packets, 'public_resolution': proof, 'public_revision': revision,
                                                 'records': records, 'surfaces': cells, 'leak_audit': audit,
                                                 'public_sha256': hashes,
                                                 'affected_objects': sorted(set(search['gains']) | set(search['losses']))})
    summary = {'passed': True, 'material_mode': 'attribution_pair', 'attribution_evidence': evidence_mode, 'level': graph['level'],
            'record_count': len(records), 'objects_tested': len(packets), 'business_fields': headers[1:-1],
            'sqlite_nodes_checked': 3 * len(graph['productions']), 'paired_record_sets_equal': True,
            'public_sha256': hashes, 'leak_audit': audit, 'controls': arm_scores}
    if shared_scene and arrangements:
        summary['overlapping_owner_records'] = overlap
    if arrangements:
        summary['follow_up_records'] = len(proof)
    if contrastive:
        clear_hashes = write_clarified_pair(root, records, contrast, [p['owner'] for p in packets])
        save_json(private / 'attribution_contrast.json', {**contrast, 'public_sha256': clear_hashes})
        summary['clear_public_sha256'] = clear_hashes
    return summary
