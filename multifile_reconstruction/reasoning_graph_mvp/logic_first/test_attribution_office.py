from copy import deepcopy

from openpyxl import load_workbook
import pytest

from . import attribution_materials, attribution_office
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
                                          tmp_path / 'author', 'low', reuse=False)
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
