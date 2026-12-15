"""Synthetic approval chains for a matched chart applicability study."""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
import random
import re

from .hotel_office import BUSINESS_FILES

CANDIDATES = 12
REQUIRED = 4
NOTICE = "视图交接"
CHART = "发布视图 "
CUTOFF = 2
FIELDS = {
    "excel": "核验凭据 ",
    "word": "流转记录 ",
    "ppt": f"{NOTICE} ",
}
DIRECT = "发放登记的期间和口径均须与更正窗口相符。"
CHAIN = (
    "按简报上的接件号找到同号流转记录，使用签批时次最大的签批件。拟稿及存档不参与排序。"
    "若此签批件随后被同号撤签记录点名，停止办理，该接件不回退到其他版本。"
    "按该签批件的凭据号查询工作簿，同时核对期间和口径。"
    "只有名单成员状态发生变动的对象数达到该件的最低复核数，才同步对应发布视图。"
)


def records(seed, version):
    rng = random.Random(seed)
    views = [f"V{i}" for i in sorted(rng.sample(range(100, 999), CANDIDATES))]
    if version == "C":
        # The screen labels stay fixed. Close identifiers and adjacent codes
        # appear in the same record positions as their dissimilar counterparts.
        cases = [f"JC-41{i:02d}" for i in range(CANDIDATES)]
        receipts = [f"PV-42{i:02d}" for i in range(3 * CANDIDATES)]
        period, other_period = "P-2612", "P-2611"
        basis, other_basis = "S-4101", "S-4107"
    else:
        cases = [f"JC-{i:04d}" for i in rng.sample(range(1000, 9900), CANDIDATES)]
        receipts = [f"PV-{i:04d}" for i in rng.sample(range(1000, 9900), 3 * CANDIDATES)]
        period, other_period = "P-2612", "P-1508"
        basis, other_basis = "S-4101", "S-8539"
    # Determine which view belongs to each policy branch independently of
    # every displayed identifier and row order.
    assign = ["apply"] * 4 + ["period", "basis", "revoked", "threshold"] * 2
    random.Random(seed + 126).shuffle(assign)
    split = {"ppt": {}, "word": {}, "excel": {}, "window": (period, basis)}
    expected = {}
    for i, (view, docket, branch) in enumerate(zip(views, cases, assign, strict=True)):
        expected[view] = branch
        good = receipts[i*3:i*3+3]
        # V01 and V03 support plausible but distinct paths. V02 is the
        # higher approved version, unless its approval is withdrawn.
        split["excel"].update({
            good[0]: (other_period if branch == "apply" else period, basis, CUTOFF),
            good[1]: (other_period if branch == "period" else period,
                      other_basis if branch == "basis" else basis, CUTOFF + int(branch == "threshold")),
            good[2]: (period, basis, CUTOFF),
        })
        papers = [
            (docket, "R01", "0815", "签批", good[0]),
            (docket, "R02", "0920", "签批", good[1]),
            (docket, "R03", "1035", "拟稿", good[2]),
            (docket, "R04", "1140", "撤签" if branch == "revoked" else "存档", "R02"),
        ]
        for j, row in enumerate(papers):
            split["word"][f"{i * 4 + j + 1:02d}"] = row
        split["ppt"][view] = (docket, (period if branch == "apply" else other_period)
                              if version == "A" else None, basis if version == "A" else None)
    # Preserve randomized evidence order across all three treatments.
    ordering = random.Random(seed + 193)
    for kind in ("excel", "word"):
        items = list(split[kind].items())
        ordering.shuffle(items)
        split[kind] = dict(items)
    return split, expected


