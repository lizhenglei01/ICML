"""Structural F -> G operators. Generation never calls the visibility solver."""

from foundation import *
from openpyxl.formula.tokenizer import Tokenizer

OPS = (
    "REF_SHIFT",
    "ABS_REF_TOGGLE",
    "OP_SWAP",
    "RANGE_SHIFT",
    "TERM_OMIT",
    "BRANCH_STRIP",
)
QUOTED = re.compile(r"""'(?:[^']|'')*'|"(?:[^"]|"")*"(?:)""")


def watermark(f):
    z = QUOTED.sub("", f)
    return (
        u.watermark(z) or z.startswith("=+") or bool(re.search(r"\b\w*[a-z]\w*\(", z))
    )


def shifted(a, dr, dj):
    r, j = rc(a.replace("$", ""))
    if not (0 < j + dj <= 16384 and 0 < r + dr <= 1048576):
        return ""
    return re.sub("[A-Z]+", col(j + dj), re.sub(r"\d+", str(r + dr), a))


def canonical(k, f):
    r, j = rc(coord(k))

    def norm(m):
        def part(a):
            v, h = rc(a.rsplit("!", 1)[-1].replace("$", ""))
            return a[: -len(a.rsplit("!", 1)[-1])] + str(
                (
                    h if a.rsplit("!", 1)[-1].startswith("$") else h - j,
                    v if re.search(r"\$\d", a) else v - r,
                    tuple(re.findall(r"\$[A-Z]|\$\d", a)),
                )
            )

        return part(m[1]) + (":" + part(m[2]) if m[2] else "")

    return sheet(k), REF.sub(norm, f)


def variants(k, f, w):
    f = re.sub(r"^=\s*\+?", "=", f)
    sn = sheet(k)
    masked = QUOTED.sub(lambda m: "_" * len(m[0]), f)
    for m in REF.finditer(f):
        if m[2] or any(
            z.start() <= m.start() < z.end() for z in re.finditer('"[^"]*"', f)
        ):
            continue
        a = m[1]
        b = a.rsplit("!", 1)[-1]
        prefix = a[: -len(b)]
        l, h = m.span()

        def repl(t):
            return f[:l] + t + f[h:]

        for dr, dj in [
            (0, -1),
            (0, 1),
            (-1, 0),
            (1, 0),
            (0, -2),
            (0, 2),
            (0, -4),
            (0, 4),
            (-3, 0),
            (3, 0),
        ]:
            c = shifted(b, dr, dj)
            if c and key(sn, prefix + c) in w.vals:
                yield OPS[0], repl(prefix + c)
        if prefix:
            for s in w.w.sheetnames:
                if s != sheet(key(sn, a)) and key(s, b) in w.vals:
                    yield OPS[0], repl("'" + s.replace("'", "''") + "'!" + b)
        yield OPS[1], repl(prefix + (b[1:] if b.startswith("$") else "$" + b))
        yield OPS[1], repl(
            prefix
            + re.sub(
                r"\$?\d+$", lambda n: n[0][1:] if n[0][0] == "$" else "$" + n[0], b
            )
        )
        prev, nxt = f[l - 1], f[h : h + 1]
        if (
            (prev in "*/" or prev in "+-" and nxt in ("", "+", "-", ")"))
            and l > 2
            and f[l - 2] not in "=(,*/+-"
            and nxt != "^"
        ):
            yield OPS[4], f[: l - 1] + f[h:]
        if l == 1 and nxt in ("*", "+", "-"):
            yield OPS[4], "=" + f[h + (nxt != "-") :]
        if (
            f[l - 4 : l] in ("*(1+", "*(1-", "/(1+", "/(1-")
            and nxt == ")"
            and f[h + 1 : h + 2] != "^"
        ):
            yield OPS[4], f[: l - 4] + f[h + 1 :]
    for m in re.finditer(r"<>|>=|<=|[<>+*/-]", masked):
        if m.start() <= 1 or f[m.start() - 1] in "=(,+-*/<>":
            continue
        yield OPS[2], f[: m.start()] + {
            ">=": ">",
            "<=": "<",
            ">": ">=",
            "<": "<=",
            "<>": "=",
            "+": "-",
            "-": "+",
            "*": "/",
            "/": "*",
        }[m[0]] + f[m.end() :]
    for m in re.finditer(r"\b(IF|MAX|MIN|SUM|AVERAGE)\(", masked):
        fn = m[1]
        args, end = u.splitargs(f, m.end())
        if not args:
            continue
        if fn == "IF" and len(args) == 3 or fn in ("MAX", "MIN") and len(args) == 2:
            for arg in args[1:] if fn == "IF" else args:
                if list(refs(sn, arg)) and (
                    m.start() == 1 and end == len(f) or re.fullmatch(u.Q + u.R, arg)
                ):
                    yield OPS[5], f[: m.start()] + arg + f[end:]
        if fn == "IF":
            continue
        if len(args) > 1:
            for j, arg in enumerate(args):
                if re.fullmatch(u.Q + u.R, arg):
                    yield OPS[4], f[: m.end()] + ",".join(args[:j] + args[j + 1 :]) + f[
                        end - 1 :
                    ]
        if len(args) != 1 or not re.fullmatch(u.Q + u.R + ":" + u.R, args[0]):
            continue
        a, b = args[0].split(":")
        z = a.rsplit("!", 1)[-1]
        prefix = a[: -len(z)]
        r, j = rc(z.replace("$", ""))
        v, h = rc(b.replace("$", ""))
        if (v == r or h == j) and 2 <= v - r + h - j <= 16:
            dr, dj = int(v > r), int(h > j)
            for l in range(1, v - r + h - j):
                left = prefix + z + ":" + shifted(z, dr * (l - 1), dj * (l - 1))
                right = prefix + shifted(z, dr * (l + 1), dj * (l + 1)) + ":" + b
                yield OPS[4], f[: m.end()] + left + "," + right + f[end - 1 :]
        for dr, dj in [(int(v > r), 0), (0, int(h > j))]:
            if dr or dj:
                for x, y in [(shifted(z, dr, dj), b), (z, shifted(b, -dr, -dj))]:
                    yield OPS[3], f[: m.end()] + prefix + x + ":" + y + f[end - 1 :]


