"""Create one source meeting at a time, then summarize each complete transcript."""
from datetime import date
from functools import partial
import re

from .attribution_context import TICKET, mentions, validate_minutes
from .attribution_materials import call_stage, field_label
from .hotel_graph import save_json
from .program_operators import require


def follow_up_sentence(follow_up):
    return f"{follow_up['role']}须在 {follow_up['due']} 前完成{follow_up['action']}。"


def plan_shared_scene(graph, packets, event, fk, directory, effort, reuse, *, arrangements=False):
    source = graph['objects'][event['source']]
    field = field_label(next(spec for spec in source['fields'] if spec['id'] == event['field']))
    scope = [{'ticket': packet['ticket'], 'owner': packet['owner'], 'link': packet['link'],
              'role': role} for packet, role in zip(packets, ('approved', 'alternative', 'other'), strict=True)]
    follow_up_instruction = (
        '每场另加 follow_up 对象，含 action（主要待办，动词开头的简短文字）、role（负责岗位）和 due（YYYY-MM-DD）。'
        '相似两场的待办必须不同，且各自承接本场工作。它们都是给现有决定安排后续工作，不启动新的台账更正。'
        '两个待办的表达能与相似的现场经过联系起来，但任何待办里都不能写对象号或来件号。'
        '后续模型只看到其中一场。每场的建议要足够具体，让写作者能分别记录业务决定和待办。'
    ) if arrangements else ''
    proposal = call_stage(
        'Plan three workplace incidents before independent meetings are written. Return JSON only.',
        {'topic': graph['title'], 'period': graph['period'], 'source_type': source['label'],
         'changed_field': field, 'approved_direction': '上调' if event['after'] > event['before'] else '下调',
         'cases': scope, 'instruction': (
             '给前两场设计一个共同发生的业务疑问，以及两场当时都会查看的一种普通凭证。'
             '来件是否获批和业务数值已固定，不要改变。第三场处理另一种日常问题。'
             '每场写一个开场的具体观察、一个能和开场对上的现场细节、一条核对后的发现，以及经手人如何办理来件。'
             '获批来件的办理过程只提两场共有的事项和凭证，不能带该场特有的地点、物品、编号或判断依据。'
             '在获批场的 finding 写一件具体核对经过。经过能把本场的现场细节和审批依据连起来，'
             '但不直接说场地号、来件号或给出审批句。若只看到来件和两个开场，两个场地都必须说得通。'
             '另一场可有自己的待办或判断经过，用来区分它自己的来件，不要写一条和获批来件直接矛盾的说明。'
             '不新增政策、具体金额、新审批、编号暗号或需要单独改台账的业务事实。仅 ticket 字段带编号。'
             + follow_up_instruction +
             '输出 {"shared_incident":"两场开头共有的真实情形","shared_record":"两场共同查看的凭证名称",'
             '"cases":[{"ticket":"来件号","observation":"开场观察","local_detail":"现场细节",'
             '"finding":"核对过程和发现","ticket_context":"办理该来件的过程"}]}。'
         )}, directory / 'scene_plan', effort, reuse)
    drafts = proposal['cases']
    require(isinstance(drafts, list) and len(drafts) == len(packets), 'Scenario plan must cover all source meetings')
    by_ticket = {draft['ticket']: draft for draft in drafts}
    require(by_ticket.keys() == {packet['ticket'] for packet in packets}, 'Scenario plan changed the source tickets')
    common = {key: proposal[key] for key in ('shared_incident', 'shared_record')}
    used_keys = {packet[key] for packet in packets for key in ('owner', 'link')}

    def valid_prose(value, minimum=3, maximum=220):
        return (isinstance(value, str) and minimum <= len(value.strip()) <= maximum and len(value.splitlines()) == 1
                and not TICKET.search(value) and not any(mentions(value, key) for key in used_keys)
                and not re.search(r'\d[\d,.]*\s*[万元块]|已批准将|原台账数值有效', value))

    require(all(valid_prose(value) for value in common.values()), 'Scenario plan changed fixed evidence')
    result = {}
    for i, packet in enumerate(packets):
        ticket = packet['ticket']
        case = {key: by_ticket[ticket][key] for key in ('observation', 'local_detail', 'finding', 'ticket_context')}
        require(all(valid_prose(value) for value in case.values()), 'Scenario plan changed fixed evidence')
        if arrangements:
            follow_up = by_ticket[ticket]['follow_up']
            require(isinstance(follow_up, dict) and set(follow_up) == {'action', 'role', 'due'},
                    'A follow-up needs an action, a responsible role, and a due date')
            require(valid_prose(follow_up['action'], maximum=115) and valid_prose(follow_up['role'], 2, 24)
                    and not any(re.search(r'[。！？]', follow_up[key]) for key in ('action', 'role')),
                    'Invalid follow-up action or role')
            require(date.fromisoformat(follow_up['due']).isoformat() == follow_up['due'], 'Use an ISO follow-up date')
            case['follow_up'] = follow_up
        result[ticket] = {**(common if i < 2 else {}), **case, 'approved': i == 0}
    require(len({case['local_detail'] for case in result.values()}) == len(packets),
            'Scenario plan did not distinguish the actual investigations')
    if arrangements:
        require(len({case['follow_up']['action'] for case in result.values()}) == len(packets),
                'Independent meetings must have distinct primary actions')
    save_json(directory / 'validated_scene_plan.json', result)
    return partial(write_independent_packet, briefs=result)


