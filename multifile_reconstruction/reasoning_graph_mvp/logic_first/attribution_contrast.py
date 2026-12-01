"""Create a paired contrast from one set of overlapping handover records."""
from __future__ import annotations

from copy import deepcopy
from shutil import copy2, copytree

from .attribution_context import TICKET, mentions, validate_minutes
from .attribution_materials import authored_records, call_stage, field_label
from .hotel_graph import read_json, save_json
from .program_operators import require


def author_contrast(graph, packets, event, fk, directory, seed, effort, reuse):
    source = graph['objects'][event['source']]
    field = field_label(next(spec for spec in source['fields'] if spec['id'] == event['field']))
    link_label = next(spec['label'] for spec in source['fields'] if spec['id'] == fk)
    facts = []
    for packet in packets:
        approved = packet['index'] == event['record_index']
        note = (f"已批准将{field}由 {event['before']} 改为 {event['after']}。" if approved
                else '原台账数值有效，本次核对未批准更正。')
        facts.append({**{key: packet[key] for key in ('owner', 'link', 'ticket')}, 'decision': note})
    proposal = call_stage(
        'Author a single coherent set of three Chinese handovers for overlapping workplace incidents. Return JSON only.',
        {'topic': graph['title'], 'period': graph['period'], 'source_type': source['label'],
         'link_label': link_label, 'cases': facts, 'instruction': (
             '先为前两场选择一个真实可见的共同现象，两边都有；第三场涉及不同现象。'
             '前两场的对象句与决定句都要包含同一段简短的共同现象（shared_phrase）。'
             '前两场的决定要看起来可能属于对方。保留给定决定，用不同措辞刻画两场现场的两个独立细节。'
             '每场有一条 bridge，用具体工作过程解释为什么该场的决定符合其中一个现场细节。'
             '只看批准决定和两场对象句时，两边都说得通；补上正确的 bridge 后，全文能唯一推断。'
             '从第一场的 bridge 指定一段可直接复制的自然区分线索 cue，长度 5–36 字，不能包含任何编号、对象名、金额或日期。'
             '这段 cue 在第一场决定句里不能已经出现，也不应出现在其他场里。'
             '每场各写 8–12 轮完整发言，并为其选出恰好 6 条逐字摘录，覆盖概述、问题、决定、待办。'
             'owner 发言记录准确对象及关联键，也写出现场状况，但不写来件号。ticket 发言包含且只含自己来件号，'
             '不写对象或关联键，以该决定原样结尾。bridge 不含编号。非关键发言标为 context。'
             '避免虚构另一项批准、金额或规则。回复 {"shared_phrase":"共同现象","cue":"第一场可复制的短语",'
             '"packets":[{"ticket":"来件号","turns":[{"speaker":"岗位","text":"一句"}],'
             '"records":[{"line":1,"section":"概述","kind":"owner","text":"原话"}]}]}。'
         )}, directory / 'contrast_author', effort, reuse)
    items = proposal['packets']
    by_ticket = {item['ticket']: item for item in items}
    require(len(by_ticket) == len(items) == len(packets) and set(by_ticket) == {p['ticket'] for p in packets},
            'Contrast author must cover each ticket exactly once')
    notes = {fact['ticket']: fact['decision'] for fact in facts}

    def from_proposal(graph, packet, event, fk, location, effort, reuse):
        item = by_ticket[packet['ticket']]
        turns = item['turns']
        require(isinstance(turns, list) and 8 <= len(turns) <= 12
                and all(isinstance(t['speaker'], str) and t['speaker'].strip() and isinstance(t['text'], str)
                        and 1 <= len(t['text']) <= 280 and len(t['text'].splitlines()) == 1 for t in turns),
                'Invalid contrast transcript')
        require(len(item['records']) == 6, 'Contrast sides must have six records per owner')
        validated = validate_minutes(turns, item['records'], packet, graph['entities'], notes[packet['ticket']],
                                     location.name)
        save_json(location / 'transcript.json', turns)
        return validated

    records = authored_records(graph, packets, event, fk, directory, seed, effort, reuse, writer=from_proposal)
    keyed = {(record['owner_key'], record['kind']): record for record in records if record['kind'] != 'context'}
    owner, foil = (p['owner'] for p in packets[:2])
    phrase = proposal['shared_phrase']
    require(isinstance(phrase, str) and 3 <= len(phrase) <= 20
            and all(phrase in keyed[key, kind]['text'] for key in (owner, foil) for kind in ('owner', 'ticket')),
            'The two candidates must visibly share the same incident')
    ticket = keyed[owner, 'ticket']
    cue = proposal['cue']
    require(isinstance(cue, str) and 5 <= len(cue) <= 36 and len(cue.splitlines()) == 1
            and not TICKET.search(cue) and not any(c.isdigit() for c in cue)
            and not any(mentions(cue, p[key]) for p in packets for key in ('owner', 'link'))
            and cue in keyed[owner, 'bridge']['text']
            and cue not in ticket['text']
            and not any(cue in r['text'] for r in records if r['owner_key'] != owner),
            'The clarification must be existing, first-party context without a key')
    return records, {'record_id': ticket['public_id'], 'cue': cue, 'shared_phrase': phrase,
                     'source_id': keyed[owner, 'bridge']['public_id'], 'correct_owner': owner, 'other_owner': foil}


def clarify(records, contrast):
    result = deepcopy(records)
    matches = [r for r in result if r['public_id'] == contrast['record_id']]
    require(len(matches) == 1, 'Expected one decision to clarify')
    decision, = matches
    old = decision['text']
    cue = contrast['cue'].rstrip('。；，')
    decision['text'] = f'现场另记：{cue}。{old}'
    return result


def write_clarified_pair(root, records, contrast, owners):
    from . import attribution_office as office
    from ...build import digest

    clarified = clarify(records, contrast)
    by_id = {r['public_id']: r['text'] for r in clarified}
    clear = root / 'clear'
    for arm in office.VERSIONS:
        package = clear / arm
        copytree(root / arm, package)
        public, private = package / 'public', package / 'private'
        office.render_records(public / office.RECORDS, clarified, owners if arm == 'A' else None)
        copy2(public / office.RECORDS, private / 'reference' / office.RECORDS)
        relative = private / 'attribution_contract.json'
        contract = read_json(relative)
        identifier = contrast['record_id']
        contract['evidence_text'][identifier]['text'] = by_id[identifier]
        contract['records_sha256'] = digest(public / office.RECORDS)
        save_json(relative, contract)
        require(office.grade_submission(private / 'reference', read_json(private / 'oracle.json'), contract)['pass'],
                'Clarifying text invalidated the reference')
    hashes, _, _ = office.verify_pair(clear)
    for arm in office.VERSIONS:
        original = root / arm / 'public'
        modified = clear / arm / 'public'
        changes = [(a, b) for a, b in zip(office.read_records(original / office.RECORDS),
                                         office.read_records(modified / office.RECORDS), strict=True) if a != b]
        require(len(changes) == 1 and changes[0][0]['public_id'] == contrast['record_id']
                and {key: value for key, value in changes[0][0].items() if key != 'text'}
                == {key: value for key, value in changes[0][1].items() if key != 'text'}
                and all(digest(original / n) == h for n, h in hashes[arm].items() if n != office.RECORDS),
                'Clarification changed more than the intended record or affected another asset')
    return hashes
