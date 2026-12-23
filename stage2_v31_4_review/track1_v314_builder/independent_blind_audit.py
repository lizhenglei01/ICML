"""Read each anonymous audit prompt and its workbook in isolation."""

from pathlib import Path
from collections import defaultdict
import json, re, hashlib, sys
from openpyxl import load_workbook
from openpyxl.formula.translate import Translator, TranslatorError
from openpyxl.formula import Tokenizer


from itertools import groupby


def pattern(c):
    if c.data_type != "f":
        return None
    return Translator(c.value, origin=c.coordinate).translate_formula("XFD1048576")


def intervals(line, vertical):
    def group(c):
        if c.data_type != "f" and type(c.value) not in (float, int):
            return None
        if not vertical:
            return ()
        return tuple(
            text.strip()
            for text in (
                c.parent.cell(c.row, col).value
                for col in range(1, c.column)
                if c.parent.cell(c.row, col).data_type in ("s", "inlineStr")
            )
            if isinstance(text, str) and text.strip()
        )

    for heading, chunk in groupby(line, group):
        if heading is not None:
            part = list(chunk)
            if len(part) >= 3:
                yield part


def missing(c, expected):
    if c.value != 0:
        return False
    address = expected.removeprefix("=")
    sheet = c.parent
    if "!" in address:
        tab, address = address.rsplit("!", 1)
        tab = tab.strip("'").replace("''", "'")
        if tab not in sheet.parent.sheetnames:
            return False
        sheet = sheet.parent[tab]
    return bool(
        re.fullmatch(r"\$?[A-Z]{1,3}\$?[1-9]\d*", address)
        and sheet[address].value == "."
    )


def review(w):
    records = []
    count = 0
    for s in w:
        for axis, lines in [("row", s.rows), ("column", s.columns)]:
            for line in lines:
                for part in intervals(line, axis == "column"):
                    count += 1
                    signatures = list(map(pattern, part))
                    peers = defaultdict(list)
                    for i, signature in enumerate(signatures):
                        if signature:
                            peers[signature].append(i)
                    for signature, indices in peers.items():
                        if len(indices) < 2:
                            continue
                        pivot = part[indices[0]]
                        translate = Translator(pivot.value, origin=pivot.coordinate)
                        for j in range(indices[0] + 1, indices[-1]):
                            found = signatures[j]
                            if found == signature:
                                continue
                            c = part[j]
                            try:
                                expected = translate.translate_formula(c.coordinate)
                            except TranslatorError:
                                expected = "#REF!"
                            reason = ""
                            if found and found in (
                                signatures[j - 1],
                                signatures[j + 1],
                            ):
                                reason = "Adjacent matching formulas form another run"
                            elif missing(c, expected):
                                reason = "Zero with a dot at the expected direct source"
                            kind = (
                                "constant"
                                if not found
                                or not any(
                                    t.subtype == "RANGE"
                                    for t in Tokenizer(c.value).items
                                )
                                else (
                                    "SUM range"
                                    if "SUM(" in expected.upper()
                                    else "reference"
                                )
                            )
                            records.append(
                                dict(
                                    cell=s.title + "!" + c.coordinate,
                                    axis=axis,
                                    peers=[part[i].coordinate for i in indices],
                                    actual=c.value,
                                    expected=expected,
                                    reason=reason
                                    or f"Internal {kind} disagrees with matching formulas on both sides",
                                    suspect=not reason,
                                    kind=kind,
                                    position="internal",
                                )
                            )
    return dict(
        intervals=count,
        observations=records,
        suspects=sorted({x["cell"] for x in records if x["suspect"]}),
    )


def run(root):
    if root.name != "public" or root.is_symlink():
        raise ValueError("expected public folder")
    out = {}
    for d in sorted(root.iterdir()):
        if (
            d.is_symlink()
            or any(x.is_symlink() for x in d.iterdir())
            or {x.name for x in d.iterdir()} != {"prompt.txt", "input.xlsx"}
        ):
            raise ValueError("unexpected entry")
        prompt = (d / "prompt.txt").read_bytes()
        if not prompt.startswith(b"Audit ") or b"Inspect this location:" in prompt:
            continue
        if re.search(rb"(?i)\b[A-Z]{1,3}\d+\b|=", prompt):
            raise ValueError("address or expression")
        path = d / "input.xlsx"
        x = review(load_workbook(path))
        out[d.name] = dict(
            x,
            sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            prompt_sha256=hashlib.sha256(prompt).hexdigest(),
        )
    if len(out) != 12:
        raise ValueError(len(out))
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