def write_independent_packet(graph, packet, event, fk, directory, effort, reuse, *, briefs=None):
    source = graph['objects'][event['source']]
    field = field_label(next(spec for spec in source['fields'] if spec['id'] == event['field']))
    decision = (f"已批准将{field}由 {event['before']} 改为 {event['after']}。"
                if packet['index'] == event['record_index'] else '原台账数值有效，本次核对未批准更正。')
    topic = graph['title']
    link_label = next(spec['label'] for spec in source['fields'] if spec['id'] == fk)
    owner_prefix = f"承办对象为 {packet['owner']}，{link_label}为 {packet['link']}。"
    brief = briefs[packet['ticket']] if briefs is not None else None
    follow_up = brief.get('follow_up') if brief else None
    action = follow_up_sentence(follow_up) if follow_up else None
    dialogue_hint = (
        '按 case_brief 写这一场。开头同时保留 observation、local_detail，以及有的话 shared_incident 和 shared_record。'
        '在独立的一轮写 finding。最后的来件发言保留 ticket_context 和固定决定。'
        '若本场获批，来件发言只用共有的事项和凭证，其他发言不要重复 finding 中的决定性发现。'
    ) if brief else ''
    summary_hint = (
        'owner 需保留开场的共同情形、共有凭证及具体现场细节。bridge 要保留现场细节如何关联到核对发现。'
        '若本场获批，决定性的核对发现只写在 bridge 一条，不写进 owner、来件及其他纪要。'
    ) if brief else ''
    if action:
        dialogue_hint += ('结束前另写一轮交办下一步，保留给定 follow_up_sentence 原句。'
                          '先在同一轮用日常语气交代这项待办针对的现场情况。'
                          '该轮不得出现对象号、关联键或来件号。不要反复复述岗位和截止日。')
        summary_hint += ('另写一条待办，保留这项行动针对的事情，并以给定 follow_up_sentence 逐字结尾。'
                         '待办使用 context；它和来件决定必须是两条，不得用对象号或来件号把它们粘在一起。')
    draft = call_stage(
        'Write one original Chinese workplace handover as a dialogue. Return JSON only.',
        {'topic': topic, 'period': graph['period'], 'source_type': source['label'],
         'owner': packet['owner'], 'key_label': link_label,
         'link': packet['link'], 'ticket': packet['ticket'], 'verbatim_decision': decision,
         **({'case_brief': brief} if brief else {}),
         **({'follow_up_sentence': action} if action else {}),
         'instruction': (
             '独立写这一场业务交接。用18至26轮短发言，写实际工作中发生的情况、处理人试过什么、'
             '同事提出什么疑问、最终处理和待办。开头在交代承办对象和业务关联键的同一轮，'
             '也说出一项真实遇到的具体情况，使对象和情况在交接中有依据。'
             '由参会者按工作过程叙述，不要写成方便第三方核对的对照表或两道筛选条件。'
             '不要让人一开口就总结哪个对象该改或照旧；按正常工作过程，让决定在讨论以后出现。'
             '保留给出的来件号和决定，只允许给出这一项批准或维持原值。'
             '含来件号和决定的发言省略对象编号，但请交代经手人具体做了哪一步，'
             '用结果或实际动作承接前面讨论过的事情，避免只写「回执到了」而丢失联系。'
             '普通归档动作不足以说明是哪次处理。交代经手人对什么材料做了什么，及当时实际看到的细节。'
             '不要为了证明归属特意加上唯一标签、重复关键词、日期、金额或一个直接点明谁获批的解释。'
             '其他细节由你自行选择，不能另立影响台账的规则或金额。' + dialogue_hint +
             '回复 {"turns":[{"speaker":"岗位","text":"发言"}]}。'
         )}, directory / 'dialogue', effort, reuse)
    turns = draft['turns']
    require(isinstance(turns, list) and 18 <= len(turns) <= 26 and all(
        isinstance(turn['speaker'], str) and turn['speaker'].strip()
        and isinstance(turn['text'], str) and 1 <= len(turn['text']) <= 280
        and len(turn['text'].splitlines()) == 1 for turn in turns), 'Invalid independent meeting transcript')
    require(any(packet['ticket'] in turn['text'] and decision in turn['text'] for turn in turns),
            'Independent meeting transcript omitted its ticket or fixed decision')
    if action:
        require(sum(turn['text'].endswith(action) for turn in turns) == 1,
                'Independent meeting transcript changed its assigned follow-up')
    save_json(directory / 'transcript.json', turns)
    summary = call_stage(
        'Summarize only this workplace handover. Return JSON only.',
        {'transcript': [{'line': i, **turn} for i, turn in enumerate(turns, 1)], 'decision_sentence': decision,
         'owner_prefix': owner_prefix,
         **({'follow_up_sentence': action} if action else {}),
         'instruction': (
            '像做交接记录一样，从这场会整理9至12条简明纪要，覆盖概述、问题、决定和待办。'
            '每条写原文支持的内容，可用自己的话，不要补写没说过的情况。'
            '在概述或问题里保留一条交代对象编号、关联键及实际遭遇的记录，标为 owner。'
            '该条 text 必须逐字以 owner_prefix 开头，后面接从发言提炼的现场情况。'
            '标记一条有工作经过的记录为 bridge，保留为什么这些事属于同一工作过程的依据，'
            '不可改写为「所以这张来件属于某对象」，不要主动补齐可直接配对的词。'
            '包含来件编号和最终决定的记录标为 ticket，保留来件处理过程和金额，不带对象编号或关联键。'
            'ticket 的 text 必须用原文里的 decision_sentence 一字不差地结尾，末尾不要再附其他话或引号。'
            '不要把处理过程压成泛称「收到回执」。'
            '其余标为 context，不重复任何编号，也不要丢掉工作经过和待办。前三种各一条。'
            '给每条标上直接支持它的1至4条原始发言行号。' + summary_hint +
            '回复 {"records":[{"section":"概述","kind":"owner","lines":[1],"text":"一条纪要"}]}。'
        )}, directory / 'minutes', effort, reuse)
    records = validate_minutes(turns, summary['records'], packet, graph['entities'], decision, directory.name,
                               abstract=True)
    owner_record, = (record for record in records if record['kind'] == 'owner')
    require(owner_record['text'].startswith(owner_prefix), 'Independent summary changed the owner or link label')
    if action:
        actions = [record for record in records if record['text'].endswith(action)]
        require(len(actions) == 1 and actions[0]['section'] == '待办' and actions[0]['kind'] == 'context'
                and any(turns[line - 1]['text'].endswith(action) for line in actions[0]['source_lines']),
                'Independent summary lost its follow-up or source')
        actions[0]['follow_up'] = follow_up
    save_json(directory / 'validation.json', {'accepted': True, 'records': records})
    return records
