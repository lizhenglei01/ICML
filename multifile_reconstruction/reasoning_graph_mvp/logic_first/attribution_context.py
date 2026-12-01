"""Write natural source minutes and verify an ownership chain from public text."""
from __future__ import annotations

import re

from .attribution_materials import SECTIONS, call_stage, field_label
from .hotel_graph import save_json
from .program_operators import require


TICKET = re.compile(r'(?<![A-Za-z0-9_-])Q\d{5}(?![A-Za-z0-9_-])')
RECORD_KINDS = {'owner', 'bridge', 'ticket', 'context'}


def mentions(text, key):
    return re.search(r'(?<![A-Za-z0-9_-])' + re.escape(str(key)) + r'(?![A-Za-z0-9_-])', text) is not None


def write_context_packet(graph, packet, event, fk, directory, effort, reuse):
    source = graph['objects'][event['source']]
    entity = graph['objects'][graph['decision_object']]
    indicator = field_label(next(spec for spec in source['fields'] if spec['id'] == event['field']))
    link_label = next(spec['label'] for spec in source['fields'] if spec['id'] == fk)
    approved = packet['index'] == event['record_index']
    note = (f"已批准将{indicator}由 {event['before']} 改为 {event['after']}。"
            if approved else '原台账数值有效，本次核对未批准更正。')
    for attempt in (1, 2):
        folder = directory / f'attempt_{attempt:02}'
        try:
            raw = call_stage(
                'Write only one independent Chinese workplace handover. Return JSON only and use no tools.',
                {'topic': graph['title'], 'period': graph['period'], 'source_type': source['label'],
                 'owner_label': entity['key']['label'], 'owner': packet['owner'], 'link_label': link_label,
                 'link': packet['link'], 'ticket': packet['ticket'], 'verbatim_decision': note,
                 'instruction': (
                     '共同背景是多个对象在同一报告期有相似的业务问题。只写其中一场连贯的交接，含背景、决定、问题和待办。'
                     '自行选择符合本主题的业务现场、作业过程或前后事件。'
                     '归属依据须分散到三条发言：一条介绍具体承办对象和关联键以及发生的事，'
                     '一条解释该事情与后续处置之间的实际联系，另一条用不同的措辞描述来件和处置。'
                     '含来件号的发言只出现该来件号，末尾原样写批准决定，不写承办对象或关联键。'
                     '解释联系的发言也不写对象、关联键或来件号。读者应能靠三句的内容接起来，'
                     '不能靠重复的编号、渠道和批次、相同标签或固定短语做配对。不要虚构其他金额、审批或业务规则。'
                     '回复 {"turns":[{"speaker":"岗位","text":"完整一条发言"}]}，共 8 至 12 条。'
                 )}, folder / 'dialogue', effort, reuse)
            turns = raw['turns']
            require(isinstance(turns, list) and 8 <= len(turns) <= 12, 'Expected 8–12 dialogue turns')
            require(all(isinstance(t['speaker'], str) and 1 <= len(t['speaker']) <= 16
                        and len(t['speaker'].splitlines()) == 1 and isinstance(t['text'], str)
                        and 1 <= len(t['text']) <= 280 and t['text'] == t['text'].strip()
                        and len(t['text'].splitlines()) == 1 for t in turns), 'Invalid context dialogue turn')
            (folder / 'raw.txt').write_text(''.join(f"{i}. {turn['speaker']}：{turn['text']}\n"
                                                    for i, turn in enumerate(turns, 1)), encoding='utf-8')
            extract = call_stage(
                'Independently extract minutes from one Chinese transcript. Return JSON only and use no tools.',
                {'transcript': [{'line': i, **turn} for i, turn in enumerate(turns, 1)],
                 'instruction': (
                     '逐字摘录 5 到 7 条完整发言，覆盖概述、决定、问题、待办。每条带原文行号和栏目。'
                     '将明确承办对象和关联键的发言标为 owner，将能把该承办对象的情况与来件处置联系起来的发言标为 bridge，'
                     '含来件号及决定的发言标为 ticket，其他为 context。前三类各摘一条。'
                     '回复 {"records":[{"section":"概述","kind":"owner","line":1,"text":"完整一条发言"}]}。'
                 )}, folder / 'minutes', effort, reuse)
            records = validate_minutes(turns, extract['records'], packet, graph['entities'], note, directory.name)
            save_json(folder / 'validation.json', {'accepted': True, 'records': records})
            return records
        except (KeyError, TypeError, ValueError, RuntimeError, OSError) as exc:
            save_json(folder / 'validation.json', {'accepted': False, 'error': str(exc)})
            if attempt == 2:
                raise ValueError(f'Context packet {directory.name} failed validation: {exc}') from exc


