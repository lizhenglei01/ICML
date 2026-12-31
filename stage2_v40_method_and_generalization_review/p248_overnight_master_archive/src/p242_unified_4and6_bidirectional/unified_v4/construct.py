"""Isolate P230/P238 modules from the incompatible P239 audit module."""

import sys
from pathlib import Path

A = next(Path(__file__).resolve().parents[2].glob("p240*/v11_4_auto"))
sys.path.insert(0, str(A))
from grade_dynamic import books, verify, leak
from engine import *
import ordinary
from engine import copyable
from openpyxl.formula.translate import Translator


def fallback(c, w, F, grid, clean, boxes, dep):
    options = sorted(
        ordinary.pool(w, F, grid, collections.Counter()),
        key=lambda z: (z[0], len(F[z[1]]), a.addr(z[1]), z[2]),
    )
    parents = collections.defaultdict(list)
    for p, children in dep.items():
        for k in children:
            parents[k].append(p)
    for grouped, (_, k, f, op) in [
        (g, o) for g in [False, True] for o in options[:100]
    ]:
        try:
            targets = [k]
            if grouped:
                targets = [
                    j
                    for j, g in F.items()
                    if isinstance(g, str) and copyable(k, F[k], j, g)
                ]
                if len(targets) < 2 or len(targets) > 64:
                    continue
            faults = {
                j: Translator(f, origin=pos(k)[1]).translate_formula(pos(j)[1])
                for j in targets
            }
            if any(F[j] == faults[j] for j in targets):
                continue
            gold = clean_cache(clean)
            bad = a.patch(gold, faults)
            leak(w, bad, {j: F[j] for j in targets})
            b = c.grid(bad, boxes)
            if not num(b.get(k)) or close(grid[k], b[k]):
                continue
            seen = set()
            q = collections.deque([k])
            while q and len(seen) < 500:
                d = q.popleft()
                if d in seen:
                    continue
                seen.add(d)
                if d in F:
                    q.extend(parents[d])
                    continue
                s, p = pos(d)
                cell = w[s][p]
                x = cell.value
                if (
                    not num(x)
                    or x in (-1, 0, 1)
                    or cell.is_date
                    or 1900 <= x <= 2100
                    or w[s].sheet_state != "visible"
                ):
                    continue
                vals = [x]
                integer = x == int(x) and abs(x) >= 2 and "%" not in cell.number_format
                for scale in (1.05, 0.95, 1.1, 0.9, 1.15, 0.85):
                    y = round(x * scale) if integer else round(x * scale, 10)
                    if y in vals or ("%" in cell.number_format and abs(y) > 1):
                        continue
                    try:
                        h = c.grid(a.patch(gold, {d: y}), boxes)
                    except ValueError:
                        continue
                    if num(h.get(k)) and not close(h[k], grid[k]):
                        vals.append(y)
                    if len(vals) == 4:
                        break
                if len(vals) >= 3:
                    return [(gold, bad)], dict(
                        driver=d, points=vals, op=op, grouped=grouped
                    )
        except (AssertionError, ValueError, KeyError, TypeError):
            continue
    raise ValueError("N/A: no leak-checked responsive ordinary candidate")


def peer_probes(dd, dep, driver, targets):
    """Move homologous drivers using only the engine's own admitted options."""
    import re

    def column(k):
        return re.sub(r"[0-9]+$", "", k)

    peers = [
        p
        for p in dd
        if p["key"] != driver
        and column(p["key"]) == column(driver)
        and set(dep.get(p["key"], ())).intersection(targets)
        and len(p["options"]) >= 2
    ]
    if not peers:
        return []
    return [{p["key"]: p["options"][i] for p in peers} for i in [0, 1]]


def construct(path, out):
    raw = path.read_bytes()
    clean = clean_local(raw)
    w = a.book(clean)
    a.notes(w)
    a.attach(w, clean)
    boxes = a.dims(w)
    F = a.extract(w)
    assert (
        not w._external_links
        and F == a.extract(a.book(raw))
        and sum(r * c for r, c in boxes.values()) <= 1800000
    )
    dd, counts, dep, ts, refs = discover(w, F)
    log = dict(
        source=a.sha(raw),
        new_calls=0,
        engine="v11.4",
        eligible=len(dd),
        reject=[],
        status="no_input" if not dd else "no_triplet",
    )
    pairs = None
    with Calc() as c:
        grid = c.grid(clean, boxes)
        if dd:
            for r in search(c, clean, boxes, F, dd, dep, ts, refs, grid, log):
                try:
                    pids = [c.pid]
                    ev = verify(c, clean, w, boxes, F, r, pids)
                    pairs = list(books(clean, r))[:3]
                    log.update(
                        status="PASS",
                        op=r["op"],
                        driver=r["driver"]["key"],
                        points=r["points"],
                        evidence=ev,
                    )
                    if r["op"] == "stale" and len(r["bad"]) > 1:
                        log["peer_probes"] = peer_probes(
                            dd, dep, log["driver"], r["bad"]
                        )
                    if r["op"] == "branch" and len(r["bad"]) > 1:
                        # Shift the whole ordered price ladder together, keeping cent precision.
                        from re import sub

                        d = log["driver"]
                        peers = [
                            p["key"]
                            for p in dd
                            if sub(r"\d+$", "", p["key"]) == sub(r"\d+$", "", d)
                            and set(dep.get(p["key"], ())).intersection(r["bad"])
                        ]
                        if len(peers) == len(r["bad"]) and all(
                            w[pos(k)[0]][pos(k)[1]].number_format.endswith("0.00")
                            for k in peers
                        ):
                            values = {k: w[pos(k)[0]][pos(k)[1]].value for k in peers}
                            if min(values.values()) > 0 and all(
                                x > 0 for x in r["points"]
                            ):
                                log["peer_probes"] = [
                                    {
                                        k: round(v * x / values[d], 2)
                                        for k, v in values.items()
                                    }
                                    for x in sorted(set(r["points"]) - {values[d]})[:2]
                                ]
                    break
                except Exception as exc:
                    log["reject"].append([type(exc).__name__, str(exc)[:150]])
                    if len(log["reject"]) >= 4:
                        break
        if not pairs:
            pairs, info = fallback(c, w, F, grid, clean, boxes, dep)
            log.update(info)
    for i, (g, b) in enumerate(pairs):
        for name, raw in [("gold", g), ("bad", b)]:
            (out / f"{i}_{name}.xlsx").write_bytes(clean_cache(raw))
    (out / "engine.json").write_text(json.dumps(log, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    construct(Path(sys.argv[1]), Path(sys.argv[2]))
