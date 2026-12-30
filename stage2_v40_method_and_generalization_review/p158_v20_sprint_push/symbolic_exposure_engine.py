"""Numeric Excel trees. A proof is local to defined numeric arguments, never a claim about workbook-wide Excel semantics."""

from frozen import *
from openpyxl.formula.tokenizer import Tokenizer
from decimal import Decimal, ROUND_HALF_UP
import operator

OPS = {
    "+": operator.add,
    "-": operator.sub,
    "*": operator.mul,
    "/": operator.truediv,
    "^": operator.pow,
    ">": operator.gt,
    "<": operator.lt,
    ">=": operator.ge,
    "<=": operator.le,
    "=": operator.eq,
    "<>": operator.ne,
}
PREC = {k: 1 for k in OPS}
PREC.update({"+": 2, "-": 2, "*": 3, "/": 3, "^": 4})
ZERO = ("n", 0)
ONE = ("n", 1)


def parse(f, sn=""):
    tokens = [t for t in Tokenizer(f).items if t.type != "WHITE-SPACE"]
    j = 0

    def expr(p=0):
        nonlocal j
        t = tokens[j]
        j += 1
        a = t.value
        if t.type == "OPERATOR-PREFIX" and a in "+-":
            node = expr(5)
            if a == "-":
                node = ("neg", node)
        elif t.subtype == "OPEN":
            op = a[:-1].upper()
            if op not in ("", "ABS", "SUM", "MIN", "MAX", "IF", "ROUND", "AVERAGE"):
                raise ValueError("FUNCTION")
            args = [expr()]
            while tokens[j].value == ",":
                j += 1
                args.append(expr())
            if tokens[j].value != ")" or len(args) != {
                "": 1,
                "ABS": 1,
                "IF": 3,
                "ROUND": 2,
            }.get(op, len(args)):
                raise ValueError("ARITY")
            j += 1
            node = (op, *args) if op else args[0]
        elif t.subtype == "NUMBER":
            node = ("n", float(a))
        elif t.subtype == "RANGE":
            tab, _, addr = a.rpartition("!")
            tab = tab.strip("'").replace("''", "'") if tab else sn
            addr = addr.replace("$", "").upper()
            if (
                "[" in tab
                or ":" in tab
                or not re.fullmatch(r"[A-Z]{1,3}[1-9]\d*(?::[A-Z]{1,3}[1-9]\d*)?", addr)
            ):
                raise ValueError("REFERENCE")

            def ref(c):
                return ("r", (tab + "!" if tab else "") + c)

            if ":" in addr:
                (l, b), (h, d) = map(rc, addr.split(":"))
                if (abs(h - l) + 1) * (abs(d - b) + 1) > 100000:
                    raise ValueError("RANGE_LIMIT")
                node = (
                    "range",
                    *(
                        ref(col(y) + str(x))
                        for x in range(min(l, h), max(l, h) + 1)
                        for y in range(min(b, d), max(b, d) + 1)
                    ),
                )
            else:
                node = ref(addr)
        else:
            raise ValueError("NON_NUMERIC")
        while j < len(tokens) and PREC.get(tokens[j].value, -1) >= p:
            op = tokens[j].value
            j += 1
            node = (op, node, expr(PREC[op] + 1))
        return node

    root = expr()
    if j != len(tokens):
        raise ValueError("SYNTAX")

    def validate(node):
        if node[0] in ("n", "r"):
            return
        for a in node[1:]:
            if a[0] == "range" and node[0] not in ("SUM", "MIN", "MAX", "AVERAGE"):
                raise ValueError("RANGE_CONTEXT")
            validate(a)

    validate(root)
    return root


def leaves(n):
    if n[0] == "r":
        return {n[1]}
    if n[0] == "n":
        return set()
    return set().union(*(leaves(z) for z in n[1:]))


def flat(n):
    return [
        a for child in n[1:] for a in (child[1:] if child[0] == "range" else [child])
    ]


