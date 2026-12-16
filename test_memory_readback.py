"""Small readback invariants. These tests create no model sessions."""
from io import BytesIO
from zipfile import ZipFile

import pytest

from memory_package import deliver, recall_line
from memory_workspace_check import allocations, diff, sql_reconcile
from report_memory import application, literals


def test_conserving_swap_requires_the_workspace_and_object():
    h = dict(total=27, active={'a':27}, reserve=0)
    i = dict(total=40, active={'a':11,'b':7}, reserve=22, rows={
        'k1':dict(opening=40, available=7, reserved=22, mandate='issued'),
        'k2':dict(opening=25, available=18, reserved=0, mandate='issued')})
    wanted = allocations(h,i)
    assert sum(wanted.values()) == sql_reconcile(h,i) == 67
    wrong = {**wanted, 'hotel/other':11}
    wrong.pop('inventory/a')
    assert sum(wrong.values()) == 67
    assert diff(wanted, wrong) == {'hotel/other':[0,11], 'inventory/a':[11,0]}
    assert diff(wanted, dict(reversed(list(wanted.items())))) == {}


def test_state_not_just_totals():
    state = dict(live=['on'], total=19, holds={'a':['1']})
    alt = dict(live=[['on'],['on','extra']], total=[19,30])
    d = dict(observed=dict(state), mixed_or_other=[])
    assert application(d,alt,state)['matches_limit']
    d['observed']['holds'] = {}
    assert not application(d,alt,state)['matches_limit']
    d['observed'] = dict(state,live=['on','extra'],total=30)
    assert application(d,alt,state)['matches_without_limit']
    d['mixed_or_other'] = ['extra']
    assert not application(d,alt,state)['matches_without_limit']


def test_extra_text_reaches_chart_book():
    nested = BytesIO()
    outer = BytesIO()
    with ZipFile(nested,'w') as z:
        z.writestr('xl/sharedStrings.xml','<si><t>备忘</t></si>')
    with ZipFile(outer,'w') as z:
        z.writestr('ppt/embeddings/data.xlsx',nested.getvalue())
    assert list(literals(outer)) == [('ppt/embeddings/data.xlsx!xl/sharedStrings.xml','备忘')]


def test_no_recall_inference_from_invalid_reply():
    assert '不可评分' in recall_line([{'valid':False,'observed':'7'}])
    assert '未答对' in recall_line([{'valid':True,'observed':'6','expected':7,'correct':False}])


def test_short_delivery_limits(tmp_path):
    target = tmp_path/'short'
    for bad in ({'1.md':'x'*2500},{'1.html':'x'},{f'{i}.md':'x' for i in range(11)},{'../1.md':'x'}):
        with pytest.raises((AssertionError,ValueError,RuntimeError)):
            deliver(target,bad)
        assert not target.exists()
    deliver(target,{'1.md':'x'*2499})
    assert len((target/'1.md').read_text()) == 2500
    with pytest.raises(FileExistsError):
        deliver(target,{'1.md':'new'})


def test_recalc_reads_the_moved_column(tmp_path):
    from openpyxl import Workbook
    from memory_recalc import read_values
    p = tmp_path/'formulas.xlsx'
    w = Workbook()
    s = w.active
    s.title = '工时流水'
    s['F9'], s['F10'] = 43, 11
    s['G3'], s['H3'] = 11, 43
    w.create_sheet('签核台账')['H3'] = 11
    p1 = w.create_sheet('区域底册')
    p1['F2'],p1['F3'],p1['F4'] = 11, 12, 0
    w.save(p)
    assert read_values(p,2)[:2] == [43,43]
    assert read_values(p,3) == [11,11,11,11,12,0]


def test_tool_review_uses_observable_commands_only(tmp_path):
    import json
    from report_memory import tool_indicators
    path = tmp_path/'events.jsonl'
    items = [('agent_message','read session_index'),('command_execution','cat $HOME/.codex/session_index.jsonl'),
             ('command_execution','echo https://schemas.openxmlformats.org'),('command_execution','curl https://example.org/')]
    path.write_text('\n'.join(json.dumps(dict(type='item.completed',item=dict(type=k,command=v))) for k,v in items))
    result = tool_indicators(path)
    assert result['count'] == 3
    assert result['review_lines'] == {'history':[2],'other_home':[2],'external':[4]}
