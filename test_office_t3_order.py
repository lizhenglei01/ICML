"""Adversarial checks for the two orderings. No historical answers are inputs."""
import pytest

from office_t3_order_review import clarify, OLD, NEW
from office_t3_public_audit import decide


def pick(claims, pre, later=False):
    return decide(claims, later, count=2, cap=8, screen_first=pre)


@pytest.fixture
def claims():
    return [dict(id="senior",active=True,time=10,power=4,hours=3,minimum=3),
            dict(id="recent",active=True,time=12,power=2,hours=8,minimum=1)]


def test_order_changes_scope_even_without_cap_conflict(claims):
    assert pick(claims,False)["reason"]=="minimum"
    assert pick(claims,True)["publish"]
    assert pick(list(reversed(claims)),False)==pick(claims,False)


def test_no_fallback_after_hours_exceeded(claims):
    claims[0].update(hours=9,minimum=1)
    for pre in (True,False):
        assert pick(claims,pre)["reason"]=="hours"


def test_authorized_lane_and_inclusive_boundaries(claims):
    claims[1]["minimum"]=2
    for pre in (True,False):
        row=pick(claims,pre,True)
        assert row["publish"] and row["hours"]==8 and row["claim"]=="recent"


def test_revocation_and_no_candidate(claims):
    claims[1]["active"]=False
    assert not pick(claims,False)["publish"]
    assert pick(claims,True)["reason"]=="no_candidate"


def test_v2_only_one_clause_and_no_answer_key():
    original="先文。"+OLD.format(cap=8)+"后文。"
    new=clarify(original,8)
    assert new=="先文。"+NEW.format(cap=8)+"后文。"
    assert "不得按最低复核数或工时上限预筛" in new and "不得改用其他签批" in new
    with pytest.raises(ValueError):
        clarify(new,8)
    with pytest.raises(ValueError):
        clarify(original+original,8)