def value(n, x):
    op = n[0]
    if op == "r":
        v = x[n[1]]
        if not number(v):
            raise ValueError("UNKNOWN")
        return v
    if op == "n":
        return n[1]
    if op == "IF":
        return value(n[2] if value(n[1], x) else n[3], x)
    a = [value(z, x) for z in flat(n)]
    if op in OPS:
        return OPS[op](*a)
    if op == "neg":
        return -a[0]
    if op == "not":
        return not a[0]
    if op == "ABS":
        return abs(a[0])
    if op == "ROUND":
        return float(
            Decimal(str(a[0])).quantize(
                Decimal(1).scaleb(-int(a[1])), rounding=ROUND_HALF_UP
            )
        )
    if op == "AVERAGE":
        return sum(a) / len(a)
    return {"SUM": sum, "MIN": min, "MAX": max}[op](a)


def derive(F, G, domain=None):
    """domain.sheet resolves unqualified addresses. Atom values are evaluated separately on each LO point."""
    sn = (domain or {}).get("sheet", "")
    try:
        f, g = parse(F, sn), parse(G, sn)
    except Exception as err:
        return dict(
            proof="UNSUPPORTED",
            failure=(
                str(err)
                if str(err)
                in (
                    "ARITY",
                    "FUNCTION",
                    "NON_NUMERIC",
                    "REFERENCE",
                    "RANGE_CONTEXT",
                    "RANGE_LIMIT",
                )
                else "PARSE"
            ),
            atoms=[],
            path=[],
        )
    atoms = []
    proof = "EXACT_DERIVED"
    path = []
    fixed = None

    def add(tag, pred, loc):
        nonlocal fixed
        if not leaves(pred):
            if not value(pred, {}):
                fixed = False
            return
        if not any(q["test"] == pred for q in atoms):
            atoms.append(dict(reason=tag, test=pred, path=list(loc)))

    def walk(a, b, loc):
        nonlocal path, proof, fixed
        path = loc
        op = a[0]
        A = a[1:]
        B = b[1:]

        def put(tag, *args):
            add(tag, tuple(args), loc)

        def local(x, y=ZERO):
            put("LOCAL_EQUAL", "<>", x, y)

        if a == b or (op == b[0] and op in ("+", "*") and A == B[::-1]):
            fixed = False
            return
        if op == "SUM" and b in flat(a):
            left = flat(a)
            left.remove(b)
            if left:
                local(("SUM", *left))
            else:
                fixed = False
            return
        if op == b[0] and op in ("SUM", "AVERAGE"):
            l, r = map(flat, (a, b))
            L = collections.Counter(l)
            R = collections.Counter(r)
            u = list((L - R).elements())
            v = list((R - L).elements())
            if not u and not v:
                fixed = False
                return
            if op == "SUM":
                local(("SUM", *u) if u else ZERO, ("SUM", *v) if v else ZERO)
                return
            if len(l) == len(r):
                local(("SUM", *u), ("SUM", *v))
                return
            if len(u) + len(v) == 1:
                local((u or v)[0], b if u else a)
                return
        if op == b[0] and op not in ("n", "r", "range") and len(A) == len(B):
            diff = [i for i, z in enumerate(A) if z != B[i]]
            if len(diff) == 1:
                i = diff[0]
                u, v = A[i], B[i]
                rest = A[:i] + A[i + 1 :]
                if "range" in (u[0], v[0]):
                    proof = "RECALC_ONLY"
                    return
                if op == "IF" and i:
                    put("UNREACHED", *(A[0] if i == 1 else ("not", A[0])))
                elif op == "IF":
                    put("BRANCH_EQUAL", "<>", A[1], A[2])
                elif op == "*" or (op == "/" and i):
                    put("ZERO_MULTIPLIER", "<>", rest[0], ZERO)
                elif op in ("MIN", "MAX") and rest:
                    put(
                        "CAP" if op == "MIN" else "FLOOR",
                        "<" if op == "MIN" else ">",
                        (op, u, v),
                        (op, *rest),
                    )
                elif op == "ABS":
                    put("ABS_MERGE", "<>", u, ("neg", v))
                elif op == "ROUND":
                    put("ROUND_TIE", "<>", a, b)
                    proof = "NECESSARY_ONLY"
                elif op not in ("+", "-", "/", "neg", "MIN", "MAX"):
                    if op in (">", "<", ">=", "<=", "=", "<>"):
                        local(a, b)
                        path = loc + [i]
                        return
                    proof = "RECALC_ONLY"
                    return
                walk(u, v, loc + [i])
                return
        if op == "IF" and b in A[1:]:
            put("UNREACHED", *(A[0] if b == A[2] else ("not", A[0])))
            local(A[1], A[2])
            return
        if op in ("MIN", "MAX") and b in A:
            rest = list(A)
            rest.remove(b)
            if not rest:
                fixed = False
                return
            put("LOCAL_EQUAL", ">" if op == "MIN" else "<", b, (op, *rest))
            return
        if op in ("+", "-", "*", "/") and (b == A[0] or op in ("+", "*") and b == A[1]):
            other = A[int(b == A[0])]
            if op in ("*", "/"):
                put("ZERO_MULTIPLIER", "<>", b, ZERO)
                local(other, ONE)
            else:
                local(other)
            return
        if {op, b[0]} == {"MIN", "MAX"} and A == B and len(A) == 2:
            local(*A)
            return
        if {op, b[0]} == {"+", "-"} and A == B:
            local(A[1])
            return
        if {op, b[0]} == {"*", "/"} and A == B:
            put("ZERO_MULTIPLIER", "<>", A[0], ZERO)
            local(("ABS", A[1]), ONE)
            return
        if {op, b[0]} in ({">=", ">"}, {"<=", "<"}) and A == B:
            put("LOCAL_EQUAL", "=", *A)
            return
        if op in ("r", "n") and b[0] in ("r", "n"):
            local(a, b)
            return
        proof = "RECALC_ONLY"

    try:
        walk(f, g, [])
    except (ArithmeticError, ValueError, TypeError, KeyError):
        proof = "RECALC_ONLY"
    if fixed is False:
        atoms = []
    if any(t in F + G for t in ("^", "ROUND(")) and proof == "EXACT_DERIVED":
        proof = "NECESSARY_ONLY"
    return dict(
        f=f,
        g=g,
        path=path,
        atoms=atoms,
        proof=proof,
        constant=fixed if atoms or proof == "RECALC_ONLY" else fixed is not False,
    )


