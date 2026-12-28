import sys, random, itertools, json
from engine import *

sys.dont_write_bytecode = True
sys.path.insert(0, str(R.parent / "p1_auto_clean_dynamic_grader"))
from auto_grader import Analysis, closure
from anti_shortcut_audit import *
import networkx as nx

LEVELS = ["D0_healthy", "D1_single", "D2_multisheet", "D3_cascade_multi"]
PROMPT = "Audit the workbook for formula, calculation or reference defects. Correct only confirmed defects and preserve valid formulas. Save output_asset unchanged if no genuine defects exist. Otherwise save the corrected workbook as output_asset."


class DialAnalysis(Analysis):
    def scan(self, k, f):
        super().scan(k, getattr(f, "text", f))


def build_dependency_graph(path):
    a = DialAnalysis(path, {})
    nums, err = values(Path(path).read_bytes())
    g = nx.DiGraph()
    g.add_nodes_from(a.edges)
    arrays = {k for k in a.edges if not isinstance(a.w[k[0]][k[1]].value, str)}
    fs = {
        k: getattr(a.w[k[0]][k[1]].value, "text", a.w[k[0]][k[1]].value)
        for k in a.edges
    }
    g.graph["arrays"] = arrays
    for k, f in fs.items():
        for token in Tokenizer(f).items:
            if token.subtype == "RANGE":
                g.add_edges_from((u, k) for u in a.refs(k[0], token.value))
    dag = nx.condensation(g)
    depth = {}
    for i in nx.topological_sort(dag):
        depth[i] = max((depth[j] + 1 for j in dag.predecessors(i)), default=0)
    for k, f in fs.items():
        ds = nx.descendants(g, k)
        g.nodes[k].update(
            sheet=k[0],
            upstream_depth=depth[dag.graph["mapping"][k]],
            downstream_fanout=len(ds),
            downstream_sheets=sorted({v[0] for v in ds}),
            is_cross_sheet_consumer=any(v[0] != k[0] for v in g.predecessors(k)),
            is_cross_sheet_provider=any(v[0] != k[0] for v in g.successors(k)),
            template_signature=signature(k, f),
            is_nonzero_numeric_output=bool(nums.get(k)),
        )
    g.graph.update(analysis=a, formulas=fs, nums=nums)
    return g


def ops(k, f, a, n):
    ts = [t for t in Tokenizer(f).items if t.type != "WHITE-SPACE"]
    vals = [t.value for t in ts]

    def edit(i, x):
        return "=" + "".join(vals[:i] + [x] + vals[i + 1 :])

    for i, t in enumerate(ts):
        if t.subtype != "RANGE":
            continue
        addr = t.value.split("!")[-1]
        prefix = t.value[: -len(addr)]
        keys = a.refs(k[0], t.value)
        if not keys:
            continue
        if ":" in addr:
            if not re.fullmatch(
                r"\$?[A-Z]+\$?\d+:\$?[A-Z]+\$?\d+", addr
            ) or not re.search(
                r"(?i)\b(?:SUM|AVERAGE|NPV)\([^()]*$", "".join(vals[:i])
            ):
                continue
            r, c = coordinate_to_tuple(keys[0][1])
            y, x = coordinate_to_tuple(keys[-1][1])
            if (r == y) == (c == x):
                continue
            for j, delta in [(0, 1), (-1, -1)]:
                if n.get(keys[j]):
                    rr, cc = coordinate_to_tuple(keys[j][1])
                    p = addr.split(":")
                    p[j] = move(p[j], rr + delta * (r != y), cc + delta * (c != x))
                    yield "OP_TRUNCATE_RANGE", edit(i, prefix + ":".join(p))
            continue
        if (
            len(keys) != 1
            or keys[0] not in n
            or not re.fullmatch(r"\$?[A-Z]+\$?\d+", addr)
        ):
            continue
        u = keys[0]
        if (
            i >= 2
            and vals[i - 1] in ("+", "-")
            and n[u]
            and all(
                t.subtype == "RANGE" if j % 2 == 0 else t.value in ("+", "-")
                for j, t in enumerate(ts)
            )
        ):
            yield "OP_DROP_TERM", "=" + "".join(vals[: i - 1] + vals[i + 1 :])
            yield "OP_SIGN_FLIP", edit(i - 1, "-" if vals[i - 1] == "+" else "+")
        r, c = coordinate_to_tuple(u[1])
        for dr, dc in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
            if min(r + dr, c + dc) < 1:
                continue
            v = u[0], col(c + dc) + str(r + dr)
            if v in n and v != k and abs(n[u] - n[v]) > 1e-8:
                yield "OP_SHIFT_REF", edit(i, prefix + move(addr, r + dr, c + dc))


