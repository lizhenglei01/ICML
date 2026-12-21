"""Pre-injection comparison of evidence records. No task, raw magnitude or method features."""

from dataclasses import dataclass, asdict


@dataclass(frozen=True)
class Evidence:
    period: str = ""
    frequency: str = ""
    window: str = ""
    unit: str = ""
    denominator: str = ""
    metric: str = ""
    scope: str = ""
    basis: str = ""
    # Place only aligned flow inputs in upstream. Lagged inputs belong to window.
    upstream: tuple = ()
    source_period: str = ""
    source_metric: str = ""
    citations: tuple = ()


FIELDS = (
    "period",
    "frequency",
    "window",
    "unit",
    "denominator",
    "metric",
    "scope",
    "basis",
)


def gate(left, right, *, eligible=True, intent="matched"):
    if intent not in ("matched", "cross_period"):
        raise ValueError(intent)
    defects = []
    missing = []
    different = []
    for side, x in enumerate((left, right)):
        for key in FIELDS:
            if not getattr(x, key):
                missing.append([side, key])
        if not x.citations:
            missing.append([side, "citations"])
        if len(set(filter(None, x.upstream))) > 1:
            defects.append([side, "upstream_period"])
        if x.source_period and x.period and x.source_period != x.period:
            defects.append([side, "header_period"])
        if x.source_metric and x.metric and x.source_metric != x.metric:
            defects.append([side, "header_metric"])
    for key in FIELDS:
        a, b = getattr(left, key), getattr(right, key)
        if a and b and a != b:
            different.append(key)
    if not eligible:
        route = "technical_exclusion"
    elif defects:
        route = "source_quarantine"
    elif missing:
        route = "insufficient"
    elif different == ["period"]:
        route = "cross_period" if intent == "cross_period" else "cross_period_candidate"
    elif different:
        route = "other_mechanism"
    elif intent == "cross_period":
        route = "intent_mismatch"
    else:
        route = "matched"
    return dict(
        route=route,
        manual=route
        in (
            "source_quarantine",
            "insufficient",
            "cross_period_candidate",
            "other_mechanism",
        ),
        defects=defects,
        missing=missing,
        different=different,
        intent=intent,
    )