def components(forms):
    groups = collections.defaultdict(set)
    for k, f in forms.items():
        groups[m1.canonical(k, f)].add(k)
    for todo in groups.values():
        while todo:
            q = [todo.pop()]
            block = []
            while q:
                k = q.pop()
                block.append(k)
                r, c = rc(coord(k))
                for y, z in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
                    if min(y, z) < 1:
                        continue
                    n = sheet(k) + "!" + col(z) + str(y)
                    if n in todo:
                        todo.remove(n)
                        q.append(n)
            yield sorted(block)


def rules(w):
    rows = collections.defaultdict(list)
    graph = collections.defaultdict(set)
    for k, a in w.c.items():
        if a.column <= 8 and a.data_type == "s" and isinstance(a.value, str):
            rows[sheet(k), a.row].append((a.column, a.value.lower().strip()))
    for k, f in w.forms.items():
        for j in vs.dep(k, f, w):
            graph[j].add(k)
    inv = {}
    for k in w.forms:
        a = w.c[k]
        sn = sheet(k)
        r = a.row

        def label(i):
            return max(
                ((j, v) for j, v in rows.get((sn, i), []) if j < a.column),
                default=(0, ""),
            )[1]

        s = label(r)
        text = re.sub(r"\s*\([^()]*\)\s*$", "", s).strip(" :")
        if re.fullmatch(
            "(?:balance sheet |bs |balancing )?check(?:s)?|balance sheet balance check|资产负债表平衡检查",
            text,
        ):
            inv[k] = "CHECK_ZERO"
        elif re.fullmatch(
            "(?:opening|beginning|closing|ending|total) debt(?: outstanding| balance)?|(?:revolver|loan|debt|term loan|principal) balance|outstanding principal",
            text,
        ):
            inv[k] = "DEBT_NONNEG"
        elif re.fullmatch(
            "(?:opening|beginning|closing|ending|bop|eop) balance|balance (?:bop|eop)",
            text,
        ) and re.search(
            "repayment|paydown|prepayment|mandatory amorti|debt sweep",
            " ".join(label(i) for i in range(r - 4, r + 5)),
        ):
            inv[k] = "DEBT_CONTEXT_NONNEG"
        elif re.fullmatch(
            "(?:total |net |ending |beginning )?(?:inventory|inventories|assets|pp&e|net fixed assets|cash taxes paid|cash taxes)",
            text,
        ):
            inv[k] = "STOCK_OR_TAX_NONNEG"
        elif (
            re.fullmatch(
                "(?:market share|ownership|ownership %|portfolio weight|allocation %|% of total)",
                text,
            )
            and "%" in a.number_format
        ):
            inv[k] = "SHARE_01"
    return graph, inv


