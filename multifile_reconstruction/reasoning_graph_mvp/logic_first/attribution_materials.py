"""Author isolated source packets and verify their public ownership clues."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from itertools import islice
import json
import random
import re

from .business_author import call_business
from .business_view import unit_text
from .hotel_graph import save_json
from .program_graph import evaluate
from .program_operators import require
from .program_reference import reference
from .unified_program import ownership_paths, revisions


# Each anchor shares a real-looking business attribute with another candidate.
# Only the pair of attributes singles out a handover.
CLUES = [('服务台', '早班交接'), ('服务台', '晚班交接'), ('线上受理', '早班交接')]
SECTIONS = ('概述', '决定', '问题', '待办')


def select(graph, seed, metrics, *, completed=False, eligible=None):
    schemas = graph['objects']
    roster = graph['targets'][0]
    for old, new, event, search in islice(revisions(graph, seed), 150):
        if eligible is not None and not eligible(old, new):
            continue
        source = event['source']
        paths = ownership_paths(graph, source)
        if len(paths) != 1 or not paths[0] or any(
            field.get('target') == source for obj in schemas.values() for field in obj['fields']
        ):
            continue
        path, = paths
        fk = path[0][0]
        pk = schemas[source]['key']['id']
        indexes = {key: {row[schemas[key]['key']['id']]: row for row in new[key]} for key in schemas}

        def resolve(row):
            for field, target in path:
                row = indexes[target][row[field]]
            return row[schemas[graph['decision_object']]['key']['id']]

        event_index = event['record_index']
        if completed:
            field = event['field']
            link = old[source][event_index][fk]
            if sum(row[fk] == link and row[field] == event['before'] for row in old[source]) != 1:
                continue
        chosen = {resolve(new[source][event_index]): event_index}
        for index, row in enumerate(new[source]):
            chosen.setdefault(resolve(row), index)
        if len(chosen) < 3:
            continue
        sources = {key: new[key] for key in schemas}
        for alternative, other_index in list(chosen.items())[1:]:
            if ((event['entity'] in new[roster]) == (alternative in new[roster])
                    and not any(values.get(event['entity']) != values.get(alternative) for values in metrics(new))):
                continue
            swapped = [row.copy() for row in sources[source]]
            if completed:
                field = event['field']
                if old[source][other_index][field] != event['before']:
                    continue
                swapped[event_index][field] = event['before']
                swapped[other_index][field] = event['after']
            else:
                swapped[event_index][fk], swapped[other_index][fk] = swapped[other_index][fk], swapped[event_index][fk]
            wrong_sources = {**sources, source: tuple(swapped)}
            try:
                wrong = evaluate(graph, wrong_sources)
                independent = reference(graph, wrong_sources)
            except (ValueError, ArithmeticError):
                continue
            require(wrong == independent, 'SQLite disagrees on the alternate ownership')
            if completed and wrong[roster] == new[roster]:
                continue
            if (all(wrong[node] == new[node] for node in graph['targets']) and metrics(wrong) == metrics(new)):
                continue
            indexes_to_test = [event_index, other_index, next(index for index in chosen.values()
                                                              if index not in (event_index, other_index))]
            rng = random.Random(seed)
            aliases = {row[pk]: f'Q{code:05d}' for row, code in
                       zip(new[source], rng.sample(range(10000, 100000), len(new[source])), strict=True)}
            packets = []
            for index, clue in zip(indexes_to_test, CLUES, strict=True):
                row = new[source][index]
                packets.append({'index': index, 'owner': resolve(row), 'link': row[fk],
                                'ticket': aliases[row[pk]], 'clue': clue})
            return old, new, event, search, fk, aliases, packets, wrong
    raise ValueError('No revision provides three public handovers and a distinguishable alternate owner')


def field_label(spec):
    label = spec['label']
    return f"{label}（{unit_text(spec['unit'])}）" if spec['kind'] == 'number' else label


def anchor_line(packet, key_label, link_label):
    window, shift = packet['clue']
    return f"交接登记｜受理渠道：{window}；批次：{shift}；{key_label}：{packet['owner']}；{link_label}：{packet['link']}。"


def ticket_line(packet, field, event, approved):
    window, shift = packet['clue']
    return f"来件 {packet['ticket']}｜受理渠道：{window}；批次：{shift}。" + decision_note(field, event, approved)


def decision_note(field, event, approved):
    return (f"已批准将{field}由 {event['before']} 改为 {event['after']}。"
            if approved else '原台账数值有效，本次核对未批准更正。')


def call_stage(system, content, directory, effort, reuse):
    request = {'messages': [{'role': 'system', 'content': system},
                            {'role': 'user', 'content': json.dumps(content, ensure_ascii=False)}]}
    cache = directory / 'proposal.json'
    if reuse or cache.is_file():
        require(json.loads((directory / 'request.json').read_text()) == request, 'Recorded material request differs')
        return json.loads(cache.read_text())
    result, _ = call_business(request, directory, effort=effort)
    save_json(cache, result)
    return result


def write_packet(graph, packet, event, fk, directory, effort, reuse):
    source = graph['objects'][event['source']]
    entity = graph['objects'][graph['decision_object']]
    indicator = field_label(next(spec for spec in source['fields'] if spec['id'] == event['field']))
    link_label = next(spec['label'] for spec in source['fields'] if spec['id'] == fk)
    key_label = entity['key']['label']
    anchor = anchor_line(packet, key_label, '关联键（' + link_label + '）')
    ticket = ticket_line(packet, indicator, event, packet['index'] == event['record_index'])
    for attempt in (1, 2):
        folder = directory / f'attempt_{attempt:02}'
        try:
            raw = call_stage(
                'You are writing only one independent Chinese workplace handover. Return JSON only and use no tools.',
                {'topic': graph['title'], 'period': graph['period'], 'source_type': source['label'],
                 'exact_required_turns': [anchor, ticket],
                 'instruction': (
                     '写一场有背景、决议、疑问和待办的真实感业务交接。回复 {"turns":[{"speaker":"岗位","text":"一句话"}]}。'
                     '给出 7 至 12 个轮次。两个给定原句必须各作为完整独立发言原样出现。其余发言讨论作业影响和核对安排，'
                     '不要使用任何具体对象名、编号、数值或日期，不要增加其他业务规则或改变给定事实。'
                     '用自然场景补充记录，别说明你在写测试材料。'
                 )}, folder / 'dialogue', effort, reuse)
            turns = raw['turns']
            require(isinstance(turns, list) and 7 <= len(turns) <= 12, 'Expected 7–12 dialogue turns')
            transcript = []
            for item in turns:
                speaker, text = item['speaker'], item['text']
                require(isinstance(speaker, str) and 1 <= len(speaker) <= 16 and '\n' not in speaker
                        and isinstance(text, str) and 1 <= len(text) <= 240 and text == text.strip()
                        and '\n' not in text and '\r' not in text, 'Invalid dialogue turn')
                transcript.append(text)
            require(transcript.count(anchor) == transcript.count(ticket) == 1, 'Dialogue omitted or repeated a known fact')
            (folder / 'raw.txt').write_text(''.join(f"{i}. {turn['speaker']}：{turn['text']}\n"
                                                    for i, turn in enumerate(turns, 1)), encoding='utf-8')
            minutes = call_stage(
                'You independently extract minutes from this one Chinese transcript. Return JSON only and use no tools.',
                {'transcript': [{'line': i, **turn} for i, turn in enumerate(turns, 1)],
                 'instruction': (
                     '将发言整理为简短纪要。回复 {"records":[{"section":"概述|决定|问题|待办","line":1,"text":"整句发言"}]}。'
                     '六条以内，每个栏目至少一条；必须包含交接登记和含来件编号的决定。'
                     '逐字摘录完整单条发言，不含岗位前缀，并给出该原文行号。'
                 )}, folder / 'minutes', effort, reuse)
            records, seen = [], set()
            for item in minutes['records']:
                line, section, text = item['line'], item['section'], item['text']
                require(type(line) is int and 0 < line <= len(transcript) and line not in seen
                        and section in SECTIONS and text == transcript[line - 1], 'Summary lost its original source line')
                seen.add(line)
                kind = 'anchor' if text == anchor else 'ticket' if text == ticket else 'context'
                if kind == 'context':
                    require(not re.search(r'\d|交接登记｜|来件 Q|关联键（|受理渠道：|批次：', text) and not any(
                        re.search(r'(?<![\w-])' + re.escape(str(key)) + r'(?![\w-])', text, re.ASCII)
                        for key in [*graph['entities'], packet['link']]
                    ), 'Unbound context contains identifiable data or a new numeric claim')
                records.append({'section': section, 'text': text, 'source_lines': [line], 'kind': kind,
                                'owner_key': packet['owner'], 'source_id': directory.name})
            require(4 <= len(records) <= 6 and {item['section'] for item in records} == set(SECTIONS)
                    and {item['kind'] for item in records} == {'anchor', 'ticket', 'context'},
                    'Summary omitted a required section or graph-backed fact')
            save_json(folder / 'validation.json', {'accepted': True, 'facts': [anchor, ticket], 'records': records})
            return records
        except (KeyError, TypeError, ValueError, RuntimeError, OSError) as exc:
            save_json(folder / 'validation.json', {'accepted': False, 'error': str(exc)})
            if attempt == 2:
                raise ValueError(f'Material packet {directory.name} failed validation: {exc}') from exc


def authored_records(graph, packets, event, fk, directory, seed, effort, reuse, *, writer=write_packet):
    with ThreadPoolExecutor(max_workers=len(packets)) as workers:
        futures = [workers.submit(writer, graph, packet, event, fk, directory / f'source_{i:02}', effort, reuse)
                   for i, packet in enumerate(packets, 1)]
        records = [record for job in futures for record in job.result()]
    random.Random(seed).shuffle(records)
    for index, record in enumerate(records, 1):
        record['public_id'] = f'F{index:03}'
        if record['kind'] != 'context':
            packet = next(item for item in packets if item['owner'] == record['owner_key'])
            record['supports'] = [{'object_key': packet['owner'], 'source': event['source'],
                                   'field': fk, 'value': packet['link'], 'ticket': packet['ticket']}]
            if record['kind'] == 'ticket' and packet['index'] == event['record_index']:
                record['supports'].append({'object_key': packet['owner'], 'source': event['source'],
                                           'field': event['field'], 'value': event['after'], 'ticket': packet['ticket']})
    return records


ANCHOR = re.compile(r'交接登记｜受理渠道：([^；]+)；批次：([^；]+)；[^：]+：([^；]+)；[^：]+：([^。]+)。')
TICKET = re.compile(r'来件 (Q\d{5})｜受理渠道：([^；]+)；批次：([^。]+)。(.+)')


def resolve_public(records):
    """Recover owners using only text read from the participant's Word file."""
    anchors, tickets = [], {}
    for item in records:
        text, rid = item['text'], item['public_id']
        if match := ANCHOR.fullmatch(text):
            window, shift, owner, link = match.groups()
            anchors.append((window, shift, owner, link, rid))
        if match := TICKET.fullmatch(text):
            ticket, window, shift, note = match.groups()
            require(ticket not in tickets, 'Duplicate public ticket')
            tickets[ticket] = (window, shift, note, rid)
    require(len(anchors) == len(tickets) == 3, 'Public material lost a graph-bearing record')
    resolved = {}
    for ticket, (window, shift, note, rid) in tickets.items():
        matches = [a for a in anchors if a[:2] == (window, shift)]
        require(len(matches) == 1, 'Public attributes do not identify a unique handover')
        _, _, owner, link, anchor = matches[0]
        alternatives = [{'owner': a[2], 'conflicts': [field for field, left, right in
                         zip(('受理渠道', '批次'), (window, shift), a[:2], strict=True) if left != right]}
                        for a in anchors if a != matches[0]]
        require(any(len(a['conflicts']) == 1 for a in alternatives), 'No plausible public alternative')
        resolved[ticket] = {'owner': owner, 'link': link, 'note': note, 'evidence': [rid, anchor],
                            'alternatives': alternatives, 'clue': [window, shift]}
    require(len({item['owner'] for item in resolved.values()}) == len(resolved), 'Public clues repeat an owner')
    return resolved
