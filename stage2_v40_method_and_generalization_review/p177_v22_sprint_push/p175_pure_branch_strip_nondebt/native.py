"""Local inventory. Counts are structural leads, never assumed to be valid faults."""

import csv, json, re, hashlib, zipfile
from pathlib import Path
from collections import Counter

from lxml import etree as ET
from openpyxl.utils import coordinate_to_tuple as rc, get_column_letter as col


D = Path(__file__).resolve().parent
P = D.parent
N = next(P.glob("p146_five*"))
M = next(P.glob("p11_mit*"))


def rows(p):
    return list(csv.DictReader(p.open(encoding="utf-8-sig")))


def source(i):
    if i.startswith("W"):
        return next(
            P.glob(
                "p0_external_wtm*/external_source_cache/official/data/*/workbooks/*."
                + i[1:]
                + ".xlsx"
            )
        )
    if i.startswith("N"):
        return N / "harvested_raw" / (i + ".xlsx")
    return (
        P.parents[1]
        / json.loads((M / "private" / (i + ".json")).read_text())["local_file"]
    )


P166 = next(P.glob("p166_multisheet*"))


def index():
    return {
        x["id"]: x
        for x in rows(P166 / "corpus_scan_summary.csv")
        if x["stage"] == "scanned"
    }
