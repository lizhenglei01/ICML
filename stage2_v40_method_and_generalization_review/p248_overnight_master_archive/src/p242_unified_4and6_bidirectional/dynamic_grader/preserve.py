"""Compare presentation and annotations independently from the value gate."""

from probes import *
from functools import lru_cache


def presentation(raw):
    w = book(raw)
    styles = {}
    d = {}
    for s in w:
        for c in s._cells.values():
            k = s.title + "!" + c.coordinate
            if c.has_style:
                sid = c.style_id
                if sid not in styles:
                    styles[sid] = tuple(
                        str(getattr(c, n))
                        for n in (
                            "font",
                            "fill",
                            "border",
                            "alignment",
                            "number_format",
                            "protection",
                            "quotePrefix",
                        )
                    )
                d[k, "style"] = styles[sid]
            if getattr(c, "comment", None):
                d[k, "note"] = (c.comment.author, c.comment.text)
            if getattr(c, "hyperlink", None):
                d[k, "link"] = str(vars(c.hyperlink))
        for dims in (s.row_dimensions, s.column_dimensions):
            for k, a in dims.items():
                props = tuple(
                    (n, getattr(a, n, None))
                    for n in ("height", "width", "hidden", "outlineLevel", "collapsed")
                )
                d[(s.title, k), "dimension"] = props
    return d


def difference(x, y, allowed):
    return next(
        (
            str(k)
            for k in sorted(x.keys() | y.keys(), key=str)
            if k[0] not in allowed and x.get(k) != y.get(k)
        ),
        None,
    )


@lru_cache(10)
def cached(path):
    return presentation((P / path).read_bytes())


def check(r):
    t = r["task"]
    a = r["arm"]
    z = load(HERE / "private" / (t + ".json"))
    x = cached(r["input_path"])
    y = cached(r["output_path"])
    return dict(
        task=t,
        model=r["model"],
        arm=a,
        change=difference(x, y, set() if a == "H" else set(z["targets"])),
    )


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor

    rs = [
        r
        for r in rows("p239*/slots.csv")
        if r["role"] == "main" and r["unified"] == "review"
    ]
    with ProcessPoolExecutor(3) as pool:
        with (HERE / "presentation.csv").open("w") as f:
            for i, z in enumerate(pool.map(check, rs, chunksize=4)):
                if i == 0:
                    w = csv.DictWriter(f, z)
                    w.writeheader()
                w.writerow(z)
                f.flush()