def cue(w, F):
    if w.explicit:
        return u.CUES[2]
    if len(F) < 2 or any(w.peers[sheet(k), sig(f)] - F.keys() for k, f in F.items()):
        return u.CUES[1]
    return u.CUES[0]


def mutate(w, mode="WHOLE_BLOCK"):
    if mode == "ORIG_TARGET":
        _, i, p, ts, q = w.t
        _, c = u.load(q)
        yield mode, {k: w.c[k].value for k in ts}, {k: c[k].value for k in ts}
        return
    assert mode == "WHOLE_BLOCK"
    groups = collections.defaultdict(list)
    for k, f in w.forms.items():
        if len(f) < 350 and "#REF!" not in f:
            try:
                groups[canonical(k, f)].append(k)
            except ValueError:
                continue
    for ks in groups.values():
        if len(ks) > 128 or not all(number(w.vals.get(l)) for l in ks):
            continue
        k = ks[0]
        f = w.forms[k]
        F = {a: w.forms[a] for a in ks}
        try:
            if any(translate(f, k, a) != F[a] for a in ks):
                continue
        except Exception:
            continue
        seen = set()
        for op, g in variants(k, f, w):
            if g in seen or watermark(g) or len(g) <= 1 or g == f:
                continue
            seen.add(g)
            if op == OPS[1] and len(ks) == 1:
                continue
            try:
                G = {a: translate(g, k, a) for a in ks}
            except Exception:
                continue
            if op == OPS[1] and all(
                G[a].replace("$", "") == F[a].replace("$", "") for a in ks
            ):
                continue
            if any(
                a in set(refs(sheet(a), b)) or watermark(b) or b == F[a]
                for a, b in G.items()
            ):
                continue
            if op in OPS[:2] and any(
                not number(w.vals.get(b))
                for a in ks
                for b in set(refs(sheet(a), G[a])) - set(refs(sheet(a), F[a]))
            ):
                continue
            yield op, F, G
