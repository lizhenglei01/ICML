"""Extra historical fixed intervention (one probe; formula precedent not in root domain)."""

from .search import *


def one(f):
    g, k, b, _, _, _, fixed = dep.prepare("old" + f)
    u = spec()["families"][f]
    with engine() as calc:

        def run(src, e=None):
            z = b[fixed] if src == g else book(src)[fixed]
            patch = {fixed: "=(" + z[1:] + ")*1.01" if isinstance(z, str) else z * 1.01}
            if e:
                patch[k] = e
            return calc(src, [k], changes=patch)

        ref = run(g)
        results = [run(g, e) for e in u["test"] + u["equivalent"]] + [
            run(p) for r, p in history() if r["family"] == f
        ]
        dump(O / (f + ".fixed.json"), dict(address=fixed, ref=ref, rows=results))
        print(f, len(results), flush=True)


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as ex:
        list(ex.map(one, F))