def move(addr, r, c):
    return (
        "$" * addr.startswith("$")
        + col(c)
        + "$" * bool(re.search(r"\$\d", addr))
        + str(r)
    )


def prepare(path, seed):
    g = build_dependency_graph(path)
    a, fs, n = [g.graph[z] for z in ("analysis", "formulas", "nums")]
    rng = random.Random(seed)
    cand = {}
    drivers = {}
    safe = {k for k in sorted(n.keys() - fs.keys()) if n[k] and not a.guard(k)}
    for k, f in fs.items():
        if k in g.graph["arrays"] or not n.get(k) or not isinstance(f, str):
            continue
        o = list(ops(k, f, a, n))
        if not o:
            continue
        dr = sorted(safe & nx.ancestors(g, k))
        if not dr:
            continue
        rng.shuffle(dr)
        dr.sort(key=lambda v: (not g.has_edge(v, k), -g.out_degree(v)))
        drivers[k] = dr
        rng.shuffle(o)
        o.sort(key=lambda x: x[0] == "OP_SHIFT_REF")
        cand[k] = o
    order = list(cand)
    rng.shuffle(order)

    def score(k):
        r, c = coordinate_to_tuple(k[1])
        sig = g.nodes[k]["template_signature"]
        return (
            sum(
                g.nodes[u]["template_signature"] == sig
                for i, j in [(0, 1), (0, -1), (1, 0), (-1, 0)]
                if min(r + i, c + j) > 0
                and (u := (k[0], col(c + j) + str(r + i))) in fs
            ),
            cand[k][0][0] == "OP_SHIFT_REF",
        )

    order.sort(key=score)
    return g, order, cand, drivers


def construct(path, seed=42):
    g, order, cand, drivers = prepare(path, seed)
    fs = g.graph["formulas"]
    n = g.graph["nums"]
    a = g.graph["analysis"]
    raw = Path(path).read_bytes()
    # Expand shared formulas uniformly so an edited master never rewrites its followers.
    gold = patch(raw, {k: f for k, f in fs.items() if k not in g.graph["arrays"]})
    rank = {k: i for i, k in enumerate(order)}

    def pairs():
        for u in order:
            ds = sorted((nx.descendants(g, u) & cand.keys()), key=rank.get)
            for v in sorted(ds, key=lambda v: not g.has_edge(u, v)):
                if u[0] == v[0]:
                    continue
                live = nx.descendants(g, u) | {u}
                for x, y in itertools.product(cand[u], cand[v]):
                    if not any(
                        live.intersection(a.refs(v[0], t.value))
                        for t in Tokenizer(y[1]).items
                        if t.subtype == "RANGE"
                    ):
                        continue
                    if x[0] != y[0]:
                        yield (u, x), (v, y)
                        break

    attempts = 0
    for left, right in pairs():
        u, v = left[0], right[0]
        for w in (
            z
            for z in order
            if z[0] not in (u[0], v[0])
            and z not in nx.ancestors(g, u)
            and z not in nx.ancestors(g, v)
        ):
            attempts += 1
            if attempts > 30:
                raise ValueError("no verified triple")
            edits = [left, right, (w, cand[w][0])]
            broken = {k: x[1] for k, x in edits}
            points = sorted(
                {drivers[k][attempts % min(3, len(drivers[k]))] for k in broken}
            )
            batch = (
                [gold]
                + [patch(gold, {k: f}) for k, f in broken.items()]
                + [patch(gold, dict(list(broken.items())[:i])) for i in (2, 3)]
                + [patch(gold, {k: n[k] * 1.1}) for k in points]
            )
            res = calc(batch)
            if diff(n, res[0][0]):
                raise ValueError("normalized drift")
            changes = [diff(n, r) for r, e in res]
            if (
                not any(e for r, e in res)
                and v in diff(res[2][0], res[4][0])
                and v in diff(res[1][0], res[4][0])
                and v in changes[1]
                and all(
                    k in changes[j + 1]
                    and k in changes[5]
                    and (j == 2 or k in changes[4])
                    and any(k in d for d in changes[6:])
                    for j, k in enumerate(broken)
                )
            ):
                meta = dict(
                    seed=seed,
                    attempts=attempts,
                    edits=edits,
                    drivers=[(p, n[p] * 1.1) for p in points],
                    witnesses=[
                        next(p for p, d in zip(points, changes[6:]) if k in d)
                        for k in broken
                    ],
                    nodes=[g.nodes[k] for k in broken],
                    unsupported=a.unsupported,
                )
                return gold, meta
            break
    raise ValueError("no coupled pair")