def structure(w, F, G, ri):
    graph, inv = ri
    reach = set(F)
    q = list(F)
    while q:
        for v in graph.get(q.pop(), ()):
            if v not in reach:
                reach.add(v)
                q.append(v)
    ruleset = {k: inv[k] for k in sorted(reach & inv.keys())}
    cells = {k: derive(F[k], G[k], dict(sheet=sheet(k))) for k in F}
    proofs = ["EXACT_DERIVED", "NECESSARY_ONLY", "RECALC_ONLY", "UNSUPPORTED"]
    proof = max((v["proof"] for v in cells.values()), key=proofs.index)
    n = max(len(v["atoms"]) for v in cells.values())
    return (
        dict(
            proof=proof,
            structure=(
                "UNSUPPORTED" if proof in proofs[2:] else ("2+" if n >= 2 else str(n))
            ),
            max_atoms=n,
            components=len(list(components(F))),
            n_inv=len(ruleset),
        ),
        cells,
        ruleset,
    )


def static(job):
    t, rows = job
    w, items = restore(job)
    ri = rules(w)
    out = []
    for r, F, G in items:
        a, c, i = structure(w, F, G, ri)
        out.append([dict(r, **a), F, G, c, i])
    (W / (t[1] + ".static")).write_text(json.dumps(out))
    return [o[0] for o in out]


B = 15


def tuples(t):
    return tuple(map(tuples, t)) if isinstance(t, list) else t


class EvidenceTwin(Twin):
    def request(self, x):
        # Twin rejects unequal replies before returning the agreed value.
        a = super().request(x)
        self.checks = [digest(a), digest(a)]
        return a


def proposed(w, F, G, c, U, V, hiding):
    # Interleave one-edit predicates, then corners and joint escape from two tied gates.
    by = {}
    for z in c.values():
        for atom in z["atoms"]:
            p = tuples(atom["test"])
            by.setdefault((atom["reason"], tuple(atom["path"])), []).append(p)

    def probe(ps):
        for p in ps:
            keys = w.upstream(sorted(leaves(p)))
            for k in keys[:6]:
                b = w.bound(k)
                ties = (
                    [w.vals.get(l) for l in sorted(leaves(p) - {k})]
                    if k in leaves(p)
                    else []
                )
                if k in leaves(p) and p[0] in ("<>", "<", ">", "=", ">=", "<="):
                    try:

                        def delta(v):
                            d = dict(w.vals)
                            d[k] = v
                            return value(p[1], d) - value(p[2], d)

                        d = delta(0)
                        ties.insert(0, -d / (delta(1) - d))
                    except (KeyError, ArithmeticError, TypeError, ValueError):
                        pass
                for y in [0, *ties, 1, b.anchor, b.hi, b.lo]:
                    if number(y) and b.credible(y):
                        yield {k: y}, "ATOM"

    streams = [probe(ps) for ps in by.values()]
    streams.append(vs.proposals(w, F, G, U, V, vs.METHODS[2], hiding))
    streams.append(
        (
            ({k: y}, "BOUNDARY")
            for k in U
            for y in (w.bound(k).lo, w.bound(k).hi, 0, 1)
            if w.bound(k).credible(y)
        )
    )
    for group in itertools.zip_longest(*streams):
        for a in group:
            if a:
                yield a


