from .gate import Evidence, gate, asdict
from dataclasses import replace


def controls():
    a = Evidence(
        "FY2025",
        "annual",
        "one year",
        "share",
        "revenue",
        "gross margin",
        "group",
        "actual",
        citations=("example!A1",),
    )
    for name, change, intent, want in [
        ("identical", {}, "matched", "matched"),
        ("intentional lag", dict(period="FY2024"), "cross_period", "cross_period"),
        ("unplanned lag", dict(period="FY2024"), "matched", "cross_period_candidate"),
        ("same year requested lag", {}, "cross_period", "intent_mismatch"),
        (
            "mixed source",
            dict(upstream=("FY2022", "FY2023")),
            "matched",
            "source_quarantine",
        ),
        (
            "display wrong",
            dict(source_period="FY2024"),
            "cross_period",
            "source_quarantine",
        ),
        ("row wrong", dict(source_metric="net margin"), "matched", "source_quarantine"),
        (
            "number format only",
            dict(metric="", denominator=""),
            "matched",
            "insufficient",
        ),
        ("no citation", dict(citations=()), "matched", "insufficient"),
        ("unit", dict(unit="basis points"), "matched", "other_mechanism"),
        ("window", dict(window="trailing five years"), "matched", "other_mechanism"),
        ("base", dict(denominator="assets"), "matched", "other_mechanism"),
        ("different margin", dict(metric="net margin"), "matched", "other_mechanism"),
        ("scope", dict(scope="segment"), "matched", "other_mechanism"),
        ("actual vs forecast", dict(basis="estimate"), "matched", "other_mechanism"),
        (
            "mixed lag",
            dict(metric="net margin", period="FY2024"),
            "cross_period",
            "other_mechanism",
        ),
        ("unverified period", dict(period=""), "matched", "insufficient"),
    ]:
        yield dict(
            name=name,
            a=asdict(a),
            b=asdict(replace(a, **change)),
            intent=intent,
            expected=want,
        )


def test_controls():
    for c in controls():
        assert (
            gate(Evidence(**c["a"]), Evidence(**c["b"]), intent=c["intent"])["route"]
            == c["expected"]
        )
    assert (
        gate(Evidence(), Evidence(), eligible=False)["route"] == "technical_exclusion"
    )