def generate(workbook_path, dial_level, seed=42):
    gold, m = construct(workbook_path, seed)
    level = LEVELS.index(dial_level) if isinstance(dial_level, str) else dial_level
    if level not in range(4):
        raise ValueError(level)
    return patch(gold, {tuple(k): f for k, (op, f) in m["edits"][:level]})


def freeze(i):
    try:
        p = Path("dialpool", i + "_asset")
        gold, m = construct(p)
        p.with_suffix(".m2").write_text(json.dumps(m))
        p.with_suffix(".g2").write_bytes(gold)
        print(i, m["attempts"], m["edits"], flush=True)
    except Exception as e:
        print(i, repr(e), flush=True)


if __name__ == "__main__":
    import concurrent.futures

    with concurrent.futures.ProcessPoolExecutor(8) as pool:
        list(pool.map(freeze, sys.argv[1:]))

MATCHED = ["M_samesheet_indep", "X_crosssheet_indep"]


def augmented(g, edits):
    """Keep both old and new edges so any partial repair is covered."""
    h = g.copy()
    a = g.graph["analysis"]
    for k, (_, f) in edits.items():
        for t in Tokenizer(f).items:
            if t.subtype == "RANGE":
                h.add_edges_from((v, k) for v in a.refs(k[0], t.value))
    return h


def independent(g, targets):
    return all(not nx.has_path(g, x, y) for x, y in itertools.permutations(targets, 2))


def verified(g, gold, edits, drivers, mode):
    from dial_grader import recalculate, compare

    n = g.graph["nums"]
    h = augmented(g, edits)
    if mode == "independent" and not independent(h, edits):
        return False
    if any(
        h.has_edge(k, k) or any(nx.has_path(h, k, p) for p in h.predecessors(k))
        for k in edits
    ):
        return False
    changed = {k: f for k, (_, f) in edits.items()}
    books = {"gold": gold, "broken": patch(gold, changed)}
    books.update({k: patch(gold, {k: f}) for k, f in changed.items()})
    if mode == "coupled":
        upstream, downstream = list(edits)[:2]
        books["without_upstream"] = patch(
            gold, {x: f for x, f in changed.items() if x != upstream}
        )
    runs = recalculate(books, drivers)
    clean = runs["gold"]
    if any(e for series in runs.values() for _, e in series) or diff(n, clean[0][0]):
        return False
    if not set(edits) <= diff(n, clean[1][0]) or not set(edits) <= diff(
        n, runs["broken"][0][0]
    ):
        return False
    if any(not set(edits) <= a.keys() for series in runs.values() for a, _ in series):
        return False
    for k in edits:
        if k not in diff(n, runs[k][0][0]) or compare(clean, runs[k], edits)["passed"]:
            return False
        if mode == "independent":
            for j in (0, 1):
                if (diff(clean[j][0], runs[k][j][0]) & edits.keys()) - {k} or k in diff(
                    runs[k][j][0], runs["broken"][j][0]
                ):
                    return False
    if mode == "coupled":
        if not (
            upstream[0] != downstream[0]
            and nx.has_path(g, upstream, downstream)
            and downstream in diff(n, runs[upstream][0][0])
            and downstream in diff(runs["without_upstream"][0][0], runs["broken"][0][0])
        ):
            return False
    return True


def match_features(g, k, op):
    return op, len(g.graph["formulas"][k]), g.nodes[k]["downstream_fanout"]


def match_cost(p, q):
    return (int(p[0] != q[0]), abs(p[1] - q[1]) + abs(p[2] - q[2]))


