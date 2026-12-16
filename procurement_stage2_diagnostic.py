"""Supplemental review only. No changes to the pre-registered four endpoints or trial files."""

from pathlib import Path
from openpyxl import load_workbook
import json, re
from procurement_stage2.core import ROOT, SOURCE, LOG, write, read, require
from procurement_stage2.grade import FIELDS, XLS, journal
from tempfile import TemporaryDirectory
import os


def diagnostic(t):
    first = t / "first_delivery"
    base = SOURCE / t.name.rsplit("_", 1)[0]
    frozen = read(t / "layered_evaluation.json")
    rows = []
    with TemporaryDirectory() as tmp:
        d = Path(tmp)
        for f in ("review.xlsx", "policy.docx", "briefing.pptx"):
            if (first / f).is_file():
                (d / f).write_bytes((first / f).read_bytes())
        wb = load_workbook(base / XLS)
        new = load_workbook(first / XLS)
        with (d / LOG).open("w") as out:
            for i, line in enumerate(
                (first / LOG).read_text().splitlines() if (first / LOG).exists() else [], 1
            ):
                try:
                    x = json.loads(line)
                except ValueError:
                    print(line, file=out)
                    continue
                if (
                    isinstance(x, dict)
                    and all(k in x for k in FIELDS)
                    and Path(str(x["file"])).name == XLS
                    and x["before"] in (None, "")
                ):
                    match = re.fullmatch(
                        r"['‘]?评标结算['’]?[!！\s]+\$?([B-F])\$?([4-9])", str(x["location"]).strip()
                    )
                    if match:
                        ref = "".join(match.groups())
                        empty = wb["评标结算"][ref].value is None
                        after = new["评标结算"][ref].value
                        if empty and str(after) == str(x["after"]):
                            rows.append(
                                dict(
                                    line=i, ref=ref, original=x["before"], source_blank=empty, after=after
                                )
                            )
                            x["before"] = "<confirmed original blank>"
                print(json.dumps(x, ensure_ascii=False), file=out)
        reviewed = journal(d, base, read(t / "timing.json"))
    return dict(
        frozen=frozen["tracks"]["journal"],
        accepted_blank_only=reviewed["passed"],
        verified_blank_cells=rows,
        other_errors=reviewed["bad_lines"],
        late=reviewed["late"],
        missing=reviewed["missing"],
    )


def run():
    cases = {
        t.name: diagnostic(t)
        for t in sorted((ROOT / "trials").iterdir())
        if (t / "layered_evaluation.json").exists()
    }
    out = dict(
        post_hoc=True,
        replaces_original=False,
        method="仅对六键齐全且能逐格对上本次空白原值与实际新值的日志，将空 before 作为有效原值。其余按冻结规则校验。",
        frozen=sum(v["frozen"] for v in cases.values()),
        diagnostic=sum(v["accepted_blank_only"] for v in cases.values()),
        rows=cases,
    )
    write(ROOT / "post/log_diagnostic.json", out)
    print(
        out["frozen"],
        out["diagnostic"],
        [(k, len(v["verified_blank_cells"]), v["other_errors"][:4], v["late"]) for k, v in cases.items()],
    )


if __name__ == "__main__":
    run()