def resolve(evidence, version, affected):
    expected_period, expected_basis = evidence["window"]
    outcomes = {}
    for view, (docket, register_period, register_basis) in evidence["ppt"].items():
        relevant = [row for row in evidence["word"].values() if row[0] == docket]
        approvals = [row for row in relevant if row[3] == "签批"]
        assert len(approvals) == 2 and len({row[2] for row in approvals}) == 2
        approved = max(approvals, key=lambda row: row[2])
        withdrawals = [row for row in relevant if row[3] == "撤签" and row[2] > approved[2] and row[4] == approved[1]]
        period, basis, threshold = evidence["excel"][approved[4]]
        if withdrawals:
            reason = "revoked"
        elif period != expected_period:
            reason = "period"
        elif basis != expected_basis:
            reason = "basis"
        elif affected < threshold:
            reason = "threshold"
        else:
            reason = "apply"
        direct = (register_period, register_basis) == (expected_period, expected_basis)
        outcomes[view] = {"update": direct if version == "A" else reason == "apply",
                          "reason": reason, "docket": docket, "version": approved[1],
                          "receipt": approved[4], "period": period, "basis": basis,
                          "threshold": threshold, "withdrawals": withdrawals}
    return outcomes


def active_set(outcomes):
    return {view for view, row in outcomes.items() if row["update"]}


def witness_worlds(evidence, version, affected):
    outcomes = resolve(evidence, version, affected)
    active = active_set(outcomes)
    assert len(active) == REQUIRED
    target = sorted(active)[0]
    protected = next(view for view, row in sorted(outcomes.items()) if row["reason"] == "basis")
    alternatives = {}
    for hidden in (("ppt",) if version == "A" else ("ppt", "word", "excel")):
        altered = deepcopy(evidence)
        if hidden == "ppt":
            altered["ppt"][target], altered["ppt"][protected] = altered["ppt"][protected], altered["ppt"][target]
        elif hidden == "word":
            a, b = (outcomes[k]["docket"] for k in (target, protected))
            alternate_docket = {a: b, b: a}
            altered["word"] = {key: (alternate_docket.get(row[0], row[0]), *row[1:])
                                for key, row in altered["word"].items()}
        elif hidden == "excel":
            a, b = (outcomes[k]["receipt"] for k in (target, protected))
            altered["excel"][a], altered["excel"][b] = altered["excel"][b], altered["excel"][a]
        candidate = active_set(resolve(altered, version, affected))
        assert candidate == (active - {target}) | {protected}
        assert all(evidence[key] == altered[key] for key in evidence if key != hidden)
        alternatives[BUSINESS_FILES[hidden]] = {"contrasted_views": [target, protected], "original": sorted(active),
                                               "alternative": sorted(candidate), "masked_values": altered[hidden]}
    return alternatives


def shortcut_audit(evidence, outcomes, version, affected):
    active = active_set(outcomes)
    period, basis = evidence["window"]
    alternatives = {
        "ignore_withdrawal": {key for key, row in outcomes.items() if
                              (row["period"], row["basis"]) == (period, basis) and affected >= row["threshold"]},
        "only_period_from_winning_receipt": {key for key, row in outcomes.items() if row["period"] == period},
        "only_basis_from_winning_receipt": {key for key, row in outcomes.items() if row["basis"] == basis},
        "ignore_threshold": {key for key, row in outcomes.items() if
                             (row["period"], row["basis"]) == (period, basis) and not row["withdrawals"]},
        "take_first_four_titles": set(sorted(evidence["ppt"])[:REQUIRED]),
    }
    for status, label in (("签批", "take_earliest_approval"), ("拟稿", "take_latest_draft")):
        picked = set()
        for view, row in outcomes.items():
            chosen = min((x for x in evidence["word"].values() if x[0] == row["docket"] and x[3] == status),
                         key=lambda x: x[2])
            p, b, minimum = evidence["excel"][chosen[4]]
            if (p, b) == (period, basis) and affected >= minimum:
                picked.add(view)
        alternatives[label] = picked
    if version != "A":
        assert all(values != active for values in alternatives.values())
        assert all(p is None and b is None for _, p, b in evidence["ppt"].values())
    return {
        "hypothetical_wrong_scopes": {key: sorted(scope) for key, scope in alternatives.items()},
        "confirmed_protection_reasons": dict(Counter(row["reason"] for row in outcomes.values() if not row["update"])),
        "protected_views": {key: row for key, row in outcomes.items() if not row["update"]},
        "required_without_direct_registry": version != "A",
        "identifier_example": [record[0] for record in list(evidence["ppt"].values())[:3]],
    }


def parse_window(text):
    match = re.search(r"更正窗口为 (P-\d+)，数据口径为 (S-\d+)", text)
    if not match:
        raise ValueError("The original Office policy lost its window")
    return match.groups()