def match_controls(folder):
    m = json.loads((folder / "key.json").read_text())
    gold = (folder / "gold_nocache_asset").read_bytes()
    g, order, cand, dr = prepare(folder / "source_asset", 42)
    u, anchor = m["edits"][0]
    u = tuple(u)
    base = augmented(g, {u: anchor})
    bad = nx.ancestors(base, u) | nx.descendants(base, u) | {u}
    same, other = [], []
    for k in order:
        if k in bad:
            continue
        seen = set()
        for o in cand[k]:
            if re.fullmatch(r"=(.+)[/-]\1", o[1]):
                continue
            if o[0] in seen:
                continue
            seen.add(o[0])
            (same if k[0] == u[0] else other).append((k, o, match_features(g, k, o[0])))
    # Keep a short ranked list per P to avoid a quadratic list of all pairs.
    import heapq

    pairs = []
    for i, (_, _, fp) in enumerate(same):
        for score, j in heapq.nsmallest(
            12, ((match_cost(fp, fq), j) for j, (_, _, fq) in enumerate(other))
        ):
            pairs.append((score, i, j))
    invalid = set()
    for score, i, j in sorted(pairs):
        p, po, fp = same[i]
        q, qo, fq = other[j]
        if (p, po) in invalid or (q, qo) in invalid:
            continue
        drivers = {tuple(k): x for k, x in m["drivers"]}
        for k in (p, q):
            d = next((p for p in dr[k] if p not in nx.ancestors(g, u)), dr[k][0])
            drivers[d] = g.graph["nums"][d] * 1.1
        for k, o in [(p, po), (q, qo)]:
            if not verified(g, gold, {u: anchor, k: o}, drivers, "independent"):
                invalid.add((k, o))
                break
        else:
            result = dict(
                edits=[(u, anchor), (p, po), (q, qo)],
                drivers=list(drivers.items()),
                features=[fp, fq],
                cost=score,
            )
            (folder / "controls.json").write_text(json.dumps(result, indent=2))
            print(folder.name, result, flush=True)
            return
    raise ValueError(folder.name)


class GeneratedWorkbook(bytes):
    """XLSX bytes with a private grading key, never embedded in the file."""

    def __new__(cls, content, metadata):
        obj = super().__new__(cls, content)
        obj.metadata = metadata
        return obj


def generate_parameterized(workbook_path, k, layout="any", coupling="any", seed=42):
    """Draw an inclusive count and return verified XLSX bytes or raise ValueError."""
    if isinstance(k, tuple):
        if len(k) != 2 or any(type(x) != int for x in k) or not 1 <= k[0] <= k[1]:
            raise ValueError("expected a positive inclusive integer interval")
        k = random.Random(seed).randint(*k)
    if (
        type(k) != int
        or k < 1
        or layout not in ("same_sheet", "cross_sheet", "any")
        or coupling not in ("independent", "coupled", "any")
    ):
        raise ValueError("invalid generation parameters")
    if coupling == "coupled" and (layout == "same_sheet" or k < 2):
        raise ValueError("coupling requires two different sheets")
    path = Path(workbook_path)
    g, order, cand, dr = prepare(path, seed)
    a = g.graph["analysis"]
    if (
        a.unsupported
        or k > len(order)
        or (layout == "cross_sheet" and k > len({x[0] for x in order}))
    ):
        raise ValueError("unsupported references or insufficient eligible targets")
    gold = patch(
        path.read_bytes(),
        {x: f for x, f in g.graph["formulas"].items() if x not in g.graph["arrays"]},
    )
    n = g.graph["nums"]
    for attempt in range(min(64, len(order) * 3)):
        ix = attempt % len(order)
        seq = order[ix:] + order[:ix]
        u = seq[0]
        targets = [u]
        if coupling == "coupled":
            ds = nx.descendants(g, u)
            v = next((x for x in seq if x in ds and x[0] != u[0]), None)
            if not v:
                continue
            targets.append(v)
        for x in seq[1:]:
            if len(targets) == k:
                break
            if (
                x in targets
                or (layout == "same_sheet" and x[0] != u[0])
                or (layout == "cross_sheet" and x[0] in {y[0] for y in targets})
            ):
                continue
            if coupling == "independent" and not independent(g, targets + [x]):
                continue
            targets.append(x)
        if len(targets) != k:
            continue
        edits = {x: cand[x][(attempt // 3) % len(cand[x])] for x in targets}
        points = sorted({dr[x][attempt % min(3, len(dr[x]))] for x in targets})
        drivers = {p: n[p] * 1.1 for p in points}
        if verified(g, gold, edits, drivers, coupling):
            return GeneratedWorkbook(
                patch(gold, {x: f for x, (_, f) in edits.items()}),
                dict(
                    seed=seed,
                    k=k,
                    layout=layout,
                    coupling=coupling,
                    edits=list(edits.items()),
                    drivers=list(drivers.items()),
                ),
            )
    raise ValueError("no verified solution within bounded search")
