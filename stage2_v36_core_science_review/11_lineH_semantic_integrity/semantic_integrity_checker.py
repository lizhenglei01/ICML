"""Content-only structural screen. Never return raw workbook text."""

import re
from collections import Counter
from openpyxl import load_workbook
from openpyxl.formula.translate import Translator, TranslatorError
from openpyxl.formula.tokenizer import Tokenizer

FIELDS = (
    "date_or_period_missing",
    "unit_missing",
    "business_definition_missing",
    "sign_convention_missing",
    "cross_sheet_context_lost",
    "multiple_valid_definitions",
)


def check_workbook_c_slot(wb_path, target_sheet, target_cell, prompt_text):
    book = load_workbook(wb_path, keep_links=False)
    sheet = book[target_sheet]
    t = sheet[target_cell]
    assert t.value is None
    r, c = t.row, t.column

    def label(x):
        return str(x.value).lower() if x.data_type in ("s", "d") and x.value else ""

    cells = [x for x in sheet._cells.values() if x.value is not None]
    row = " ".join(filter(None, (label(x) for x in cells if x.row == r)))
    headers = " ".join(
        filter(
            None,
            (label(x) for x in cells if x.row < r and (x.column == c or x.row <= 4)),
        )
    )
    near = [x for x in cells if abs(x.row - r) <= 6]
    context = " ".join(label(x) for x in near) + " " + headers
    focus = row + " " + headers + " " + prompt_text.lower()
    peers = Counter()
    broken = links = unlabelled = 0
    feedback = False
    for x in near:
        if x.data_type != "f":
            continue
        if "#REF!" in x.value:
            broken += 1
        refs = [
            a.value.replace("$", "")
            for a in Tokenizer(x.value).items
            if a.subtype == "RANGE"
        ]
        if t.coordinate in refs:
            feedback |= x.row == r
            continue
        if x.row == r or x.column == c:
            try:
                f = Translator(x.value, origin=x.coordinate).translate_formula(
                    t.coordinate
                )
                peers[(x.row == r, f)] += 1
            except (TranslatorError, ValueError):
                pass
        for ref in refs:
            if "!" not in ref:
                continue
            links += 1
            name, addr = ref.rsplit("!", 1)
            name = name.strip("'").replace("''", "'")
            if name not in book.sheetnames:
                broken += 1
                continue
            if not re.fullmatch("[A-Z]+[0-9]+", addr):
                continue
            src = book[name]
            dep = src[addr]
            if dep.value is None:
                broken += 1
            if not any(label(src.cell(dep.row, j)) for j in range(1, dep.column)):
                unlabelled += 1
    peer = max(peers.values(), default=0) >= 2

    def has(pattern, s):
        return bool(re.search(pattern, s))

    dates = has(
        r"(?:19|20)\d\d|year\s*\d|fy\s*\d|q[1-4]|\d+\s*(?:months|years|mths|meses|años)",
        headers,
    )
    temporal = feedback or has(
        r"growth|cagr|change|discount|terminal|crecimiento|descuento|forecast|yoy|fcff|npv|irr",
        focus,
    )
    period = temporal and not dates
    unit = not has(
        r"[%€£¥$]|million|millones|shares|acciones|ratio|days|cagr|multiple|múltiplo|ebitda\b.*[/]|ev\s*/|usd|eur|\brs\.",
        row + " " + headers + " " + t.number_format.lower(),
    )
    multiple = has("multiple|múltiplo|valuation|valoración", row)
    terminal = has("terminal", row) and has("/|ratio|share|weight", row)
    definition = (
        not (row or headers.strip())
        or (multiple and not has(r"ev\s*/|p/e|price to", context))
        or (
            terminal
            and not has("present value|valor actual|discounted|descontado", row)
        )
        or (feedback and not headers.strip())
    )
    sign = (
        has(
            "debt|deuda|cash|capex|pasivos|arrendamiento|liabilit|expenditure",
            row if not multiple else context,
        )
        and not peer
        and not has(
            r"\([+−-]\)|less:|subtract|se resta|deduct|negative|outflow", context
        )
    )
    lost = bool(
        broken
        or unlabelled
        or (
            not peer
            and not dates
            and (
                feedback or (len(book.worksheets) > 1 and not links and len(cells) < 4)
            )
        )
        or (multiple and definition and not peer)
    )
    ambiguity = not peer and (
        definition or (period and not headers.strip()) or (sign and multiple)
    )
    flags = list(map(bool, [period, unit, definition, sign, lost, ambiguity]))
    reasons = [
        "No dated header for time-sensitive metric",
        "No explicit unit in row, headers or format",
        "Basis or metric label underspecified",
        "No local sign convention or consistent peers",
        "Broken or unlabeled source or missing comparison context",
        "No consistent peers to resolve competing bases",
    ]
    return dict(
        zip(FIELDS, flags),
        semantic_risk_flag=any(flags[2:]) or period,
        defects=sum(flags),
        retained=6 - sum(flags),
        explanation=" | ".join(s for s, b in zip(reasons, flags) if b)
        or "No structural warning",
        translated_peer=peer,
        cross_links=links,
        unlabelled_inputs=unlabelled,
    )
