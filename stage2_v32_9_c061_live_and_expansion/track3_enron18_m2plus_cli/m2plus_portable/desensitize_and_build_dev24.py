from auto_discover import *
from openpyxl.worksheet.header_footer import HeaderFooter

SRC = clean = None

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
