"""No model use. State transition and native shape controls for the engineering gate."""
from copy import deepcopy
from datetime import date
from openpyxl import Workbook,load_workbook
import pytest
from cascade_state import KEYS, A,B,C,PROTECTED,RESERVE,EVENTS,evaluate,independent,checked,policy_from
from cascade_formula import supplement,MASTER
from cascade_gate import mask

COST=dict(zip(KEYS,(7,4,11,14,11)))
POLICY=('2025-12-17',C,A,B)


@pytest.mark.parametrize('when,expected', [('2025-12-17',[47,29,29]),('2025-12-18',[47,40,29]),('2025-12-19',[47,40,40])])
def test_inclusive_cutoff(when,expected):
    states=checked(COST,EVENTS,(when,C,A,B))
    assert [s['total'] for s in states]==expected
    assert all(s['rights'][C] and s['live'][B] and s['live'][PROTECTED] and s['live'][RESERVE] for s in states)
    assert states[-1]['rights'][A]==0


def test_restore_and_permutations():
    events=EVENTS+(('2025-12-19','AA-207',A,1),)
    states=checked(dict(reversed(list(COST.items()))),events,POLICY)
    assert states[-1]['total']==47 and states[-1]['live'][C]
    assert independent(COST,list(reversed(events)),POLICY)==states
    assert [s['total'] for s in checked(COST,EVENTS,None)]==[47,40,40]


def test_only_comment_changes(tmp_path):
    w=Workbook()
    supplement(w,COST,evaluate(COST,EVENTS,POLICY)[0])
    path=tmp_path/'check.xlsx'
    w.save(path)
    before=list(w[MASTER].values)
    w.close()
    assert policy_from(path)==POLICY
    mask(path)
    assert policy_from(path) is None
    saved=load_workbook(path)
    assert list(saved[MASTER].values)==before
    saved.close()
