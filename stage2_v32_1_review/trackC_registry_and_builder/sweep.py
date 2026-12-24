#!/usr/bin/env python3
"""Cached multi-target sweep over the authorized frozen development workbooks."""
from __future__ import annotations
import sys, os, fcntl, time, json, hashlib, csv, collections, tempfile, re
from pathlib import Path

sys.dont_write_bytecode = True
OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
FROZEN = ROOT / "v31_3_frozen_dev24"
DEV = ROOT / "v31_unknown_builder_upgraded" / "private"
JUDGE = ROOT / "v32_wave1" / "taskB_builder_ablation"
sys.path.insert(0, str(FROZEN))
sys.path.insert(0, str(JUDGE))
import auto_discover as ad
import build_astar as astar
import evaluate_ablation_v32 as judge

SEEDS = list(range(1001, 1011))
BUDGETS = [1, 2, 4, 8, 16]
EXPECTED = {
    "dev_01": "cb8d8fd54fbe4e1d7458a00eadae1ec3c15ff1ba5780ae66baf14ceebc9dec9c",
    "dev_02": "5785cbd6e717dbce293f28187aebb1356888155b5f247e551a1dd44c646fb75e",
    "dev_03": "a95460b7d77cce4743be2edea2aa18caf95300cb13919ea051d279a9b9843a53",
    "dev_04": "3db99a81e9a733139e1f84349e83a2e85b0dbd4b718b8a46a68ed759d3d4376d",
}


def sha(b):
    return hashlib.sha256(b).hexdigest()


from auto_discover import *
import locklo, copy, functools

BATCH = judge.batch
events = []


def batch(files):
    start = time.monotonic()
    wait = locklo.wait
    data, log = BATCH(files)
    events.append(
        dict(
            files=len(files),
            seconds=time.monotonic() - start,
            wait=locklo.wait - wait,
            errors=log["errors"],
        )
    )
    if log["exit"] or len(data) != len(files):
        raise RuntimeError(log)
    return data, log


judge.batch = batch


class CachedEngine:
    def __init__(self):
        self.cache = {}

    def run(self, bs, fresh=False):
        todo = {sha(b): b for b in bs if fresh or sha(b) not in self.cache}
        if todo:
            d, l = batch(todo)
            if l["errors"]:
                raise ValueError(str(l["errors"])[:250])
            self.cache.update(d)
        return [self.cache[sha(b)] for b in bs]


def static(w, h, base, drift):
    r = {"drift": drift}
    g = Graph(w)
    scope = audit(read(h), base)
    r.update(scope)
    if scope["h_preexisting_violations"]:
        return (
            g,
            scope,
            [],
            {"preexisting violation": len(scope["h_preexisting_violations"])},
        )

    reject = dict(g.bad)
    pool = []
    for k in g.nodes:
        try:
            m = g.candidate(k, base)
            if not interior(m, scope):
                raise ValueError("not a homogeneous interior target")
            if any(
                re.search(
                    r"/\$?"
                    + cell(w, k).column_letter
                    + r"\$?"
                    + str(cell(w, k).row)
                    + r"\b",
                    cell(w, t).value,
                )
                for t in g.rev[k]
                if not cell(w, t).value.startswith(
                    "=IF(" + cell(w, k).coordinate + "=0,"
                )
            ):
                raise ValueError("blank denominator")
            m["closure"] = g.closure(m["scope"] + m["downstream"])
            m["core"] = sorted(set(g.closure(m["scope"]) + m["downstream"]))
            if set(m["core"]) & r["drift"].keys():
                raise ValueError("core drift")
            assign(g, m, base)
            pool.append(m)
        except Exception as ex:
            reject[k] = str(ex)

    return g, scope, pool, collections.Counter(reject.values())


