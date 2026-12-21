from .common import *


def inspect(p):
    with zipfile.ZipFile(p) as z:
        names = z.namelist()
        assert len(names) == len(set(names)) and not z.testzip()
        extras = [
            n
            for n in names
            if re.search(
                "externalLinks|vbaProject|customXml|comments|calcChain", n, re.I
            )
        ]
        xml = [z.read(n) for n in names if n.endswith((".xml", ".rels"))]
        markers = [
            v
            for v in [
                "target.json",
                "/private/",
                "gold.xlsx",
                "/mnt/",
                "/home/",
                "_crossref",
                "_hardcode",
                "_double",
            ]
            if any(v.encode() in b for b in xml)
        ]
        cached = 0
        for n in sheets(z).values():
            t = E.fromstring(z.read(n))
            cached += sum(
                bool(c.findtext(NS + "v"))
                for c in t.iter(NS + "c")
                if c.find(NS + "f") is not None
            )
        return dict(markers=markers, parts=extras, formula_caches=cached)


def main():
    report = []
    for f in F:
        base = book(gold(f))
        key = target(f)
        for arm in arms:
            pub = V / (f + "_" + arm) / "public"
            p = pub / "input/model.xlsx"
            assert sorted(
                str(x.relative_to(pub)) for x in pub.rglob("*") if x.is_file()
            ) == ["TASK.md", "input/model.xlsx"]
            x = book(p)
            delta = {k for k in x.keys() | base.keys() if x.get(k) != base.get(k)}
            assert delta == {key}
            report.append(
                dict(
                    family=f,
                    arm=arm,
                    input=sha(p),
                    gold=sha(gold(f)),
                    prompt=sha(pub / "TASK.md"),
                    **inspect(p)
                )
            )
    assert len({x["prompt"] for x in report}) == 1
    actual = []
    for r, p in history():
        a = p.parents[1]
        pub = a / "input/model.xlsx"
        base = (
            gold(r["family"])
            if r["condition"] == "H"
            else V / (r["family"] + "_" + r["kind"]) / "public/input/model.xlsx"
        )
        actual.append(
            dict(
                case=str(p.relative_to(D)),
                hash=sha(p),
                input_match=sha(base) == sha(pub) if pub.exists() else None,
                prompt=(
                    (a / "TASK.md").read_text() if (a / "TASK.md").exists() else None
                ),
            )
        )
    assert len(actual) == 90
    dump(O / "leaks.json", dict(cases=report, actual=actual))
    print(
        len(report),
        sum(bool(r["markers"]) for r in report),
        collections.Counter(x["input_match"] for x in actual),
        [
            (r["family"], r["arm"], r["parts"], r["formula_caches"])
            for r in report
            if r["parts"] or r["formula_caches"]
        ][:3],
    )


if __name__ == "__main__":
    main()
