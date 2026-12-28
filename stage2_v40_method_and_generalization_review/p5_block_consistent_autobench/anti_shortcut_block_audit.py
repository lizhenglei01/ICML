import io
from openpyxl import load_workbook
from block_generator import formulas, signature, values
from anti_shortcut_audit import audit


def scan(book, recalculated, targets, blocks):
    fs = formulas(load_workbook(io.BytesIO(book), keep_links=False))
    nums, errors = recalculated
    result = audit(fs, nums, errors, targets)
    result["H3_hits"] = result["H3_tp"]
    result["targets"] = len(targets)
    for b in blocks:
        assert len({signature(k, fs[k]) for k in b["edits"]}) == 1
    assert not errors and not result["H2_hits"]
    assert result["H3_hits"] == (1 if len(targets) == 1 else 0)
    return result
