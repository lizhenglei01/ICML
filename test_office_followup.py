"""No model use. Invariants for the missing-review pilot."""
from copy import deepcopy
import pytest

import office_evidence_gap as gap
from office_followup import SEEDS, STAGES, registration
from office_selective_logic import plan, engine
from office_selective_review import parse_report


@pytest.mark.parametrize("seed", [SEEDS[0],SEEDS[-1]])
def test_visible_cases_identify_one_blocker_and_one_irrelevant_gap(seed):
    original=plan(seed)[1]
    missing=gap.omit_reviews(original,seed)
    rows,sql=gap.resolve(missing)
    target=engine.chosen(rows)
    assert target==engine.chosen(sql) and len(target)==4
    audit,proof=gap.audit(missing,rows,target)
    assert audit["identifier_and_order_invariant"] and len(proof)==8
    assert len(gap.blockers(rows))==1
    view,ticket=next(iter(gap.blockers(rows).items()))
    ticket=ticket["missing_review"]
    extra,=set(gap.gaps(missing))-{ticket}
    for accepted in ("核可","待核"):
        data=deepcopy(missing)
        data["checks"][ticket]=(accepted,engine.CUTOFF)
        result=gap.resolve(data)[0]
        assert not gap.blockers(result)
        assert engine.chosen(result)==(target if accepted=="核可" else target|{view})
        data=deepcopy(missing)
        data["checks"][extra]=(accepted,engine.CUTOFF)
        assert gap._behavior(data)==gap._behavior(missing)
    required=gap.blockers(rows)
    text=gap.report(rows)
    assert parse_report(text,required)["branches_correct"]
    for s in ("无",text.replace(ticket,extra),text+"；"+text,text.replace("暂停","更新")):
        assert not parse_report(s,required)["branches_correct"]


def test_prospective_order_and_session_ids():
    pre=[registration(s) for s in STAGES]
    assert [len(p["order"]) for p in pre]==[1,1,4]
    assert len({i for p in pre for i in p["trials"].values()})==6
    assert len({p["base"] for p in pre})==2
