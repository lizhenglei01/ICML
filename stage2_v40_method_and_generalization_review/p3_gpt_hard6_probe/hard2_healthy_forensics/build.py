from audit import *
import csv


def raw(c):
    v = c.value
    return getattr(v, "__dict__", v)


def js(v):
    return json.dumps(v, ensure_ascii=False, default=str, separators=(",", ":"))


def context(s, c):
    r = c.row
    col = c.column

    def label(v):
        return v.value is not None and (
            v.data_type in ["s", "d"]
            or v.data_type == "f"
            and ("TEXT(" in str(v.value) or "&" in str(v.value))
            or isinstance(v.value, int)
            and 1990 <= v.value <= 2050
        )

    def pick(cells):
        return next(({v.coordinate: raw(v)} for v in cells if label(v)), None)

    row = pick(s.cell(r, j) for j in range(col, 0, -1))
    head = pick(s.cell(j, col) for j in range(r - 1, 0, -1))
    return [row, head]


def evidence():
    d = {}
    for l in (D / "evidence").read_text().splitlines():
        if " " not in l:
            i = l
            continue
        j, t, txt = l.split(" ", 2)
        j = int(j)
        if i == "04" and j >= 15:
            j += 1
        d[f"{i}-{j:02}"] = (t, *txt.split("|"))
    d["04-15"] = ("B", "税率按编号精确查找", "无效编号不再走默认分支")
    return d


def build():
    evid = evidence()
    out = dict(
        human_audit_status="pending",
        public_release="hold",
        model_calls=0,
        network_calls=0,
        engine="LibreOffice 7.3.7.2",
        paired_manifest=sha((P / "SHA256SUMS").read_bytes()),
        books={},
    )
    rows = []
    for i, (_, _, g) in pairs().items():
        a, b, z, x, y = load(i, g)
        q = json.loads((D / (i + ".tmp")).read_text())
        out["books"][i] = q
        q["joint"] = json.loads((D / (i + ".joint")).read_text())
        q["style_only"] = len(
            set(z["edits"]["style"])
            - set(z["edits"]["content"])
            - set(z["edits"]["notes"])
        )
        q["notes_changed"] = len(z["edits"]["notes"])
        q["original_notes"] = {
            s.title + "!" + c.coordinate: c.comment.text
            for s in x
            for c in s._cells.values()
            if c.comment
        }
        q["submission_notes"] = {
            s.title + "!" + c.coordinate: c.comment.text
            for s in y
            for c in s._cells.values()
            if c.comment
        }
        q["original_instructions"] = {
            s.title + "!" + c.coordinate: c.value
            for s in x
            for c in s._cells.values()
            if c.data_type == "s"
            and isinstance(c.value, str)
            and (len(c.value) > 55 or c.value.startswith(("*", "- ", "Note")))
        }
        for h in q["clusters"]:
            s = h["sheet"]
            cs = h["cells"]
            id = h["id"]
            u = x[s]
            v = y[s]
            if id not in evid:
                assert h["name"] == "说明"
            t, pos, neg = evid.get(
                id,
                (
                    "E",
                    "修改标题、拼写或说明，未改变数值对",
                    "文字含义须由制表人确认，不能据此判财务错误",
                ),
            )
            if t == "B" and h["count"]:
                print("REVIEW", id, h["name"], h["count"])
                t = "C"
            h.update(category=t, support=pos, caveat=neg)

            def field(w):
                return js({c: raw(w[c]) for c in cs})

            rows.append(
                dict(
                    id=id,
                    sheet=s,
                    theme=h["name"],
                    size=len(cs),
                    category=t,
                    support=pos,
                    caveat=neg,
                    **{
                        k: h[k]
                        for k in [
                            "count",
                            "numeric",
                            "direct",
                            "overlap",
                            "matched",
                            "ratio",
                            "overlap_ratio",
                        ]
                    },
                    downstream=h["count"] - h["direct"],
                    cells=" ".join(cs),
                    gold=field(u),
                    submission=field(v),
                    gold_row_column=js({c: context(u, u[c]) for c in cs}),
                    gold_comments=js(
                        {c: u[c].comment.text for c in cs if u[c].comment}
                    ),
                    model_comments=js(
                        {c: v[c].comment.text for c in cs if v[c].comment}
                    ),
                    recalc_gold_single_full=js(h["values"]),
                )
            )
        changes = Counter(k for h in q["clusters"] for k in h["changes"])
        q["overlap_summary"] = dict(
            Counter(str(min(2, changes[k])) for k in q["full"]["changes"])
        )
        q["categories"] = dict(Counter(h["category"] for h in q["clusters"]))
        print(
            i,
            q["categories"],
            q["overlap_summary"],
            q["style_only"],
            len(q["original_instructions"]),
        )
        print("joint", [(h["ids"], h["count"], h["matched"]) for h in q["joint"]])
    with (D / "healthy2_clusters.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (D / "isolated_recalc.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1, default=str) + "\n"
    )


if __name__ == "__main__":
    build()