def validate_minutes(turns, minutes, packet, owners, note, source_id, *, abstract=False):
    result, seen = [], set()
    for item in minutes:
        section, text, kind = (item[key] for key in ('section', 'text', 'kind'))
        lines = item['lines'] if abstract else [item['line']]
        require(isinstance(lines, list) and 1 <= len(lines) <= 4
                and all(type(line) is int and 0 < line <= len(turns) for line in lines)
                and len(set(lines)) == len(lines) and section in SECTIONS and kind in RECORD_KINDS
                and isinstance(text, str) and 1 <= len(text) <= 280 and len(text.splitlines()) == 1,
                'Summary requires valid source lines and one sentence entry')
        if not abstract:
            line, = lines
            require(line not in seen and text == turns[line - 1]['text'], 'Summary must quote a unique source line')
            seen.add(line)
        else:
            require(text not in seen, 'Summary duplicated an entry')
            seen.add(text)
        require(not re.search(r'交接登记[｜|]|受理渠道[：:]|批次[：:]', text), 'Legacy matching fields in context material')
        ticket_ids = TICKET.findall(text)
        visible_owners = [owner for owner in owners if mentions(text, owner)]
        if kind == 'owner':
            require(visible_owners == [packet['owner']] and mentions(text, packet['link']) and not ticket_ids,
                    'Owner line must identify its own object and link without a ticket')
        else:
            require(not visible_owners and not mentions(text, packet['link']),
                    'A decision or context line exposes the direct ownership key')
            if kind == 'ticket':
                require(ticket_ids == [packet['ticket']] and text.endswith(note), 'Ticket or approved fact changed')
            else:
                require(not ticket_ids, 'Only the decision line may identify the ticket')
        result.append({'section': section, 'text': text, 'source_lines': lines, 'kind': kind,
                       'owner_key': packet['owner'], 'source_id': source_id})
    minimum, maximum = (9, 12) if abstract else (5, 7)
    require(minimum <= len(result) <= maximum and {r['section'] for r in result} == set(SECTIONS)
            and all(sum(r['kind'] == kind for r in result) == 1 for kind in ('ticket', 'owner', 'bridge')),
            'Context minutes must contain the three evidence lines and cover all sections')
    return result


def review_public(records, directory, effort, reuse, *, arrangements=False):
    # Project only what a solver sees in the mixed document, even during replay.
    public = [{key: record[key] for key in ('public_id', 'section', 'text')} for record in records]
    return call_stage(
        'Independently audit the visible evidence. Use only the supplied records. Return JSON only.',
        {'records': public, 'instruction': (
            '逐个找出来件的承办对象和关联键，依据纪要内容解释归属。判断唯一时提供三个关键纪要编号，'
            '依次为来件决定、解释业务联系、明确对象及关联键。若有多个合理去向，请将 owner 和 link 设为 null，'
            '给出从原文可见的候选对象名称。不要靠排除后只剩一个对象来猜，不要补充常识里原文没有的具体事实。'
            '如果仅凭重复字段、相同标签、相同短语或配对标识就能认出对象，direct_match 写 true。'
            '回复 {"tickets":[{"ticket":"Q12345","owner":"对象或null","link":"键或null","evidence":["F001","F002","F003"],'
            '"candidates":[],"reason":"解释每条文字如何支持或不能确定归属","direct_match":false}]}。' + (
                '同时为每件找到另外一条实际交办的待办编号，填在 follow_up_record。'
                '解释为什么这条待办与来件决定属于同一件事；无法从文字确认时填 null。'
                if arrangements else ''
            )
        )}, directory, effort, reuse)['tickets']


