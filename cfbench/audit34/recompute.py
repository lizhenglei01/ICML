from .common import *


def main():
    hist = list(history())
    with engine() as calc:
        for f in F:
            keys = [target(f)]
            for r, p in hist:
                if r["family"] == f:
                    for x in r["diff"]:
                        k = tuple(x["cell"].rsplit("!", 1))
                        if k not in keys:
                            keys.append(k)
            outputs = {}
            for p in [gold(f)] + [p for r, p in hist if r["family"] == f]:
                h = sha(p)
                if h not in outputs:
                    outputs[h] = calc(p, keys)
            dump(O / (f + ".baseline.json"), dict(keys=keys, outputs=outputs))
            print(f, len(outputs), flush=True)


if __name__ == "__main__":
    main()
