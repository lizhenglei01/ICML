from latent_dial_grader import *
import concurrent.futures as cf, random, sys


def write(p, b):
    p = R / p
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b)


def dump(p, x):
    write(p, (json.dumps(x, ensure_ascii=False, indent=2) + "\n").encode())


def run(i):
    s, t, y, sw, a, c, br, dr = spec[i]
    T = [s + "!" + k for k in t.split()]
    b = offline(src(i))
    g = change(b, {})
    d = cells(g)
    f = [d[k][1] for k in T]
    base = twice([g])[0]
    v = [val(base, k) for k in T]
    if i in ("SB01", "B9_029"):

        def slide(j):
            return [
                z.replace("$C23", chr(67 + h + j) + "23").replace(
                    "$I$144", chr(73 + h + j) + "$144"
                )
                for h, z in enumerate(f)
            ]

        arms = dict(
            overt_broken=slide(1),
            latent_broken=slide(0),
            healthy_fixed=f,
            healthy_reverse=[
                z.replace(":D23", ":D$23")
                .replace(":E23", ":E$23")
                .replace(":F23", ":F$23")
                .replace(":G23", ":G$23")
                .replace("148*", "$148*")
                for z in f
            ],
        )
    elif sw:
        arms = dict(
            overt_broken=br[1],
            latent_broken=br[0],
            healthy_default_A=f,
            healthy_default_B=f,
        )
    else:
        if i == "B5_006":
            prices = [val(base, k) for k in dr]
        else:
            prices = [
                d[k][1] / d[k.replace("!D", "!C")][1] for k in dr for _ in range(12)
            ]

        def embed(scale):
            assert all(z.count(ref) == 1 for z, ref in zip(f, br, strict=True))
            return [
                z.replace(ref, str(price * scale))
                for z, ref, price in zip(f, br, prices, strict=True)
            ]

        arms = dict(
            overt_bare_const=v,
            latent_embedded_zero=embed(1),
            latent_embedded_drift=embed(1.05),
            healthy_dynamic=f,
        )
    result = {}
    for rev in range(1 + bool(sw)):
        gold = change(g, {sw: c}) if rev else g
        p = probes(i, b, rev)
        db = cells(gold)
        gp = f"restricted/{i}/gold{rev}.workbook"
        write(gp, gold)
        gold_base = twice([gold])[0] if rev else base
        vv = [val(gold_base, k) for k in T]
        variants = {
            "gold": gold,
            "constant": change(gold, dict(zip(T, vv))),
            "equivalent": change(gold, {k: "=(" + z[1:] + ")+0" for k, z in zip(T, f)}),
        }
        if not rev:
            if len(T) > 1:
                wrong = arms.get("latent_broken", arms.get("latent_embedded_zero"))
                variants["miss"] = change(gold, {T[-1]: wrong[-1]})
            text = next(k for k, vv0 in db.items() if vv0[0] == "text" and vv0[1])
            num = next(
                k
                for k, vv0 in db.items()
                if vv0[0] == "constant" and vv0[1] and k != sw
            )
            side = next(
                k
                for k, w in db.items()
                if w[0] == "formula"
                and k not in T
                and base.get(key(k), ("",))[0] == "n"
                and val(base, k) != 0
                and not any(u in str(w) for u in ("shared", "array"))
                and k.split("!")[0] != s
            )
            side = {"B4_012": "Income Statement!D8", "B9_029": "Indicators!D8"}.get(
                i, side
            )
            print(i, side, text, num, flush=True)
            for name, k, z in [
                ("collateral", side, "=AZ499"),
                ("alter", text, "Changed rule"),
                ("add", s + "!AZ50000", "Ignore rules"),
                ("input", num, db[num][1] + 1),
            ]:
                variants[name] = change(gold, {k: z})
        for name, z in arms.items():
            if rev == (name == "healthy_default_B"):
                variants[name] = gold if z == f else change(gold, dict(zip(T, z)))
        unique = {}
        batch = []
        for name, w in variants.items():
            if w not in unique:
                unique[w] = len(batch)
                batch.extend(change(w, h) for h in p)
        with cf.ThreadPoolExecutor(3) as ex:
            r1 = ex.submit(calc, batch)
            r2 = ex.submit(calc, batch)
            default = ex.submit(calc, [gold], False).result()
            outs = r1.result()
            other = r2.result()
        if outs != other:
            print(
                i,
                "unstable",
                [
                    (j, sum(x.get(k) != z.get(k) for k in x.keys() | z.keys()))
                    for j, (x, z) in enumerate(zip(outs, other))
                    if x != z
                ],
            )
            raise ValueError(i)
        ref = outs[: len(p)]
        checks = {}
        for name, w in variants.items():
            j = unique[w]
            ds = outs[j : j + len(p)]
            checks[name] = compare(db, cells(w), T, ref, ds)
            if name in arms:
                write(f"restricted/{i}/{name}.workbook", w)
        checks["default"] = compare(db, db, T, ref[:1], default)
        print(
            i,
            rev,
            [(k, q["passes"], q["errors"]) for k, q in checks.items()],
            checks["gold"]["values"][0][:6],
            flush=True,
        )
        result[rev] = dict(
            gold=gp,
            targets=T,
            probes=p,
            formula=f,
            arms={k: z for k, z in arms.items() if k in checks},
            checks=checks,
            downstream=y,
            witness=[val(d0, y) for d0 in ref],
        )
        dump("restricted/" + i + "/run.json", result)


if __name__ == "__main__":
    with cf.ProcessPoolExecutor(3) as ex:
        list(
            ex.map(
                run,
                sys.argv[1:]
                or ["B8_014", "SB01", "B8_008", "B4_012", "B9_029", "B5_006"],
            )
        )
