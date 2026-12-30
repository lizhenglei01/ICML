from pack import *


def alt(i, f, g):
    x = g[1:]
    if i == "E16":
        return f.replace(">=", ">")
    if i == "B4_017":
        return "=MIN(Statements!$E$35," + x + ")"
    if i == "B10_008":
        return "=MIN('2. Control Panel'!$L$34," + x + ")"
    if i == "V01":
        return "=$H$42/5"
    if i == "B5_027":
        return "=-MAX(0,-(" + x + "))"
    return ("=-ABS(" if i in ("E14", "B4_020") else "=ABS(") + x + ")"


def run(books):
    with tempfile.TemporaryDirectory(prefix="p178-test-") as td:
        jobs = {}
        for v in (3, 2, 1, 0):
            for i in [*cases, *beacons]:
                f, g, size, ff, gg, driver, orig = books[i, v]
                s, p = driver.rsplit("!", 1)
                test = "'" + s + "'!" + p
                seen = [get(read(books[i, u][0]), driver).value for u in range(3)]
                cond = (
                    "OR("
                    + ",".join("ABS(" + test + "-(" + repr(x) + "))<1E-9" for x in seen)
                    + ")"
                )
                variants = {
                    "F": f,
                    "G": g,
                    "equivalent": patch(
                        g, {k: "=(" + x[1:] + ")+0" for k, x in ff.items()}
                    ),
                    "wrong": patch(g, {k: alt(i, x, gg[k]) for k, x in ff.items()}),
                    "overfit": patch(
                        g,
                        {
                            k: "=IF(" + cond + "," + x[1:] + "," + gg[k][1:] + ")"
                            for k, x in ff.items()
                        },
                    ),
                    "constant_zero": patch(g, {k: "=0" for k in ff}),
                    "last_only": patch(g, {list(ff)[-1]: list(ff.values())[-1]}),
                }
                if orig:
                    variants.update(hidden_F=orig[0], hidden_G=orig[1])
                for m, b in variants.items():
                    name = i + "-" + str(v) + "-" + m
                    file = Path(td) / (name + ".xlsx")
                    file.write_bytes(b)
                    jobs[name] = [str(file), size]
        print("LO parallel", len(jobs), flush=True)
        with ThreadPoolExecutor(2) as pool:
            a, b = pool.map(calc, [jobs, jobs])
        assert a == b, [
            (k, next((j, a[k][j], b[k][j]) for j in a[k] if a[k][j] != b[k][j]))
            for k in a
            if a[k] != b[k]
        ][:3]
        assert not residual()
        return a
