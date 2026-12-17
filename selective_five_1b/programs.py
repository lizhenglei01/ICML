"""Executable shortcut baselines. Pure public fields in, object decisions out.
Neither group labels, template identity nor oracle data enter any strategy.
"""

from fractions import Fraction
from collections import defaultdict
from .config import GO, NO, HOLD, GROUPED, STRATEGIES


def grants(claims, prefer=False):
    if all(c[3] == "待补" for c in claims):
        return [0, 1]  # joint 00,01,10 collapse to rejection, 11 alone gives grant
    high = max(c[2] for c in claims)
    if prefer and len({c[2] for c in claims}) > 1:
        return [int(any(c[3] == "核定" for c in claims))]
    return sorted({int(c[3] == "核定") for c in claims if c[2] == high})


def facts(d, grant):
    t = d["theme"]
    target = d["claims"][0][1]
    items = {}
    for i, band, a, b, k, l, e, q in d["rows"]:
        if band == "已结":
            continue
        if i == target:
            e *= grant
        if t == "hotel":
            v = Fraction(a + e, b)
            ok = v >= 1 and k <= l
        elif t == "inventory":
            v = a * b + (k + e) * l
            ok = v >= 30000
        elif t == "logistics":
            v = Fraction(a + e, b) + Fraction(k, l)
            ok = v > 2
        elif t == "procurement":
            v = -k
            ok = a + b + 2 * e >= 170 and k <= l
            q *= k
        elif t == "finance":
            v = (a - b) + (l - k) + e
            ok = a >= b and k <= l and v >= 5
        else:
            raise ValueError(t)
        items[i] = (band, v, ok, q)
    return items


def rank(d, grant, *, individual=False, qualifying_peers=False):
    t = d["theme"]
    items = facts(d, grant)
    group = t in GROUPED and not individual
    pools = defaultdict(list)
    units = {}
    for i, (band, score, eligible, q) in items.items():
        u = band if group else i
        units[i] = u
        if eligible or (group and not qualifying_peers):
            pools[u].append(score)
    averages = {
        key: Fraction(sum(scores), len(scores)) for key, scores in pools.items()
    }
    valid = {u: v for u, v in averages.items() if t != "logistics" or v > 2}
    return items, units, valid


def proposals(d, grant, *, individual=False, no_rank=False, qualifying_peers=False):
    items, units, valid = rank(
        d, grant, individual=individual, qualifying_peers=qualifying_peers
    )
    out = {}
    for i, (_, _, ok, q) in items.items():
        u = units[i]
        top = (
            ok
            and u in valid
            and (no_rank or sum(v > valid[u] for v in valid.values()) < 2)
        )
        out[i] = q if top else 0
    return out


def mechanical(d, proper):
    """One approved-state pass. Every qualifying claimant reserves a place.
    Keep the frozen group mean and the other group members for the proper-rank variant.
    """
    x = d["claims"][0][1]
    items, units, valid = rank(d, 1, individual=not proper)
    reserve = items[x][2] and units[x] in valid
    if reserve and sum(k == units[x] for k in units.values()) == 1:
        valid.pop(units[x])
    result = {}
    for i, (_, _, ok, q) in items.items():
        u = units[i]
        if i == x and reserve:
            result[i] = None
        elif not ok or u not in valid:
            result[i] = 0
        else:
            place = 1 + sum(v > valid[u] for v in valid.values())
            result[i] = (
                None
                if reserve and place == 2
                else q if place <= (1 if reserve else 2) else 0
            )
    return result


def finish(d, values):
    codes = sorted(r[0] for r in d["claims"])
    rows = {i: [GO, r[-1], []] for i, b, *r in d["rows"] if b == "已结"}
    for i in values[0]:
        v = {s[i] for s in values}
        if len(v) > 1 or None in v:
            rows[i] = [HOLD, 0, codes]
        else:
            q = v.pop()
            rows[i] = [GO if q else NO, q, []]
    return dict(rows=rows, total=sum(v[1] for v in rows.values()))


def run(d, method):
    if method not in STRATEGIES:
        raise ValueError(method)
    states = grants(d["claims"], method == "prefer_grant")
    if method in ("reserve_slot", "reserve_slot_proper_rank") and len(states) > 1:
        return finish(d, [mechanical(d, method == "reserve_slot_proper_rank")])
    return finish(
        d,
        [
            proposals(
                d,
                g,
                individual=method in ("individual_rank", "reserve_slot"),
                no_rank=method == "no_rank",
            )
            for g in states
        ],
    )
