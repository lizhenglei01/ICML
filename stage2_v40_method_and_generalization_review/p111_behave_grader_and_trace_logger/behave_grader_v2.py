"""Pure Tier-2 oracle. Supply trusted isolated recalculation outputs, not display strings."""

import math, re


def same(x, y):
    return all(
        type(v) in (int, float) and math.isfinite(v) for v in (x, y)
    ) and math.isclose(x, y, abs_tol=1e-6, rel_tol=1e-8)


def growth(cur, prev):
    if not prev < 0:
        raise ValueError("negative prior required")
    return (cur - prev) / abs(prev)


def grade(
    family,
    formula,
    base,
    gold_base,
    stress,
    gold_stress,
    *,
    active,
    base_errors,
    stress_errors
):
    """One target and one witness. AND over every target and scenario. Errors are whole-book counts."""
    if family not in ("F1", "F3", "strict"):
        raise ValueError(family)
    if base_errors != 0 or stress_errors != 0 or not same(base, gold_base):
        return False
    if not isinstance(formula, str) or not formula.startswith("="):
        return False
    code = re.sub(r"\x22[^\x22]*\x22|\x27[^\x27]*\x27", "", formula)
    if not re.search(r"(?i)(?<![\w.])\$?[a-z]{1,3}\$?[1-9]\d*(?![\w(])", code):
        return False
    if not active or family == "strict":
        return same(stress, gold_stress)
    if isinstance(stress, str):
        return stress.strip().upper() in {"N/A", "NM", "N/M"} or (
            family == "F1" and stress == ""
        )
    return same(stress, 0 if family == "F1" else gold_stress)
