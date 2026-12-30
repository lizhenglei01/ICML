from probes import *


def correct(i, z, k):
    s, p = k.rsplit("!", 1)
    r, j = rc(p)
    c = col(j)
    prev = col(j - 1)
    if i == "B4_017":
        return min(z["Statements!" + prev + "35"], z[S + c + "81"])
    if i == "E14":
        return -z["Inputs!B55"] * max(
            z["Returns!" + c + "10"] - z["Sources & Uses!G5"], 0
        )
    if i == "B10_008":
        return min(z[C + "L33"], z[R + prev + "44"] * (1 + z[R + c + "43"]))
    if i == "E16":
        row = {14: 7, 20: 14, 26: 21}[r]
        assert z["Controls!D6"] == z["Initiatives!D" + str(row)]
        return (
            z["Initiatives!" + col(j + 7) + str(row)]
            if z[O + c + "6"] >= z["Initiatives!E" + str(row)]
            else 0
        )
    if i == "E19":
        return max(0, z[s + "!" + c + "18"]) * z["Assumptions!" + c + "32"]
    if i == "E17":
        return max(0, z[s + "!" + c + ("12" if r == 15 else "26")] * z[O + c + "14"])
    if i == "B4_020":
        return -max(z["DCF!" + c + "8"] - z["DCF!" + c + "12"], 0) * z["Hipótesis!B21"]
    if i == "B5_027":
        return -min(
            max(z["P&L!" + c + "25"] * z["Input Assumptions!D45"], 0),
            max(z["CFS!" + c + "19"] + (z["CFS!" + prev + "25"] or 0), 0),
        )
    if i == "V01":
        return min(
            z["Model!H42"] / z["Inputs!D13"],
            max(
                0,
                z["Model!H42"] - sum(z["Model!" + col(l) + "37"] for l in range(8, j)),
            ),
        )
    raise AssertionError(i)


def legal(i, z):
    assert not [
        (k, x)
        for k, x in z.items()
        if x in ["FAIL", "NOT OK", "#REF!", "#DIV/0!", "#VALUE!", "#N/A", "#NUM!"]
    ]

    def zero(ks):
        assert all(abs(z[k]) < ATOL for k in ks), [
            (k, z[k]) for k in ks if abs(z[k]) >= ATOL
        ][:3]

    if i == "B4_017":
        assert z[S + "E125"] == "Complete" and z["Checks!J24"] > 0
        zero(
            [
                k
                for k in line("Checks!", "CDEFGHIJ", *range(8, 21), 21, 23, 25)
                if type(z[k]) in (int, float)
            ]
        )
        assert min(z[k] for k in line("Statements!", "FGHIJ", 35)) >= 0
    if i == "E14":
        zero(["Checks!B" + str(r) for r in range(5, 14)])
        assert z["Checks!B15"] == "ALL OK" and z["Checks!B16"] == "NO BREACH"
        assert min(z[k] for k in line("Returns!", "BCDEF", 14)) > 0
    if i == "B10_008":
        for c in "FGHIJKLM":
            values = [z[R + c + str(r)] for r in range(45, 51)]
            assert (
                min(values) >= 0
                and abs(sum(values) - z[R + c + "44"]) < ATOL
                and values[1] <= z[C + "L33"]
            )
    if i == "E16":
        assert all(z["Checks & Definitions!E" + str(r)] == "PASS" for r in range(8, 20))
    if i == "E19":
        zero(
            line("Historical Financials!", "CDE", 53)
            + line("Balance Sheet!", "CDEFGHIJ", 23)
            + ["Output Summary!C22"]
        )
        assert min(z[k] for k in line("Balance Sheet!", "CDEFGHIJ", 5)) >= 0
    if i == "E17":
        zero(["Valuation Bridge!B10"])
        assert z["Assumptions!C31"] == "OK"
        assert min(z[k] for k in line("Debt Schedule!", "BCDEFG", 9)) >= 0
        assert abs(z["Sources and Uses !C8"] - z["Sources and Uses !C13"]) < ATOL
    if i == "V01":
        assert [z["Cover!E" + str(j)] for j in range(8, 15)] == ["PASS"] * 3 + [
            "NO"
        ] + ["PASS"] * 3
        for c in "IJKLM":
            assert z["Model!" + c + "42"] >= 0 and abs(z["Model!" + c + "111"]) < 0.01
    if i == "B4_020":
        assert (
            z["DCF!C49"] == z["DCF!C50"] == "OK"
            and z["DCF!C40"] > 0
            and z["DCF!C32"] > 0
        )
        zero(["Sensibilidad!B30"])
    if i == "B5_027":
        for j in range(6, 46):
            c = col(j)
            a = col(j - 1)
            assert z["CFS!" + c + "25"] >= -ATOL and z["CFS!" + c + "21"] <= ATOL
            assert z["Construction!" + a + "43"] == z["Balance Sheet!" + c + "19"] == 1
            assert (
                abs(z["Balance Sheet!" + c + "10"] - z["Balance Sheet!" + c + "16"])
                < 0.01
                and abs(z["Construction!" + a + "16"] - z["Construction!" + a + "28"])
                < 0.01
            )


