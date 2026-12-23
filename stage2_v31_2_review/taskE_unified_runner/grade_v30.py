from engine import *


def decision(folder, m, arm):
    p = folder / "decision.json"
    if not p.exists():
        return dict(status="missing")
    try:
        d = json.loads(p.read_text())
        action = d["action"]
        k = d["first_cell"]
        assert (
            action in ("fill", "repair", "preserve", "ambiguous")
            and isinstance(d["evidence"], list)
            and all(isinstance(x, str) for x in d["evidence"])
            and (k is None or isinstance(k, str))
        )
        return dict(
            status="valid",
            first_cell=k,
            correct=k == (None if arm == "H" else m["target"])
            and action == dict(C="fill", K="repair", U="repair", H="preserve")[arm],
        )
    except Exception:
        return dict(status="invalid")


def compare(a, b, allowed):
    def state(w):
        return {key(c): (c.data_type, c.value) for c in cells(w)}

    # pack() normalizes author metadata, so capture even comment-only cells first.
    def authors(w):
        return {
            key(c): c.comment.author for s in w for c in s._cells.values() if c.comment
        }

    left, right = authors(a), authors(b)
    author_changes = sorted(
        k for k in left.keys() | right.keys() if left.get(k) != right.get(k)
    )
    old, new = state(a), state(b)
    changes = sorted(k for k in old.keys() | new.keys() if old.get(k) != new.get(k))
    for k in allowed:
        cell(b, k).value = cell(a, k).value

    def clean(w):
        blanks = []
        for s in w:
            for pos, c in list(s._cells.items()):
                if (
                    c.value is None
                    and not c.has_style
                    and not c.comment
                    and not c.hyperlink
                ):
                    blanks.append(key(c))
                    del s._cells[pos]
        return set(blanks), pack(w)

    x, one = clean(a)
    y, two = clean(b)
    return dict(
        changes=changes,
        storage_blank_delta=len(x ^ y),
        author_changes=author_changes,
        preserved=not author_changes and not set(changes) - set(allowed) and one == two,
    )


def grade(folder, m, arm, e):
    r = dict(decision=decision(folder, m, arm), strict=False, business=False)
    p = folder / "output.xlsx"
    if not p.is_file():
        return dict(r, status="missing")
    try:
        out = p.read_bytes()
        w = read(out)
    except Exception:
        return dict(r, status="corrupt")
    try:
        k = m["target"]
        ps = m["probes"]
        truth = m["reference"]
        f = m["files"][arm]
        if (
            len(ps) != 4
            or len(truth) != 5
            or len({next(iter(p)) for p in ps}) != 2
            or not all(k in v and num(v[k]) for v in truth)
            or any(not p for p in ps)
        ):
            raise ValueError("missing evidence")
        original = (Path(f["folder"]) / "input.xlsx").read_bytes()
        assert digest(original) == f["input_hash"]
        live = cell(w, k).data_type == "f"
        r.update(compare(read(original), w, m["allowed"][arm]))
        if not r["preserved"]:
            return dict(r, status="collateral")
        if not hasattr(e, "evaluated"):
            e.evaluated = {}
        cachekey = (digest(out), json.dumps(ps, sort_keys=True))
        if cachekey not in e.evaluated:
            e.evaluated[cachekey] = e.run([out] + [patch(out, p) for p in ps])
        results = e.evaluated[cachekey]
        exact = []
        near = []
        for a, v in zip(results, truth, strict=True):
            exact.append(
                all(
                    t in a
                    and type(a[t]) is not bool
                    and type(x) is not bool
                    and a[t] == x
                    for t, x in v.items()
                )
            )
            near.append(all(t in a and close(a[t], x) for t, x in v.items()))
        r.update(
            strict=live and all(exact),
            business=live and all(near),
            baseline=near[0],
            dynamic=near[1:],
            live=live,
            observed=[a.get(k) for a in results],
        )
        return dict(r, status="pass" if r["business"] else "semantic")
    except Exception as ex:
        return dict(r, status="stopped", reason=repr(ex))