def violation(t, v):
    if t == "CHECK_ZERO":
        return abs(v)
    return max(0, -v, v - 1 if t == "SHARE_01" else 0)


def search(w, lo, item):
    r, F, G, c, inv = item
    U, V = vs.space(w, F, G)
    keys = sorted(
        set(F)
        | set(inv)
        | set().union(*(leaves(z[j]) for z in c.values() for j in ("f", "g")))
    )
    files = {"F": w.raw, "G": sc.patch_xlsx(w.raw, G, True)}
    lo.load(files)

    def run(x):
        if r["task"] in ("T06", "T40", "T44", "N032", "N034"):
            lo.load(files)
        edits = x
        a, b = lo.run([("F", edits), ("G", edits)], keys)
        return [a, b, lo.checks]

    trials = []
    domain = {}
    seen = set()

    def valid(x):
        return digest(x) not in seen and all(
            k in U and w.bound(k).credible(y) for k, y in x.items()
        )

    def trial(x, label):
        seen.add(digest(x))
        for k in x:
            b = w.bound(k)
            domain[k] = [w.inputs[k], b.lo, b.hi, b.kind, b.discrete]
        a, b, d = run(x)
        trials.append((x, label, a, b, d))

    trial({}, "DEFAULT")
    a, b = trials[0][2:4]
    hiding = any(
        number(a[0][k]) and number(b[0][k]) and abs(a[0][k] - b[0][k]) > 1e-9 for k in F
    )
    stream = proposed(w, F, G, c, U, V, hiding)
    options = []
    queued = set()
    for x, label in itertools.islice(stream, 1500):
        if valid(x) and digest(x) not in queued:
            options.append((x, label))
            queued.add(digest(x))
            if len(options) >= 45:
                break

    def steer():
        # Secant extrapolation of the wrong balance to zero or a share limit.
        moves = []
        for x, _, a1, b1, _ in trials[1:]:
            if len(x) != 1 or any(a1[1].values()) or any(b1[1].values()):
                continue
            k, y = next(iter(x.items()))
            bd = w.bound(k)
            for j, typ in inv.items():
                v0 = b[0].get(j)
                v = b1[0].get(j)
                f = a1[0].get(j)
                if (
                    not all(number(v) for v in (v, v0, f))
                    or v == v0
                    or violation(typ, f) > 1e-8
                ):
                    continue
                for edge in [bd.lo, bd.hi]:
                    if bd.discrete:
                        edge = math.ceil(edge) if edge == bd.lo else math.floor(edge)
                    if not valid({k: edge}):
                        continue
                    pred = v0 + (edge - bd.x) * (v - v0) / (y - bd.x)
                    score = (violation(typ, pred) + abs(v0) - abs(pred) * 0.001) / (
                        1 + abs(v0)
                    )
                    if typ != "CHECK_ZERO":
                        score = (
                            max(-pred, pred - 1 if typ == "SHARE_01" else -math.inf)
                        ) / (1 + abs(v0))
                    moves.append((score, k, edge))
        if moves:
            _, k, y = max(moves)
            return {k: y}, "INV_SECANT"

    while len(trials) < B:
        n = len(trials)
        pick = steer() if inv and n in (3, 6, 9, 12, 14) else None
        if not pick and n in (5, 10, 13):
            comb = [
                x | y
                for x, *_ in trials[1:]
                for y, *_ in trials[1:]
                if len(x) == len(y) == 1 and x.keys() != y.keys() and valid(x | y)
            ]
            if comb:
                pick = comb[0], "JOINT"
        if not pick:
            pick = next(((x, l) for x, l in options if valid(x)), None)
        if not pick:
            break
        trial(*pick)
    # Fresh file reload, reversed point order; no new search points.
    lo.load(files)
    for x, _, aa, bb, d in reversed(trials):
        aa2, bb2, d2 = run(x)
        if d2 != d:
            raise AssertionError(r["task"])
    return dict(
        trials=trials,
        domain=domain,
        units={k: unit(w.c[k]) for k in set(F) | set(inv)},
        replayed=len(trials),
    )


