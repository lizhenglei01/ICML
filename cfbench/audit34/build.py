"""Development only. Replay previous manual coordinates vs first feasible candidate."""

from .common import *
from openpyxl import load_workbook
from .protect import legacy, semantic, examine
from .search import spec


def check(src, key, changes, base):
    with tempfile.TemporaryDirectory(dir="/dev/shm") as td:
        td = P(td)
        files = []
        states = []
        for a, v in changes.items():
            p = td / (a + ".xlsx")
            convert(src, p, {key: v}, True)
            b = book(p)
            assert {x for x in base.keys() | b.keys() if base.get(x) != b.get(x)} == {
                key
            }
            code = hb.grade(base, b, key, a)
            b[key] = base[key]
            assert hb.grade(base, b, key, a) == "PASS"
            files.append(p)
            states.append([a, code, sha(p)])
        out = hb.recalc(td, files)
        values = [book(out / p.name, True)[key] for p in files]
        return states, values


def family(f, index, calc):
    src = gold(f)
    b = book(src)
    w = load_workbook(src)
    eligible = []
    inputs = []
    amount = []
    for sheet in w:
        for c in sheet._cells.values():
            k = (sheet.title, c.coordinate)
            v = b.get(k)
            if "%" in c.number_format:
                if c.data_type == "f":
                    eligible.append(k)
                elif type(v) == float and 0 < abs(v) < 1:
                    inputs.append(k)
            if (
                type(v) == float
                and abs(v) > 100
                and not c.is_date
                and "%" not in c.number_format
                and ("$" in c.number_format or "#,##0" in c.number_format)
            ):
                amount.append(k)

    def context(k):
        if "/" in k[1]:
            return [k, "ratio expression"]
        cell = w[k[0]][k[1]]
        return [
            k,
            cell.number_format,
            [str(x.value)[:90] for x in w[k[0]][cell.row][:8] if x.data_type == "s"][
                :3
            ],
        ]

    result = {}
    if amount:
        k = amount[0]
        q = O / "samples" / f / "monetary.xlsx"
        convert(src, q, {k: b[k] * 1.01})
        result["monetary"] = dict(
            context=context(k),
            **examine((b, legacy(src, target(f)), semantic(src)), q, target(f))
        )
    prior = next(
        x
        for x in read(V / "crossref_evidence.json")
        if x["family"] == f and x["mode"] == "gold"
    )
    assert prior["sha256"] == sha(src)
    for mode in ["manual", "auto"]:
        t = time.monotonic()
        a = spec()["auto"]
        trials = []
        seed = 34000 + 1009 * (index + 1)
        if mode == "manual":
            pairs = [(target(f), (prior["source_sheet"], prior["source_cell"]))]
            y = {
                target(f): prior["target_lo_value"],
                pairs[0][1]: prior["source_lo_value"],
            }
        else:
            y = dict(zip(eligible, calc(src, eligible)["values"][0]))
            y.update({k: b[k] for k in inputs})
            # Each draw is an eligible formula with nearest same-sign independent constant from another sheet.
            seq = sorted(eligible)
            random.Random(seed).shuffle(seq)
            pairs = []
            for k in seq:
                opts = [
                    u
                    for u in inputs
                    if u[0] != k[0]
                    and type(y[k]) in (float, int)
                    and y[k] * y[u] > 0
                    and not same(y[k], y[u])
                ]
                pairs.append(
                    (k, min(opts, key=lambda j: abs(y[j] - y[k])) if opts else None)
                )
        for k, j in pairs[: a["max_tries"]]:
            if time.monotonic() - t > a["review_seconds_cap"]:
                break
            x = dict(target=k, source=j, reject=None)
            trials.append(x)
            if not j:
                x["reject"] = "no_other_sheet_sign"
                continue
            ratio = y[j] / y[k]
            x["ratio"] = ratio
            if not 0.5 <= ratio <= 1.5:
                x["reject"] = "ratio"
                continue
            v = y[k] * 1.001
            if not 0 < abs(v) < 1 or same(v, y[k]):
                x["reject"] = "hardcode"
                continue
            x["labels"] = [context(k), context(j)]
            variants = {
                "double": "=(" + b[k][1:] + ")+(" + b[k][1:] + ")",
                "crossref": "='" + j[0].replace("'", "''") + "'!" + j[1],
                "hardcode": v,
            }
            if mode == "manual":
                variants["crossref"] = book(
                    V / (f + "_crossref/public/input/model.xlsx")
                )[k]
            try:
                res, values = check(src, k, variants, b)
            except ValueError as e:
                x["reject"] = str(e)[:120]
                continue
            x.update(states=res, values=values)
            if not all(same(p, q) for p, q in zip(values, [2 * y[k], y[j], v])):
                x["reject"] = "response"
                continue
            if any(a.upper() != code for a, code, _ in res):
                x["reject"] = "classification"
                continue
            break
        elapsed = time.monotonic() - t
        result[mode] = dict(
            trials=trials,
            seconds=elapsed,
            eligible=len(eligible),
            sources=len(inputs),
            seed=seed,
            technical=bool(trials and not trials[-1]["reject"] and elapsed <= 120),
            human_seconds=None,
            prior=prior["business_rationale"] if mode == "manual" else None,
        )
        print(
            f,
            mode,
            len(trials),
            result[mode]["technical"],
            str(trials[-1].get("labels"))[:230] if trials else "",
            flush=True,
        )
    dump(O / (f + ".build.json"), result)


if __name__ == "__main__":
    with engine() as calc:
        for i, f in enumerate(F):
            if not (O / (f + ".build.json")).exists():
                family(f, i, calc)
