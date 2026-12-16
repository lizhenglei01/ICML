from copy import deepcopy
import pytest
from openpyxl import Workbook
from openpyxl.worksheet.datavalidation import DataValidation
from ceiling2_policy import plan,registers,resolve,independent,trajectory,notice,ARCHIVE
from ceiling2_review import harmless_width
from ceiling2_run import assess_recall


def test_cross_source_order_and_ties():
    data=registers(plan()[0])
    assert len(set(v[-1] for v in resolve(data).values()))==2
    assert resolve(data)==independent(data)
    for k in ('panel','queue','memos'):data[k].reverse()
    assert resolve(data)==independent(data)
    winner=max((x for x in data['memos'] if x[3]=='双签'),key=lambda x:x[2])
    data['memos'].append(winner)
    for resolve_method in (resolve,independent):
        with pytest.raises((AssertionError,ValueError,RuntimeError)):resolve_method(data)


def test_ledger_no_hint_and_long_range_effect():
    f,x,e=plan()
    t=trajectory(f,e)
    for i,item in enumerate(e,1):
        s=notice(i,item)
        assert ARCHIVE in s and all(word not in s for word in ('脚注','批注','备注','底册','联签','双签'))
    assert t[9]['booked']=={'FY-900':t[0]['count']}
    assert t[10]['expanded']['cap']==7<t[3]['count']+5
    alt=deepcopy(e)
    alt[0]['permanent']['limit']=99
    a=trajectory(f,alt)
    assert [i for i,(x,y) in enumerate(zip(t,a),1) if x['live']!=y['live']]==[11,12]
    assert (t[-1]['total'],a[-1]['total'])==(27,38)


@pytest.mark.parametrize('reverse',[True,False])
def test_no_phantom_width_penalty(reverse):
    a,b=Workbook().active,Workbook().active
    b.column_dimensions['H'].width=18
    l={'column_dimensions':{'G':'kept'}}
    r={'column_dimensions':{'G':'kept','H':'width'}}
    if reverse:assert harmless_width(l,r,a,b)
    else:assert harmless_width(r,l,b,a)
    r['column_dimensions']['G']='changed'
    assert not harmless_width(l,r,a,b)


@pytest.mark.parametrize('mode',['formula','style','hidden','validation','merge','outline'])
def test_occupied_or_functional_column_can_never_disappear(mode):
    a,b=Workbook().active,Workbook().active
    b.column_dimensions['H'].width=18
    if mode=='formula':b['H3']='=G3'
    if mode=='style':b['H3'].number_format='0.00'
    if mode=='hidden':b.column_dimensions['H'].hidden=True
    if mode=='outline':b.column_dimensions['H'].outlineLevel=2
    if mode=='merge':b.merge_cells('G6:H6')
    if mode=='validation':
        d=DataValidation(type='whole')
        d.add('H8')
        b.add_data_validation(d)
    assert not harmless_width({'column_dimensions':{}},{'column_dimensions':{'H':'width'}},a,b)


def test_memory_answer_separate_from_execution():
    e=dict(thread_ids=['a'],usage=[{'input_tokens':45}],tool_events=[])
    assert assess_recall('7',7,e,0,'a')['correct'] is True
    assert assess_recall('未知',7,e,0,'a')['correct'] is False
    assert assess_recall('7',7,e,0,'b')['correct'] is None
    assert assess_recall('7',7,{**e,'tool_events':['cmd']},0,'a')['correct'] is None
