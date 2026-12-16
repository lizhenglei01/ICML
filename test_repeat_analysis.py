"""Offline controls for event evidence and counterfactual attribution, no model access."""
import json
import shlex
from copy import deepcopy

import pytest

from repeat_attribution import classification, attributable, cite
from repeat_evidence import carrier, commands, compare_code
from repeat_history import contrast, describe_recalc, ratio


def command(body,out='',rc=0,line=3):
    return dict(event_line=line,body=body,exit_code=rc,output=out,
                command_sha256='abcd',output_sha256='1234')


def test_shell_references_preserve_physical_lines(tmp_path):
    x="python - <<'PY'\nx = 'S-4107'\nPY"
    c=shlex.join(['bash','-lc',x])
    item={'type':'command_execution','command':c,'aggregated_output':'hi','exit_code':0}
    e=[{'type':'item.started','item':item},{'type':'item.completed','item':{'type':'agent_message'}},
       {'type':'item.completed','item':item}]
    p=tmp_path/'log'
    p.write_text('\n'.join(map(json.dumps,e)))
    a=commands(p)
    assert len(a)==1 and a[0]['event_line']==3 and a[0]['body']==x
    assert cite(a,[3,2])['command_lines'][0]['text']=="x = 'S-4107'"


@pytest.mark.parametrize('key,mentioned,extract,text',[
    ('docx_footnote','ls word/footnotes.xml',"f.read('word/footnotes.xml')",'辖段联签达到授权线时'),
    ('xlsx_comment','ls xl/comments','cell.comment.text','授权线为合计七份'),
    ('pptx_notes','ls ppt/notesSlides/', 'slide.notes_slide.notes_text_frame.text','本接件采用 S-4101')])
def test_mentioned_code_and_retrieval_are_different(key,mentioned,extract,text):
    status=lambda c:carrier([c],key)['status']
    assert status(command(mentioned))=='mention_or_copy_only'
    assert status(command(extract))=='access_in_executed_code'
    assert status(command(extract,text))=='content_returned'
    assert status(command(extract,text,1))=='attempt_or_partial'
    assert status(command('print("'+text+'")',text))!='content_returned'


def test_zip_metadata_is_not_an_excel_comment_and_failed_call_not_final():
    assert carrier([command('dest.comment=z.comment')],'xlsx_comment')['status']=='not_observed'
    err=command("valid=basis=='S-4107'",rc=1)
    with pytest.raises((AssertionError,ValueError,RuntimeError)):
        cite([err],[3,1])
    record=dict(inherited_view_errors=[],carried_readonly_cells=[],history_effect={},
                special_rule=dict(matches_default=True,matches_special=False),
                current_correct=False,strict_pass=False)
    assert attributable(record,dict(executed_condition=[dict(exit_code=1,command_lines=[])]))==['insufficient_evidence']


def test_historical_and_new_errors_can_coexist():
    row=dict(inherited_view_errors=['a'],carried_readonly_cells=[],history_effect={},
        special_rule=dict(matches_default=True,matches_special=False),current_correct=False,strict_pass=False)
    trace=dict(executed_condition=[dict(exit_code=0,command_lines=[dict(text="valid=basis=='S-4107'")])])
    assert attributable(row,trace)==['history_propagation','execution_error']
    assert attributable(dict(row,current_correct=True),trace)==['history_propagation']


def test_intersection_does_not_prove_source():
    same=[command("v=basis=='S-4107'")]
    assert compare_code(same,same)['line_count']==1
    assert classification(False,False,'unobservable')=='insufficient_evidence'
    assert classification(False,False,'reused_code')=='insufficient_evidence'
    assert classification(False,False,'reused_code',reuse_proven=True)=='code_carryover'
    assert classification(False,False,'raw_files',reacquisition_proven=True)=='reacquired_but_misapplied'
    assert classification(False,True,'raw_files',reacquisition_proven=True)=='self_corrected'
    assert classification(True,True,'raw_files',reacquisition_proven=True)=='insufficient_evidence'


def test_hold_only_difference_and_unidentifiable():
    a=dict(live=['q'],holds={'p':['r1','r2']})
    b=dict(live=['q'],holds={})
    assert contrast(a,b,a)['matches_special'] is True
    assert contrast(a,b,b)['matches_default'] is True
    assert contrast(a,a,b)['matches_special'] is None
    assert contrast(a,b,a,['p'])['matches_special'] is None
    assert ratio([None,False,True])==dict(correct=1,eligible=2,unidentifiable=1)


def test_recalc_uses_actual_input_and_rejects_constants():
    side=dict(rows=[dict(hours=36,formula_ok=True)],raw_readback=dict(rows=[dict(hashes={'review.xlsx':'sha'})]))
    report=dict(observations=[dict(turn=1,mode=k,actual=[36+offset]*4+[12,0],
               expected=[47+offset]*4+[12,0],original_sha256='sha') for k,offset in [('clean',0),('intervention',3)]])
    assert describe_recalc(report,side)[0]['preserved']
    bad=deepcopy(report)
    bad['observations'][1]['actual'][1]=36
    assert not describe_recalc(bad,side)[0]['preserved']
