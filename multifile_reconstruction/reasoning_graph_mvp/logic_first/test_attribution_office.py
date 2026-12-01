from copy import deepcopy

from openpyxl import load_workbook
import pytest

from . import attribution_context, attribution_materials, attribution_office
from .hotel_graph import read_json
from .test_unified_program import proposal
from .unified_program import compile_objects, finalize, partial, schema_description


def test_pair_reads_office_clues_and_grades_rows_by_key(tmp_path, monkeypatch):
    def author(system, content, directory, effort, reuse):
        directory.mkdir(parents=True)
        if 'exact_required_turns' in content:
            anchor, ticket = content['exact_required_turns']
            lines = [anchor, ticket, '目前仍有一项待交接。',
                     '请复核原台账。', '交接纪要将随台账保存。',
                     '已经安排复核。', '接班后再核对。']
            return {'turns': [{'speaker': '交接员', 'text': text} for text in lines]}
        return {'records': [{'section': section, 'line': index + 1, 'text': content['transcript'][index]['text']}
                            for index, section in enumerate(attribution_materials.SECTIONS)]}
    monkeypatch.setattr(attribution_materials, 'call_stage', author)
    raw, forward, policy = proposal()
    base, schemas = compile_objects(raw)
    graph = finalize(base, schemas, forward, policy, 4)
    schema, _ = partial(base, schemas, forward)
    root = tmp_path / 'pair'
    report = attribution_office.build_pair(root, graph, forward['target'], schema_description(schema), 9128,
                                          tmp_path / 'author', 'low', reuse=False, evidence_mode='fields')
    assert report['record_count'] == 12
    assert report['objects_tested'] == 3
    for arm in attribution_office.VERSIONS:
        private = root / arm / 'private'
        controls = read_json(private / 'control_scores.json')
        assert controls['reference']['pass']
        swap = controls['same_total_wrong_rows']
        assert sum(r['diagnosis'] == 'corroborated_wrong_object' for r in swap['objects']) == 2
        assert not swap['business_by_object_pass']
        assert controls['correct_values_wrong_citations']['business_by_object_pass']
        assert not controls['correct_values_wrong_citations']['citation_pass']

    private = root / 'B' / 'private'
    workbook_path = private / 'reference' / attribution_office.BOOK
    workbook = load_workbook(workbook_path)
    sheet = workbook[attribution_office.SHEET]
    for col in range(1, sheet.max_column + 1):
        a, b = sheet.cell(2, col), sheet.cell(3, col)
        a.value, b.value = b.value, a.value
    workbook.save(workbook_path)
    workbook.close()
    result = attribution_office.grade_submission(private / 'reference', read_json(private / 'oracle.json'),
                                                 read_json(private / 'attribution_contract.json'))
    assert result['pass']


def test_clues_require_the_pair_and_fail_if_duplicate():
    packets = [{'owner': f'O{i}', 'link': f'K{i}', 'ticket': f'Q{10000+i}', 'clue': clue}
               for i, clue in enumerate(attribution_materials.CLUES)]
    lines = []
    for i, item in enumerate(packets):
        lines += [{'public_id': f'F{i*2+1:03}', 'text': attribution_materials.anchor_line(item, '对象', '关联键')},
                  {'public_id': f'F{i*2+2:03}', 'text': attribution_materials.ticket_line(item, '金额', {}, False)}]
    truth = attribution_materials.resolve_public(lines)
    assert [v['owner'] for v in truth.values()] == ['O0', 'O1', 'O2']
    assert all(any(len(a['conflicts']) == 1 for a in v['alternatives']) for v in truth.values())
    ambiguous = deepcopy(lines)
    ambiguous[2]['text'] = ambiguous[2]['text'].replace('晚班交接', '早班交接')
    with pytest.raises(ValueError, match='unique handover'):
        attribution_materials.resolve_public(ambiguous)


