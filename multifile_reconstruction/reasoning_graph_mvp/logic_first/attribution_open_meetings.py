"""Write independent handovers before extracting and mixing their records."""
from datetime import date
from pathlib import Path
import re

from .attribution_materials import SECTIONS, call_stage, field_label
from .hotel_graph import read_json, save_json
from .program_operators import require


def mentions(text, key):
    return bool(re.search(r'(?<![A-Za-z0-9_-])' + re.escape(key) + r'(?![A-Za-z0-9_-])', text))


def write_open_packet(graph, packet, event, fk, directory, effort, reuse):
    source = graph['objects'][event['source']]
    field = field_label(next(item for item in source['fields'] if item['id'] == event['field']))
    link_label = next(item['label'] for item in source['fields'] if item['id'] == fk)
    decision = (f"已批准将{field}由 {event['before']} 改为 {event['after']}。"
                if packet['index'] == event['record_index'] else '原台账数值有效，本次核对未批准更正。')
    context = {'主题': graph['title'], '期间': graph['period'], '记录类别': source['label'],
               '承办对象': packet['owner'], '关联字段': link_label, '关联值': packet['link'],
               '来件号': packet['ticket'], '决定原句': decision}
    record_key = packet.get('record_key')
    matching = ''
    preserve_matching = ''
    if record_key is not None:
        channel, shift = packet['clue']
        context.update({'原记录编号': record_key, '受理渠道': channel, '交接批次': shift})
        matching = ('承办发言还须逐字包含原记录编号、受理渠道和交接批次；正式决定发言也须写实际受理渠道和交接批次，'
                    '但禁止告诉读者原记录编号，不把来件号和原记录编号放在同一发言里。'
                    '其他发言不写原记录编号或来件号，不凭空增加受理渠道或批次。')
        preserve_matching = ('逐字保留承办发言里的原记录编号、受理渠道和交接批次，也逐字保留正式决定发言中的渠道和批次。'
                             '承办条不含来件号，其余条不含原记录编号。')
    draft = call_stage(
        '你是业务交接记录的撰写者。只返回 JSON。', context | {'instruction': (
            '只写这一场独立交接，写18到26轮发言。写一个自然、完整的工作经过：当天是怎么发现问题、'
            '现场试过什么、后来拿到了什么材料、最终如何处理，以及谁在何时完成下一步。中间经过由你决定。'
            '一轮交代承办对象和关联值，也交代这场交接真实发生的一件事。另一个靠后的发言逐字保留来件号'
            '和决定原句，该发言省略承办对象及关联值。决定与待办有工作的来龙去脉，不靠专设暗号、'
            '机械重复或专门替读者解释归属的句子来串联。不要另加会改变台账的决定或金额。'
            + matching + '另写一轮明确交办，逐字包含你给出的 action、role、due，due 用 YYYY-MM-DD。'
            '回复 {"turns":[{"speaker":"岗位","text":"发言"}],"follow_up":{"action":"不带句号的事项","role":"负责岗位","due":"日期"}}。'
        )}, directory / 'dialogue', effort, reuse)
    turns = draft['turns']
    require(isinstance(turns, list) and 18 <= len(turns) <= 26 and all(
        isinstance(turn['speaker'], str) and turn['speaker'].strip()
        and isinstance(turn['text'], str) and 1 <= len(turn['text']) <= 280
        and len(turn['text'].splitlines()) == 1 for turn in turns), 'Invalid open meeting transcript')
    follow_up = draft['follow_up']
    require(set(follow_up) == {'action', 'role', 'due'}
            and all(isinstance(value, str) and value.strip() for value in follow_up.values())
            and date.fromisoformat(follow_up['due']).isoformat() == follow_up['due']
            and not re.search(r'[。！？\n]', follow_up['action']), 'Invalid open meeting follow-up')
    save_json(directory / 'transcript.json', turns)
    summary = call_stage(
        '你是这场交接的整理员。只根据这份原始对话写纪要。只返回 JSON。',
        {'transcript': [{'line': i, **turn} for i, turn in enumerate(turns, 1)],
         'instruction': (
            '用9至12条短纪要保留概述、问题、决定和待办。照常整理一场交接，按原意记录经过，'
            '不补写人工标记、归属总结或原话未说明的因果。各条尽量保留可作为后续工作的具体事实。'
            '只在说明承办对象的一条保留对象编号及关联值，kind=owner。'
            '单独保留含来件号和正式决定的一条，kind=ticket，逐字保留来件号和决定原句，'
            '也保留该轮说明实际怎么做的文字。单独保留交办的一条，kind=action，'
            '逐字保留交办原话里的事项、岗位和日期。其他均为 context。'
            + preserve_matching + '每条 source_lines 填支持该条内容的1至4个原文行号。'
            '回复 {"records":[{"text":"纪要","section":"概述、问题、决定或待办","kind":"类别","source_lines":[1]}]}。'
        )}, directory / 'minutes', effort, reuse)
    records = summary['records']
    require(isinstance(records, list) and 9 <= len(records) <= 12, 'Invalid meeting record count')
    labelled = {}
    for index, item in enumerate(records, 1):
        text, section, kind, lines = (item[key] for key in ('text', 'section', 'kind', 'source_lines'))
        require(isinstance(text, str) and 1 <= len(text) <= 320 and len(text.splitlines()) == 1
                and section in SECTIONS and kind in {'owner', 'ticket', 'action', 'context'},
                'Invalid meeting record')
        require(isinstance(lines, list) and 1 <= len(lines) <= 4 and len(set(lines)) == len(lines)
                and all(type(line) is int and 1 <= line <= len(turns) for line in lines), 'Invalid transcript references')
        original = '\n'.join(turns[line - 1]['text'] for line in lines)
        if kind != 'context':
            require(kind not in labelled, f'Multiple {kind} records')
            labelled[kind] = text, original
        if kind != 'owner':
            require(not any(mentions(text, packet[key]) for key in ('owner', 'link')),
                    'A record directly reveals its object')
        if record_key is not None:
            require(mentions(text, record_key) == (kind == 'owner'), 'Unlabelled or missing original record key')
        require((packet['ticket'] in text) == (kind == 'ticket'), 'Unlabelled or missing ticket')
        item.update(owner_key=packet['owner'], source_id=f"{directory.name}-{index:02d}")
    require(set(labelled) == {'owner', 'ticket', 'action'}, 'Missing a required record')
    literals_by_kind = {'owner': (packet['owner'], packet['link']), 'ticket': (packet['ticket'], decision),
                        'action': tuple(follow_up.values())}
    if record_key is not None:
        literals_by_kind['owner'] += (record_key, *packet['clue'])
        literals_by_kind['ticket'] += tuple(packet['clue'])
    for kind, literals in literals_by_kind.items():
        require(all(literal in text for literal in literals for text in labelled[kind]),
                f'Transcript and summaries differ on the actual {kind}')
    require(len({item['text'] for item in records}) == len(records), 'Duplicate meeting record')
    save_json(directory / 'validated_minutes.json', {'records': records, 'decision': decision, 'follow_up': follow_up})
    return records


def open_meeting_proof(readback, records, packets, directory):
    """Read decision and action data verified against independent source transcripts."""
    source = {item['public_id']: item for item in records}
    proof = {}
    for index, packet in enumerate(packets, 1):
        verified = read_json(Path(directory) / f'source_{index:02}' / 'validated_minutes.json')
        private_owner = packet['owner']
        rows = {source[item['public_id']]['kind']: item for item in readback
                if source[item['public_id']]['owner_key'] == private_owner}
        evidence = [rows[kind]['public_id'] for kind in ('ticket', 'owner', 'action')]
        proof[packet['ticket']] = {'owner': private_owner, 'link': packet['link'], 'evidence': evidence,
                                   'note': verified['decision'], 'follow_up': verified['follow_up']}
    return proof
