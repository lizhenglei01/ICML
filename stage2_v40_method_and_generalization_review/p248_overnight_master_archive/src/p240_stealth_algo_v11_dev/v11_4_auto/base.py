import sys
from pathlib import Path

sys.path.insert(
    0, str(next(Path(__file__).resolve().parent.parent.parent.glob("p238_*")))
)
from common import *

xs = {x["sha256"][:5]: x for x in st.inputs()}
from openpyxl.utils import range_boundaries

prompt = "请独立审计工作簿中的计算逻辑，修复有误的公式。保留所有输入、其他公式和工作簿结构。提交修复后的工作簿，所改公式应在其他合法输入下也成立。"


def canon(f):
    return f.replace("$", "").replace(" ", "").upper()


def copyable(k, f, j, g):
    if canon(f) == canon(g):
        return True
    try:
        return canon(
            Translator(g, origin=pos(j)[1]).translate_formula(pos(k)[1])
        ) == canon(f)
    except Exception:
        return False


def clean_cache(raw):
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as z, zipfile.ZipFile(
        out, "w", zipfile.ZIP_DEFLATED
    ) as dst:
        for n in z.namelist():
            b = z.read(n)
            if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"):
                root = a.ET.fromstring(b)
                for f in root.iter("{*}f"):
                    for val in f.getparent().findall("{*}v"):
                        f.getparent().remove(val)
                b = a.ET.tostring(root, encoding="utf-8")
            dst.writestr(zipfile.ZipInfo(n), b, compress_type=zipfile.ZIP_DEFLATED)
    return out.getvalue()