def generate(m, g, h, base, e, scope):
    k = m["target"]
    ref = [base] + e.run([patch(h, p) for p in m["probes"]])
    for p, u in zip(m["probes"], ref[1:]):
        if not close(g.solve(k, p, {}), u[k]) or close(base[k], u[k]):
            raise ValueError("inactive/mismatch")
    if not any(
        not close(base.get(t), u.get(t)) for t in m["downstream"] for u in ref[1:]
    ):
        raise ValueError("inactive downstream")
    m["stage"]="build_B"
    states = build(h, m, ref, e)
    m["stage"]="rebuild_Astar"
    info, star = rebuild(g, m, ref, e)
    assert m["audit"] == scope
    info.update(star[0]["audit"])

    return states, star[1]


def save_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2))


DEV=OUT/'private'/'canonical'
EXPECTED={k:v['canonical_sanitized_sha256'] for k,v in json.loads((OUT/'canonical_dev4_manifest.json').read_text()).items()}
SEEDS+= [731,732,733]
def run():
    lo = judge.version()
    for book, expected in EXPECTED.items():
        folder = OUT / "private" / "cache" / book
        folder.mkdir(parents=True, exist_ok=True)
        raw = (DEV / (book + ".xlsx")).read_bytes()
        assert sha(raw) == expected
        start = time.monotonic()
        events.clear()
        e = CachedEngine()
        w = read(raw)
        h = patch(raw, {}, True)
        v = e.run([raw])[0]
        assert v == e.run([raw], True)[0]
        base = e.run([h])[0]
        drift = {k: 1 for k in base.keys() | v.keys() if base.get(k) != v.get(k)}
        g, scope, pool, reject = static(w, h, base, drift)
        print(book, len(pool), reject, flush=True)
        orders = {}
        for seed in SEEDS:
            seq = list(range(len(pool)))
            random.Random(seed).shuffle(seq)
            seq.sort(
                key=lambda i: (
                    pool[i]["kind"] != "sum",
                    len(pool[i].get("excluded", [])),
                    len(pool[i]["closure"]),
                )
            )
            orders[seed] = seq
        save_json(
            folder / "pool.json",
            dict(
                lo=lo,
                source=expected,
                orders=orders,targets=[m["target"] for m in pool],
                reject=reject,
                events=events,
                seconds=time.monotonic() - start,
            ),
        )

        @functools.lru_cache(None)
        def depth(k):
            if k not in g.nodes and k not in g.extra:
                return 0
            deps = g.extra[k] if k in g.extra else g.nodes[k][1]
            return 1 + max((depth(x) for row in deps for x in row), default=0)

        for i in dict.fromkeys(i for seq in orders.values() for i in seq):
            m = copy.deepcopy(pool[i])
            k = m["target"]
            path = folder / str(i)
            path.mkdir(exist_ok=True)
            if (path/"result.json").exists(): continue
            events.clear()
            start = time.monotonic()
            rec = dict(
                book=book,
                index=i,
                target=k,
                operator=m["operator"], template=m["kind"], scope=m["scope"],probes=m["probes"],fault=m["fault"],
                depth=depth(k),
                formula=cell(w, k).value,
                events=events,
                valid=False,
                joint=False,
                reason="",
                u_sha256="",
            )
            try:
                states, star = generate(m, g, h, base, e, scope)
            except ValueError as ex:
                rec.update(reason=str(ex),stage=m.get("stage","probe"))
            else:
                for prefix, group in [("", states), ("A", star)]:
                    for tag, (blob, _) in group.items():
                        (path / (prefix + tag + ".xlsx")).write_bytes(blob)
                rec["builder_batches"] = len(events)
                score = judge.score(path)
                if "RuntimeError" in score.get(
                    "error", ""
                ) or "TimeoutExpired" in score.get("error", ""):
                    raise RuntimeError(score)
                rec.update(
                    score=score,stage="" if score["joint"] else "judge",
                    valid=score["valid"],
                    joint=score["joint"],
                    reason=(
                        "" if score["joint"] else score.get("error", "judge rejection")
                    ),
                    u_sha256=sha(states["U"][0]),
                )
            rec.update(seconds=time.monotonic() - start)
            save_json(path / "result.json", rec)
            print(
                book,
                i,
                k,
                rec["valid"],
                rec["joint"],
                rec["reason"],
                round(rec["seconds"], 2),
                flush=True,
            )


if __name__ == "__main__":
    run()