def unit(a):
    fmt = re.sub(r'"[^"]*"|\\.|\[[^]]*\]', "", a.number_format.split(";")[0])
    if not re.search("[0#]", fmt):
        return 0.0001
    m = re.search(r"\.([0#]+)", fmt)
    return 10.0 ** (
        -(len(m[1]) if m else 0)
        - (2 if "%" in fmt else 0)
        + 3 * len(re.findall("[0#](,)(?![0#])", fmt))
    )


EPS = 1e-9


def diagnose(c, inv, units, a, b, errors=False):
    """Run on anonymized mappings. Validate predicates against LO before attributing causality."""
    out = dict(version="-", bits=None, violations=[], reason="")

    def stop(reason):
        out["reason"] = reason
        return out

    if errors:
        return stop("LO_ERROR_OR_WRITE_REJECTED")
    if any(not number(d.get(k)) for d in (a, b) for k in set(c) | set(inv)):
        return stop("NONNUMERIC")
    if any(violation(t, a[k]) > EPS for k, t in inv.items()):
        return stop("F_INVARIANT")
    bad = [k for k, t in inv.items() if violation(t, b[k]) > EPS]
    out["violations"] = [k for k in bad if violation(inv[k], b[k]) + EPS >= units[k]]
    gap = max(abs(a[k] - b[k]) for k in c)
    visible = any(abs(a[k] - b[k]) + EPS >= max(units[k], 1e-4) for k in c)
    if gap <= EPS and not bad:
        out["version"] = "H"
    elif visible and out["violations"]:
        out["version"] = "S"
    elif bad:
        return stop("SUBDISPLAY_OR_LATENT_VIOLATION")
    elif not visible:
        return stop("SUBDISPLAY_GAP")
    elif any(abs(b[k]) > 10 * max(1, abs(a[k])) for k in c):
        return stop("SCALE_OUTLIER")
    else:
        out["version"] = "M"
    bits = {}
    for k, z in c.items():
        if z["proof"] not in ("EXACT_DERIVED", "NECESSARY_ONLY"):
            return stop("RECALC_ONLY")
        try:
            if any(a.get(j) != b.get(j) for j in leaves(z["f"]) | leaves(z["g"])):
                return stop("FEEDBACK")
            if any(abs(value(z[m], d) - d[k]) > EPS for m, d in [("f", a), ("g", b)]):
                return stop("SEMANTICS")
            mask = []
            for atom in z["atoms"]:
                bit = bool(value(atom["test"], a))
                mask.append(bit)
                bits[digest(atom["test"])] = [atom["reason"], bit]
            if (z["constant"] is not False and all(mask)) != (abs(a[k] - b[k]) > EPS):
                return stop("ATOM_MISMATCH")
        except (KeyError, TypeError, ValueError, ArithmeticError):
            return stop("UNKNOWN_VALUE")
    out["bits"] = bits
    return out


def match(trials):
    best = {}
    anchor = None
    witness = {}
    for i, t in enumerate(trials):
        if t["version"] != "-":
            witness.setdefault(t["version"], i)
    for i, e in enumerate(trials):
        if e["version"] not in ("M", "S") or not e["bits"]:
            continue
        found = {}
        for j, h in enumerate(trials):
            if h["version"] != "H" or not h["bits"]:
                continue
            changed = [
                k
                for k in e["x"].keys() | h["x"].keys()
                if e["x"].get(k) != h["x"].get(k)
            ]
            flips = [k for k, v in e["bits"].items() if h["bits"][k] != v]
            if len(changed) == len(flips) == 1 and e["bits"][flips[0]][1]:
                reason = e["bits"][flips[0]][0]
                found.setdefault(reason, [j, changed[0], flips[0]])
        if len(found) > len(best):
            best, anchor = found, i
    return dict(
        M=len(best),
        anchor=anchor,
        pairs=best,
        witness=witness,
        combo="".join(k for k in "HMS" if k in witness) or "-",
    )