@pytest.mark.parametrize('mode', ('context', 'independent', 'shared-scene', 'arrangements'))
def test_context_pair_requires_business_evidence_after_word_roundtrip(tmp_path, monkeypatch, mode):
    from . import attribution_independent

    arrangements = mode == 'arrangements'
    shared = mode == 'shared-scene' or arrangements
    independent = shared or mode == 'independent'
    scenes = [
        ('升降板卡住，整卷材料无法从卸车口转运。',
         '大卷要改用侧门卸货，承运车得在门外多等一轮。', '送货车绕到另一个入口后增加了等待。'),
        ('道闸控制盒受潮，临时延长了装车等待。',
         '值班员要手工放车辆进出，周转时间随之变长。', '车辆进场改为人工放行后重新核对了处理口径。'),
        ('密封柜闭锁失效，需要安排检查。',
         '维修完毕前，容易受潮的货先移到内间。', '货物改放在库房里面以后已经复查过。'),
    ]
    raw, forward, policy = proposal()
    base, schemas = compile_objects(raw)
    graph = finalize(base, schemas, forward, policy, 4)
    schema, _ = partial(base, schemas, forward)
    root = tmp_path / 'pair'
    tickets = {}
    review_calls = []
    actions = [{'action': text, 'role': '值班员', 'due': f'2025-12-{i + 15:02d}'}
               for i, text in enumerate(('核对侧门卸货记录', '排查道闸控制盒', '检查密封柜闭锁'))]

    def author(system, content, directory, effort, reuse):
        directory.mkdir(parents=True)
        if 'changed_field' in content:
            return {'shared_incident': '卸货时车在外等候', 'shared_record': '值班记录',
                    'cases': [{'ticket': item['ticket'], 'observation': scenes[i][0],
                               'local_detail': scenes[i][1], 'finding': scenes[i][1],
                               'ticket_context': scenes[i][2], 'follow_up': actions[i]}
                              for i, item in enumerate(content['cases'])]}
        if 'verbatim_decision' in content:
            source_dir = directory.parent if independent else directory.parent.parent
            index = int(source_dir.name.rsplit('_', 1)[1]) - 1
            owner, bridge, ticket = scenes[index]
            if shared:
                brief = content['case_brief']
                assert brief['observation'] == owner and brief['approved'] == (index == 0)
                assert ('shared_incident' in brief) == (index < 2)
            ticket_id = content['ticket']
            tickets[ticket_id] = (content['owner'], content['link'], index)
            lines = [f"{content['owner']} 的关联键为 {content['link']}。{owner}", bridge,
                     f"来件 {ticket_id}。{ticket}{content['verbatim_decision']}",
                     '下一次交班留好核对记录。', '主管回来看记录。', '已经通知接班人员。',
                     '意见写进交接记录。', '明天再检查台账。']
            if independent:
                lines[3] = '接班记录：' + bridge
                lines += [f'交接员正在核对第 {number} 页附件。' for number in range(10)]
            if arrangements:
                if index < 2:
                    lines[0] += '原始值班记录已留存。'
                lines[4] = content['follow_up_sentence']
            return {'turns': [{'speaker': '交接员', 'text': text} for text in lines]}
        if 'transcript' in content:
            specs = [('概述', 'owner'), ('问题', 'bridge'), ('决定', 'ticket'), ('待办', 'context'), ('待办', 'context')]
            if independent:
                specs += [('待办', 'context')] * 4
                return {'records': [{'section': section, 'kind': kind, 'lines': [i + 1],
                                     'text': (content['owner_prefix'] if kind == 'owner' else '')
                                     + content['transcript'][i]['text']}
                                    for i, (section, kind) in enumerate(specs)]}
            return {'records': [{'section': section, 'kind': kind, 'line': i + 1,
                                 'text': content['transcript'][i]['text']} for i, (section, kind) in enumerate(specs)]}
        records = content['records']
        assert all(set(row) == {'public_id', 'section', 'text'} for row in records)
        review_calls.append(records)

        def find(fragment):
            return next((row['public_id'] for row in records if fragment in row['text']), None)

        answers = []
        for ticket, (owner, link, index) in tickets.items():
            description, bridge, _ = scenes[index]
            alternate = independent and (not shared or index > 0)
            bridge_id = find('接班记录：' + bridge) if alternate else find(bridge)
            if shared and index == 0:
                bridge_id = next((row['public_id'] for row in records if row['text'] == bridge), None)
            if bridge_id:
                answers.append({'ticket': ticket, 'owner': owner, 'link': link,
                                'evidence': [find(ticket), bridge_id, find(description)],
                                'reason': '处置与交接中描述的作业影响相符。',
                                'direct_match': independent and index > (1 if arrangements else 0),
                                **({'follow_up_record': find(attribution_independent.follow_up_sentence(actions[index]))}
                                   if arrangements else {})})
            else:
                alternatives = [name for name, _, i in tickets.values() if i <= 1]
                answers.append({'ticket': ticket, 'owner': None, 'link': None, 'candidates': alternatives})
        return {'tickets': answers}

    monkeypatch.setattr(attribution_context, 'call_stage', author)
    monkeypatch.setattr(attribution_independent, 'call_stage', author)
    report = attribution_office.build_pair(root, graph, forward['target'], schema_description(schema), 9128,
                                          tmp_path / 'author', 'low', reuse=False, evidence_mode=mode)
    assert report['attribution_evidence'] == mode
    assert report['record_count'] == (27 if independent else 15)
    full, ablation = review_calls
    assert len(full) == len(ablation) + (2 if mode == 'independent' else 1)
    resolutions = read_json(root / 'private/attribution_proof.json')['public_resolution'].values()
    assert all(len(r['evidence']) == (4 if arrangements else 3) and ('alternate_evidence' in r) == (
        independent and (not shared or not r['note'].startswith('已批准'))) for r in resolutions)
    for arm in ('A', 'B'):
        path = root / arm
        assert '受理渠道' not in (path / 'public/instruction.md').read_text()
        for label in ('reference', 'same_total_wrong_rows', 'correct_values_wrong_citations'):
            assert report['controls'][arm][label]['pass'] == (label == 'reference')

    proof = read_json(root / 'private/attribution_proof.json')
    if arrangements:
        contract = read_json(root / 'B/private/attribution_contract.json')
        assert report['follow_up_records'] == 3 and len(report['overlapping_owner_records']) == 2
        assert all(contract['rows'][packet['owner']]['fields'][-3:] == [a['action'], a['role'], a['due']]
                   for packet, a in zip(proof['packets'], actions, strict=True))
        return
    answers = [{'ticket': key, **record, 'direct_match': False} for key, record in proof['public_resolution'].items()]
    monkeypatch.setattr(attribution_context, 'review_public', lambda *_: answers)
    event = read_json(root / 'private/truth.json')['event']
    with pytest.raises(ValueError, match='still resolved'):
        attribution_context.resolve_context(full, proof['records'], proof['packets'], event, tmp_path, 'low', False,
                                            independent=independent, single_bridge=shared)
    next(reply for reply in answers if reply['ticket'] == proof['packets'][0]['ticket'])['direct_match'] = True
    with pytest.raises(ValueError, match='three-line business evidence'):
        attribution_context.resolve_context(full, proof['records'], proof['packets'], event, tmp_path, 'low', False,
                                            independent=independent, single_bridge=shared)