def resolve_context(records, written_records, packets, event, directory, effort, reuse, *, independent=False,
                    single_bridge=False, arrangements=False):
    roles = {(r['owner_key'], r['kind']): r['public_id'] for r in written_records if r['kind'] != 'context'}
    text_by_id = {r['public_id']: r['text'] for r in records}
    private_records = {r['public_id']: r for r in written_records}
    review_options = {'arrangements': True} if arrangements else {}
    replies = review_public(records, directory / 'review', effort, reuse, **review_options)
    by_ticket = {item['ticket']: item for item in replies}
    require(len(by_ticket) == len(replies) == len(packets)
            and set(by_ticket) == {packet['ticket'] for packet in packets}, 'Context review omitted or repeated a ticket')
    resolved = {}
    for packet in packets:
        owner, link, ticket = (packet[key] for key in ('owner', 'link', 'ticket'))
        approved = packet['index'] == event['record_index']
        evidence = [roles[owner, kind] for kind in ('ticket', 'bridge', 'owner')]
        reply = by_ticket[ticket]
        cited = reply['evidence']
        eligible_alternate = (independent and not (single_bridge and approved)
                              and isinstance(cited, list) and len(cited) == 3
                              and cited[0] == evidence[0] and cited[2] == evidence[2]
                              and isinstance(cited[1], str) and cited[1] in private_records
                              and private_records[cited[1]]['owner_key'] == owner
                              and private_records[cited[1]]['kind'] == 'context')
        direct_allowed = (independent and not approved and reply['direct_match'] is True
                          and (not arrangements or packet not in packets[:2]))
        require((reply['owner'], reply['link']) == (owner, link) and (cited == evidence or eligible_alternate)
                and (reply['direct_match'] is False or direct_allowed)
                and isinstance(reply['reason'], str) and bool(reply['reason'].strip()),
                'Blind review did not recover the three-line business evidence')
        ticket_line, _, owner_line = (text_by_id[rid] for rid in evidence)
        require(TICKET.findall(ticket_line) == [ticket] and mentions(owner_line, owner)
                and mentions(owner_line, link), 'Review answer lacks supporting text')
        approval = re.search(r'已批准将[^\n]+由 -?\d+ 改为 -?\d+。$', ticket_line)
        require(bool(approval) == approved, 'Public context lost the approved change')
        resolved[ticket] = {'owner': owner, 'link': link, 'evidence': cited,
                            'note': approval[0] if approval else '原台账数值有效，本次核对未批准更正。',
                            'reason': reply['reason']}
        if cited != evidence:
            resolved[ticket]['alternate_evidence'] = evidence
        if arrangements:
            action_record = private_records.get(reply.get('follow_up_record'))
            require(action_record is not None and action_record['owner_key'] == owner and 'follow_up' in action_record,
                    'Blind review did not recover the follow-up for this decision')
            resolved[ticket]['follow_up'] = action_record['follow_up']
            resolved[ticket]['evidence'] = [*cited, action_record['public_id']]
            if cited != evidence:
                resolved[ticket]['alternate_evidence'] = [*evidence, action_record['public_id']]
    approved_packet = next(p for p in packets if p['index'] == event['record_index'])
    approved_ticket = approved_packet['ticket']
    approval_evidence = resolved[approved_ticket]
    bridge = approval_evidence['evidence'][1]
    removed = {bridge, approval_evidence.get('alternate_evidence', approval_evidence['evidence'])[1]}
    without_bridge = [r for r in records if r['public_id'] not in removed]
    replies = review_public(without_bridge, directory / 'review_without_bridge', effort, reuse)
    targets = [item for item in replies if item['ticket'] == approved_ticket]
    require(len(targets) == 1 and targets[0]['owner'] is None and targets[0]['link'] is None,
            'Blind review still resolved the approved ticket without its bridge')
    candidates = targets[0]['candidates']
    require(isinstance(candidates, list) and {packets[0]['owner'], packets[1]['owner']} <= set(candidates)
            <= {packet['owner'] for packet in packets}, 'Bridge removal did not leave the intended plausible alternative')
    save_json(directory / 'context_validation.json', {'full': resolved, 'removed_public_id': bridge,
                                                       'removed_public_ids': sorted(removed),
                                                       'without_bridge': targets[0]})
    return resolved
