from .protect import *


def main():
    keys = [
        ("Ex 1 - LBO", "F17", "Total Revenue"),
        ("Merger Model", "C10", "Cash Per Share"),
        ("Consolidated P&L", "C5", "Revenue"),
        ("IS,BS,CF", "E19", "Revenue from operations"),
        ("P&L", "C7", "Revenue From Operation"),
        ("Work Sheet", "F47", "Total Revenue (Mn)"),
    ]
    samples = read(O / "samples.json")
    for f, (s, c, label) in zip(F, keys):
        g = gold(f)
        b = book(g)
        k = target(f)
        v = b[s, c]
        p = O / "samples" / f / "amount_labelled.xlsx"
        assert isinstance(v, float)
        convert(g, p, {(s, c): v * 1.01})
        d = examine((b, legacy(g, k), semantic(g)), p, k)
        assert len(d["changes"]) == 1 and d["fp"] and d["current"] == "PROTECTED"
        i = next(
            i
            for i, x in enumerate(samples)
            if x["family"] == f and x["type"] == "amount"
        )
        samples[i] = dict(
            family=f,
            type="amount",
            label=label,
            sha=sha(p),
            original_scope="not_explicit",
            **d
        )
        print(f, label, d["current"], flush=True)
    dump(O / "labelled36.json", samples)


if __name__ == "__main__":
    main()
