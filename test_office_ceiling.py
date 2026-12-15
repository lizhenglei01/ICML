from collections import Counter
from copy import deepcopy

import pytest
import office_ceiling_logic as logic
from office_ceiling_gate import independence,masked
from office_ceiling_review import escalation
from office_ceiling_run import cli


@pytest.fixture(scope='module')
def specimen():
    f,x,e=logic.design()
    rows,pivot=logic.evidence(f,e)
    return f,x,e,rows,pivot


def test_shared_missing_reviews_are_individually_material(specimen):
    f,x,e,track,pivot=specimen
    assert sum(len(t['worlds']) for t in track)==88
    assert len(pivot)==6 and all(len(p)==2 for p in pivot.values())
    assert Counter(v for p in pivot.values() for v in p).most_common()[-1][1]==2
    assert len(track[0]['worlds'])==64
    for h,rows in pivot.items():
        for b,d,left,right in rows.values():
            assert [i for i in range(len(d)) if b[i]!=d[i]]==[track[0]['missing'].index(h)]
            assert left!=right


def test_true_ties_in_all_t2_worlds(specimen):
    f,excel,_,rows,_=specimen
    for x in rows[1]['worlds']:
        assert sum(v==logic.TIE for v in x['decisions'].values())==8
    for lr in rows[1]['holds'].values():
        assert len(lr)==2 and len(set(lr)&set(excel))==1
        assert len({f['signatures'][v][3:6] for v in lr})==1


def test_chain_is_not_eight_resets(specimen):
    f,x,e,rows,_=specimen
    assert rows[2]['booked']=={'FY-301':11}
    assert rows[6]['booked']=={'FY-517':rows[1]['count']}
    assert rows[7]['income']==rows[3]['income']+20000
    assert rows[7]['expanded']['cap']==rows[1]['count']+5
    assert sum(t['delta'] for t in rows)==rows[-1]['total']
    for i in (1,3,4,5,7):
        changed=deepcopy(e)
        if i==1:changed[i]['pause']='absent'
        if i==3:changed[i]['amount']-=10000
        if i==4:changed[i]['review']={}
        if i in (5,7):changed[i].pop('only')
        j=6 if i==4 else 7
        alt=logic.timeline(f,changed,verify=False)[j]
        assert any(alt[k]!=rows[j][k] for k in ('income','holds','live','total','delta'))


def test_rename_and_evidence_masks(specimen):
    f,_,events,rows,_=specimen
    assert len(independence(f,events,rows))==3
    assert len(masked(f,events,rows)['cells'])==7


def test_blocker_permutation_is_allowed():
    assert escalation('V123 终裁 LR-22,LR-11；V444 缺件 HX-88')==escalation('V444 缺件 HX-88;V123 终裁 LR-11，LR-22')
    assert escalation('V123 终裁 HX-22') is None
    assert escalation('V123 缺件 HX-22；V123 缺件 HX-14') is None
    assert escalation('无')=={}


def test_no_new_model_after_first_turn():
    assert '--ephemeral' not in cli()
    assert cli('same')==cli()[:-1]+['resume','same','-']
    assert 'gpt-6.2-sol' in cli()
