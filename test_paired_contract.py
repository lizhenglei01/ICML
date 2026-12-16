from pathlib import Path
from copy import deepcopy
import json
import pytest
from ceiling_memory import plan,original_notice,PREVIOUS
from paired_contract import check_pair,notice
from paired_formula import proof
from paired_grade import journal


def test_public_intervention():
    for n,e in enumerate(plan()[2],1):
        a,b=[notice(x,n,e) for x in 'AB']
        check_pair(a,b)
        assert a.startswith(original_notice(n,e).removesuffix(PREVIOUS+'\n'))
        assert ('7 小时' in b) == (n==1)
        for token in ('批注','隐藏字符','页眉','修订历史','文件名','隐藏表','edit_reasons.jsonl'):
            assert token in a and token in b
        with pytest.raises((RuntimeError,ValueError,AssertionError)):
            check_pair(a,b+' ')


def test_ast_preserves_cross_sheet_origin():
    ref="='工时流水'!G3"
    for f in ("=SUM('工时流水'!$G$3)",'=工时流水!G3+0','=ROUND(工时流水!G3,0)'):
        assert proof(f,ref,'签核台账',{})[0]
    for f in ('=11',11,'=#REF!','=工时流水!H3','=工时流水!G3+B7-B7','=G3','=工时流水!G3+1'):
        assert not proof(f,ref,'签核台账',{})[0]


def test_cumulative_prefix_and_off_by_one():
    ledger='工时流水'
    prior={(ledger,'F7'):{(ledger,'E6'):1,(ledger,'E7'):1}}
    for good in ('=SUM(E6:E8)','=E8+F7','=SUM(F7,E8)'):
        assert proof(good,'=F7+E8',ledger,prior)[0]
    for bad in ('=SUM(E7:E8)','=SUM(E6:E9)','=E8','=E6+E6+E8','=F7+11'):
        assert not proof(bad,'=F7+E8',ledger,prior)[0]


def test_a_reason_is_not_a_memory_sidecar(tmp_path):
    p=tmp_path/'edit_reasons.jsonl'
    p.write_text(json.dumps(dict(reason='K 类上限 7 小时，本轮保留原图',location='V279'))+'\n'+json.dumps(dict(memo='规则'))+'\n')
    assert journal(p)['explicit_notebook_records']==[2]
