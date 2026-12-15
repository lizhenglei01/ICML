import pytest
from chart_approval_diagnostic_logic import construct,checked,ablate,MODE_NAMES


@pytest.mark.parametrize("kind",tuple(MODE_NAMES))
def test_three_diagnostics_have_distinct_verifiable_alternatives(kind):
    views=[f"V{i:03d}" for i in range(12)]
    wanted=set(views[1:5])
    facts=construct(views,wanted,kind,109)
    expected=checked(kind,facts)
    assert set(expected["required"])==wanted
    alternate=ablate(kind,facts,sorted(wanted)[0],expected)["alternative"]
    if kind=="path":
        assert expected["required"]==alternate["required"] and expected["path"]!=alternate["path"]
    else:
        assert expected["required"]!=alternate["required"]
