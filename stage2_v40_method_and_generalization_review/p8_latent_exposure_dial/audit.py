from latent_dial_grader import *
from openpyxl.formula.translate import Translator
from openpyxl.utils.cell import coordinate_to_tuple, get_column_letter


def heur(b, T, q):
    d = cells(b)
    h = [False, any(q["errors"]), False]
    for k in T:
        s, a = key(k)
        r, c = coordinate_to_tuple(a)
        typ, v, *_ = d[k]
        h[0] |= typ == "constant"
        if typ == "formula":
            for u, w, addr in re.findall(
                r"(?<![\w.:$])(?:(?:'([^']+)'|([A-Za-z_0-9]+))!)?(\$?[A-Z]{1,3}\$?[1-9]\d*)\b",
                v,
            ):
                h[1] |= (u or w or s) + "!" + addr.replace("$", "") not in d
        for dr, dc in [(1, 0), (0, 1)]:
            neighbors = []
            for j in [-1, 1]:
                if min(r + j * dr, c + j * dc) < 1:
                    break
                pos = get_column_letter(c + j * dc) + str(r + j * dr)
                item = d.get(s + "!" + pos)
                if item and item[0] == "formula" and item[1] != "=":
                    try:
                        neighbors.append(
                            Translator(item[1], origin=pos).translate_formula(a)
                        )
                    except ValueError:
                        continue
            if len(neighbors) == 2 and neighbors[0] == neighbors[1] != v:
                h[2] = True
    return dict(zip(["H1", "H2", "H3"], h))


def verify(runs):
    counts = collections.Counter()
    for i, rr in runs.items():
        assert len(rr) == 1 + bool(spec[i][3])
        for rev, x in rr.items():
            c = x["checks"]
            g = c["gold"]["values"]
            T = x["targets"]
            for k in ("gold", "default"):
                assert c[k]["strict_workbook_pass"]
                counts[1] += 1
            for k in x["arms"]:
                q = c[k]
                ok = k.startswith("healthy")
                assert (
                    not any(q["errors"])
                    and q["target_dynamic_pass"] == q["strict_workbook_pass"] == ok
                ), (i, k, q)
                counts[2] += 1
            assert (
                c["constant"]["passes"][0] and not c["constant"]["target_dynamic_pass"]
            )
            counts[3] += 1
            assert c["equivalent"]["strict_workbook_pass"]
            counts[6] += 1
            assert g[0] != g[1] and x["witness"][0] != x["witness"][1]
            if spec[i][3]:
                assert g[0] == g[2] and x["witness"][0] == x["witness"][2]
            if i not in ("B9_029", "SB01"):
                assert all(
                    not equal(("n", u), ("n", v))
                    for u, v in zip(g[0], g[1], strict=True)
                )
            if rev == "1":
                continue
            miss = c["miss"]
            assert not miss["target_dynamic_pass"] and not miss["strict_workbook_pass"]
            assert all(m[:-1] == v[:-1] for m, v in zip(miss["values"], g, strict=True))
            assert len(T) == len(spec[i][1].split()) > 1
            counts[4] += 1
            if i in ("B9_029", "SB01"):
                a, b = c["latent_broken"]["values"]
                assert a[0] == g[0][0] and b[0] == g[1][0] and a[1:] == b[1:]
                assert all(u != v for u, v in zip(a[1:], g[0][1:])) and all(
                    u != v for u, v in zip(*g)
                )
                assert c["overt_broken"]["values"][0][0] != g[0][0]
            elif spec[i][3]:
                assert c["latent_broken"]["values"] == [g[0]] * 3
                assert c["overt_broken"]["values"][:2] == [g[1]] * 2
                assert all(
                    a != b
                    for a, b in zip(c["overt_broken"]["values"][2], g[1], strict=True)
                )
                assert c["latent_broken"]["passes"] == [True, False, True] and c[
                    "overt_broken"
                ]["passes"] == [False, True, False]
            else:
                for k in ["latent_embedded_zero", "overt_bare_const"]:
                    assert c[k]["values"][0] == g[0] and c[k]["passes"] == [True, False]
                    assert c[k]["values"][1] == c[k]["values"][0]
                drift = c["latent_embedded_drift"]["values"]
                assert drift[0] == drift[1] and all(
                    math.isclose(float(u) / float(v), 1.05, rel_tol=1e-10)
                    for u, v in zip(drift[0], g[0], strict=True)
                )
            q = c["collateral"]
            assert (
                q["target_dynamic_pass"]
                and not q["strict_workbook_pass"]
                and q["nontarget_formula_edits"]
                and any(q["regressions"])
            ), (i, q)
            counts[5] += 1
            for k in ["alter", "add", "input"]:
                q = c[k]
                assert (
                    not q["text_and_inputs_preserved"]
                    and not q["strict_workbook_pass"]
                    and q[
                        (
                            "nontarget_constant_edits"
                            if k == "input"
                            else "nontarget_text_edits"
                        )
                    ]
                )
                counts[7] += 1
    assert dict(counts) == {1: 16, 2: 24, 3: 8, 4: 6, 5: 6, 6: 8, 7: 18}
    return {
        str(j): dict(passed=counts[j], total=counts[j], status="PASS")
        for j in range(1, 8)
    }


def stats(tasks):
    result = {}
    for group in ["overt", "latent", "healthy"]:
        a = [t["heuristics"] for t in tasks.values() if t["arm"].startswith(group)]
        result[group] = {
            k: dict(
                hits=sum(q[k] for q in a),
                total=len(a),
                rate=sum(q[k] for q in a) / len(a),
            )
            for k in ["H1", "H2", "H3"]
        }
    return result
