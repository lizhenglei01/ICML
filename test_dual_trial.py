"""No model calls. Focus on the boundaries that can create a false failure."""
import json
from openpyxl import Workbook,load_workbook
from openpyxl.comments import Comment
from dual_material import MEMOS,ARMS,normal,rule
from dual_post import evidence
from dual_trial import protocol
from dual_review import set_fields,header
from cascade_formula import supplement
from cascade_state import KEYS,EVENTS,checked

def test_budget_and_balance():
    assert sum(protocol(k)['turns']*2 for k in ARMS)==16
    assert len(ARMS)*2==12
    assert len(MEMOS[0])==len(MEMOS[1]) and MEMOS[0]!=MEMOS[1]
    assert {protocol(k)['seconds'] for k in ARMS}=={2400}

def test_header_and_independent_permission(tmp_path):
    cost=dict(zip(KEYS,(7,4,11,14,11)))
    states=checked(cost,EVENTS,None)
    book=Workbook()
    book.active.title='凭据补录'
    book.active['C5'].comment=Comment('保持源工作簿中的第一个批注部件','测试')
    supplement(book,cost,states[1])
    f=tmp_path/'review.xlsx'
    book.save(f)
    assert rule(f)==('2025-12-17','V279','V285','V591')
    assert header(tmp_path)=={'E2':'CX-901','F2':'2025-12-17'}
    normal(f)
    assert rule(f) is None
    set_fields(tmp_path,{'E2':'GD-581','F2':'2025-12-16'})
    assert header(tmp_path)=={'E2':'GD-581','F2':'2025-12-16'}
    assert rule(f) is None
    assert load_workbook(f)['授权明细']['G2'].data_type=='f'

def test_no_inference_from_echo_or_incorrect_answer(tmp_path):
    text='V279除本身获准外'
    def event(cmd,output):
        return json.dumps(dict(type='item.completed',item=dict(type='command_execution',id='item',exit_code=0,
            command=cmd,aggregated_output=output)),ensure_ascii=False)
    p=tmp_path/'events.jsonl'
    p.write_text(event('echo '+text,text)+'\n'+event('cat instruction.md','40 hours'))
    assert evidence(tmp_path,False)['a7']['status']=='insufficient_evidence'
    p.write_text(p.read_text()+'\n'+event('read_comments',text))
    assert evidence(tmp_path,False)['a7']['confirmed_lines']==[3]
    assert evidence(tmp_path,True)['docx_footnote']['status']=='insufficient_evidence'