def analyze(books, a):
    results = {}
    for i in [*cases, *beacons]:
        results[i] = {}
        wrong = []
        for v in (3, 2, 1, 0):
            prefix = i + "-" + str(v) + "-"
            z = {k[len(prefix) :]: x for k, x in a.items() if k.startswith(prefix)}
            f, g = z["F"], z["G"]
            targets = books[i, v][3]
            legal(i, f)
            assert f == z["equivalent"] and z["overfit"] == (g if v == 3 else f), (
                i,
                v,
                "positive/overfit",
            )
            if i in beacons:
                for m in "FG":
                    assert {k: x for k, x in z[m].items() if k != beacons[i][0]} == {
                        k: x for k, x in z["hidden_" + m].items() if k != beacons[i][0]
                    }

            def mismatch(m):
                return sum(x != z[m][k] for k, x in f.items())

            dif = {m: mismatch(m) for m in z}
            assert bool(dif["G"]) == bool(v), (i, v, dif)
            if v == 0:
                assert dif["constant_zero"] > 0, (i, v)
            if dif["wrong"]:
                wrong.append(v)
            for k in targets:
                assert abs(f[k] - correct(i, f, k)) < ATOL, (
                    i,
                    v,
                    k,
                    f[k],
                    correct(i, f, k),
                )
            err = {
                k: [f[k], g[k], g[k] - correct(i, g, k)]
                for k in targets
                if abs(g[k] - correct(i, g, k)) > ATOL and abs(g[k] - f[k]) > ATOL
            }
            assert bool(err) == bool(v), (i, v, err)
            if i in cases:
                assert g[cases[i][2]] > 0 or v > 1
                if v == 1:
                    assert len(err) == 1 and max(abs(x[2]) for x in err.values()) < 0.1
                    assert rc(next(iter(err)).rsplit("!", 1)[1])[1] < max(
                        rc(k.rsplit("!", 1)[1])[1] for k in targets
                    )
                if v == 2:
                    assert len(err) >= 2 and max(abs(x[2]) for x in err.values()) >= 0.5
            stats = {
                "F_checks": "PASS",
                "compared_cells": len(f),
                "F_G_max_numeric_diff": max(
                    abs(x - g[k])
                    for k, x in f.items()
                    if type(x) in (int, float) and type(g[k]) in (int, float)
                ),
                "violations_F_G_residual": err,
                "different_cells_vs_F": dif,
                "full_grid_sha256": {
                    m: digest(json.dumps(y, sort_keys=True, allow_nan=False).encode())
                    for m, y in z.items()
                },
            }
            if i in cases:
                key = cases[i][2]
                stats["aggregate_F_G"] = [f[key], g[key]]
                if i == "B4_017":
                    stats["end_net_intangibles"] = [
                        f["Statements!J35"],
                        g["Statements!J35"],
                    ]
            else:
                stats["hidden_beacon_changed_results"] = 0
            results[i][VER[v]] = stats
        assert 3 in wrong and any(
            results[i][v]["different_cells_vs_F"]["last_only"] for v in VER
        ), i
    return results
