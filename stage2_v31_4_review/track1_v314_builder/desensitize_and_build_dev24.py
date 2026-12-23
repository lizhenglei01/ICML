from auto_discover import *
from openpyxl.worksheet.header_footer import HeaderFooter

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "frozen_dev24"
SRC = ROOT.parent / "v31_unknown_builder_upgraded" / "private"
import json
ALIASES = json.loads((ROOT / "local_aliases.json").read_text(encoding="utf-8"))
names = [v for vs in ALIASES.values() for v in vs]


def clean(x):
    for new, vs in ALIASES.items():
        for old in vs:
            x = re.sub(re.escape(old), new, x, flags=re.I)
    return x


def save(p, x):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        json.dumps(x, indent=2, ensure_ascii=False, allow_nan=False, default=str)
    )


def sanitize(fid):
    b = (SRC / (fid + ".xlsx")).read_bytes()
    w = read(b)
    nums = {}
    for s in w:
        s.title = clean(s.title)
        s._images = []
        s._charts = []
        s.HeaderFooter = HeaderFooter()
        for c in list(s._cells.values()):
            if c.data_type in ("s", "f") and isinstance(c.value, str):
                typ = c.data_type
                c.value = clean(c.value)
                c.data_type = typ
            if c.comment:
                c.comment.text = clean(c.comment.text)
            if num(c.value):
                nums[key(c)] = c.value
    for d in w.defined_names.values():
        d.attr_text = clean(d.attr_text)
    out = patch(pack(w), nums)
    # Retain XML note shapes in a separate part, with matching relations.
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(out)) as src, zipfile.ZipFile(buf, "w") as z:
        for n in src.namelist():
            data = src.read(n).replace(
                b"drawings/commentsDrawing", b"notes/commentsDrawing"
            )
            z.writestr(
                zipfile.ZipInfo(
                    n.replace("drawings/commentsDrawing", "notes/commentsDrawing")
                ),
                data,
                zipfile.ZIP_DEFLATED,
            )
    out = buf.getvalue()
    clone = read(out)
    assert [
        (key(c), c.value, c.data_type, c.number_format, c.comment and c.comment.text)
        for c in cells(w)
    ] == [
        (key(c), c.value, c.data_type, c.number_format, c.comment and c.comment.text)
        for c in cells(clone)
    ]
    return out


def main():
    import sys

    if not set(sys.argv[1:]) <= set("124"):
        raise ValueError("Only development families 1, 2 and 4")
    save(DATA / "company_names.json", names)
    for i in "124":
        if len(sys.argv) > 1 and i not in sys.argv[1:]:
            continue
        fid = "dev_0" + i
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / (fid + ".xlsx")
            path.write_bytes(sanitize(fid))
            r, products = discover_and_build(
                path, dict(local_development_authorized=True), 731
            )
        save(ROOT / (fid + "_build.json"), r)
        print(
            fid,
            r.get("reject"),
            r.get("operator"),
            r.get("h_preexisting_violations"),
            flush=True,
        )
        if set(products) != {"Astar", "B"}:
            raise RuntimeError(r.get("reject"))
        for src, (m, states) in products.items():
            m.update(family=fid, source=src, files={})
            for arm, (b, t) in states.items():
                folder = (
                    DATA / "public" / digest(f"313-{fid}-{src}-{arm}".encode())[:20]
                )
                folder.mkdir(parents=True, exist_ok=True)
                (folder / "input.xlsx").write_bytes(b)
                (folder / "prompt.txt").write_bytes(t)
                m["files"][arm] = dict(
                    folder=str(folder.relative_to(DATA)),
                    input_hash=digest(b),
                    prompt_hash=digest(t),
                )
            save(DATA / "private" / fid / src / "key.json", m)


if __name__ == "__main__":
    main()
