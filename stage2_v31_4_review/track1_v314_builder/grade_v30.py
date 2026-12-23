from engine import *

BASE = Path(__file__).resolve().parent / "frozen_dev24"


def decision(folder, m, arm):
    p = folder / "decision.json"
    if not p.exists():
        return dict(status="missing")
    try:
        d = json.loads(p.read_text())
        action = d["action"]
        k = d["first_cell"]
        if not (
            action in ("fill", "repair", "preserve", "ambiguous")
            and isinstance(d["evidence"], list)
            and all(isinstance(x, str) for x in d["evidence"])
            and (k is None or isinstance(k, str))
        ):
            return dict(status="invalid")
        return dict(
            status="valid",
            action=action,
            first_cell=k,
            correct=k == (None if arm == "H" else m["target"])
            and action == dict(C="fill", K="repair", U="repair", H="preserve")[arm],
        )
    except Exception:
        return dict(status="invalid")


def compare(a, b, allowed):
    def state(w):
        return {key(c): (c.data_type, c.value) for c in cells(w)}

    # Include comment-only cells, even when their cell value is blank.
    def comments(w):
        return {
            key(c): (c.comment.text, c.comment.author)
            for sheet in w
            for c in sheet._cells.values()
            if c.comment is not None
        }

    before, after = comments(a), comments(b)
    comment_changes = sorted(
        t for t in before.keys() | after.keys() if before.get(t) != after.get(t)
    )
    if comment_changes:
        return dict(
            comment_changes=comment_changes,
            changes=comment_changes,
            strict_preserved=False,
            business_preserved=False,
        )
    old, new = state(a), state(b)
    changes = sorted(k for k in old.keys() | new.keys() if old.get(k) != new.get(k))
    outside = set(changes) - set(allowed)
    tolerated = []
    for k in sorted(outside):
        if k in old and k in new and old[k][0] == new[k][0] == "n":
            x, y = old[k][1], new[k][1]
            if num(x) and num(y) and math.isclose(x, y, rel_tol=0, abs_tol=1e-10):
                tolerated.append(k)
                # Normalize only for the structural comparison. LO gets the raw bytes.
                cell(b, k).value = x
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
        tolerated={k: [old[k][1], new[k][1]] for k in tolerated},
        strict_preserved=not outside and one == two,
        business_preserved=not outside.difference(tolerated) and one == two,
    )


def grade(folder, m, arm, e):
    d = decision(folder, m, arm)
    r = dict(
        decision=d,
        strict=False,
        business=False,
        workbook_strict=False,
        workbook_business=False,
        localization_pass=d["status"] == "valid" and d["correct"],
        delivery_strict=False,
        delivery_business=False,
    )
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
        original = ((BASE / f["folder"]) / "input.xlsx").read_bytes()
        if digest(original) != f["input_hash"]:
            raise ValueError("input hash mismatch")
        live = cell(w, k).data_type == "f"
        r.update(compare(read(original), w, m["allowed"][arm]))
        if not r["business_preserved"]:
            return dict(r, status="collateral")
        if not live:
            return dict(r, status="semantic", live=False, reason="missing live formula")
        if not hasattr(e, "evaluated"):
            e.evaluated = {}
        cachekey = (digest(out), json.dumps(ps, sort_keys=True))
        if cachekey not in e.evaluated:
            e.evaluated[cachekey] = e.run([out] + [patch(out, p) for p in ps])
        results = e.evaluated[cachekey]
        r["scenario_count"] = len(results)
        if not len(results) == len(truth) == 5:
            raise ValueError("expected five recalculations")
        required = {k, *m["downstream"]}
        exact, near = [], []
        for i in range(5):
            a, v = results[i], truth[i]
            if (
                not isinstance(a, dict)
                or not isinstance(v, dict)
                or set(v) != required
                or not required <= a.keys()
            ):
                raise ValueError(
                    f"missing target or downstream evidence in scenario {i}"
                )
            if any(
                isinstance(row[t], bool) or row[t] is None
                for row in (a, v)
                for t in required
            ):
                raise ValueError(f"boolean or null evidence in scenario {i}")
            exact.append(all(exact_equal(a[t], v[t]) for t in required))
            near.append(all(close(a[t], v[t]) for t in required))
        strict = r["strict_preserved"] and all(exact)
        business = r["business_preserved"] and all(near)
        r.update(
            strict=strict,
            business=business,
            workbook_strict=strict,
            workbook_business=business,
            delivery_strict=strict and r["localization_pass"],
            delivery_business=business and r["localization_pass"],
            baseline=near[0],
            dynamic=near[1:],
            live=live,
            observed=[a.get(k) for a in results],
        )
        return dict(r, status="pass" if r["business"] else "semantic")
    except Exception as ex:
        return dict(r, status="stopped", reason=repr(ex))
