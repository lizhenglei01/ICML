"""Formal Five-Gate Anti-Leak & Normal-Business-Stress Benchmark Builder Engine (P146).

Implements all five publication-grade gates for automatic spreadsheet benchmark construction:
  Gate 1 (True Accounting Hard-Conservation):
      Rejects #DIV/0!, bare division / IFERROR guards, -100% shutdown / zero-denominator stress,
      and disputed statistical/convention items. Keeps only indisputable accounting hard bounds
      (non-negative debt/revolver/cash/NOL/tax-credit/Net PPE/inventory, accum depr <= gross,
      positive-profit tax / no negative tax on operating loss, subset <= superset / occupancy <= 100%).
  Gate 2 (Normal Business Stress Magnitude):
      Blocks extreme/unrealistic multipliers (60m->1m useful life, >3x amplification, -100% shutdown,
      10x equity injection, etc.). Permits only realistic business stress magnitudes and explicitly
      classifies risk tier (NORMAL_BUSINESS vs MODERATE_ACCELERATED vs EXTREME_STRESS_MAGNITUDE).
  Gate 3 (Zero Local Structure / Text Leak):
      Enforces same_row_guard_leak == 0 (whole-row synchronized stripping),
      intra_cell_clamp_retained == 0 (no partial MIN/MAX/IF asymmetry inside targets),
      explicit_text_or_checks_rule == 0 (no cell comments / Checks rules / explicit text hints),
      and flags peer/complementary guard leaks on the same sheet.
  Gate 4 (Zero Equivalence Syntax Fingerprint & Cache Hygiene):
      Enforces outer_parens == 0, extra_spaces == 0, lowercase_func == 0 on target formulas,
      plus full-workbook consistent XML <v> formula cache clearing/recalculation hygiene.
  Gate 5 (LO 7.3.7.2 Dual-Process Deterministic Recalc + DataTable-Safe Tolerance Verification):
      Delegates to score_v2_datatable_safe.py for dual-process LibreOffice 7.3.7.2 recalculation,
      base-case parity (<=1e-9), undeniable stress witness violation, and DataTable-safe self-tests.

Supports:
  - Path A1: Whole-row clean accounting guardrail stripping with AST paren cleaning
  - Path B1: Native human formula true accounting hard-conservation defect discovery
  - Gate-by-gate ablation auditing on any candidate pool (including existing 186-book corpus).
"""
import collections
import io
import json
import math
import re
import sys
import warnings
import zipfile
from dataclasses import dataclass
from pathlib import Path

from lxml import etree as ET
import openpyxl
from openpyxl.formula.tokenizer import Tokenizer
from openpyxl.utils import column_index_from_string, coordinate_to_tuple, get_column_letter

sys.dont_write_bytecode = True
warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl")

D = Path(__file__).resolve().parent
if str(D) not in sys.path:
    sys.path.insert(0, str(D))

import score_v2_datatable_safe as sc

from openpyxl.xml.constants import SHEET_MAIN_NS as NS_MAIN, REL_NS as NS_REL, PKG_REL_NS as NS_PKG
N = "{" + NS_MAIN + "}"

# =============================================================================
# GATE 1: True Accounting Hard-Conservation Whitelist & Rejections
# =============================================================================

TRUE_ACCOUNTING_CATEGORIES = {
    # Debt / Revolver / Cash / Financing conservation
    "debt_balance_nonneg",
    "debt_repayment_cap",
    "debt_cash_sweep_cap",
    "new_borrowing_nonneg",
    "revolver_balance_nonneg",
    "revolver_repayment_nonneg",
    "cash_balance_nonneg",
    "cash_sweep_nonneg",
    "funding_need_nonneg_1B",
    "min_cash_covenant_1B",
    "equity_contribution_cap",
    "equity_limited_liability_floor_1B",
    "debt_to_capex_cap_1B",
    "waterfall_dist_nonneg",
    "recovery_rate_nonneg",
    # Fixed Assets / Intangibles / Depreciation & Amortization
    "net_ppe_nonneg",
    "accum_depr_cap",
    "intangible_amort_cap",
    "goodwill_net_asset_floor_1B",
    # Tax / NOL / Loss shields
    "nol_balance_nonneg",
    "nol_utilization_cap",
    "tax_credit_cap",
    "positive_profit_tax",
    "positive_profit_tax_1B",
    "no_tax_loss_shield_1B",
    "mortgage_interest_deduct_cap",
    # Operational physical / subset conservation
    "subset_exceeds_superset",
    "subset_count_cap",
    "occupancy_rate_cap_100pct",
    "inventory_nonneg",
    "rolling_window_nonneg",
    "variable_rent_threshold_1B",
    "bounded_cagr_rule_1B",
    "horizon_dividend_rule_1B",
}

GATE1_REJECT_PATTERNS = re.compile(
    r"(?i)(div0|div/0|iferror|shutdown|zero_denom|abs_sign|cond_agg|conditional_positive_average)"
)


def evaluate_gate1(semantic_category: str, source_tier: str = "", stress_desc: str = "", has_div0_error: bool = False):
    """Gate 1: True Accounting Hard-Conservation Gate."""
    cat = (semantic_category or "").strip()
    tier = (source_tier or "").strip()
    sdesc = (stress_desc or "").strip()
    if has_div0_error:
        return False, "reject_div0_runtime_error"
    if GATE1_REJECT_PATTERNS.search(cat) or GATE1_REJECT_PATTERNS.search(tier):
        return False, f"reject_non_conservation_or_div0:{tier or cat}"
    if re.search(r"(?i)(shutdown|minus100pct|zero_denominator|-100%)", sdesc):
        return False, "reject_shutdown_or_zero_denominator"
    if cat not in TRUE_ACCOUNTING_CATEGORIES:
        return False, f"reject_unlisted_category:{cat}"
    return True, "pass_true_accounting_conservation"


# =============================================================================
# GATE 2: Normal Business Stress Magnitude Gate
# =============================================================================

def classify_stress_perturbation(label: str, orig_val: float, stress_val: float):
    """Classify a single numeric input perturbation under Gate 2 commercial realism rules.

    Returns (tier, passed_gate2, reason):
      tier in {NORMAL_BUSINESS, MODERATE_ACCELERATED, EXTREME_STRESS_MAGNITUDE, SHUTDOWN_OR_ZERO_DENOM}
    """
    lbl = (label or "").lower()
    if not (isinstance(orig_val, (int, float)) and isinstance(stress_val, (int, float))):
        return "EXTREME_STRESS_MAGNITUDE", False, "non_numeric_perturbation"

    # Reject -100% revenue/sales/volume shutdown
    if re.search(r"growth|rev|sales|volume|unit|price|demand|traffic", lbl):
        if stress_val <= -0.99 or (orig_val > 0 and stress_val == 0 and not re.search(r"capex|capital\s*exp|additions|reinvest|new\s*invest|bonus|dividend", lbl)):
            return "SHUTDOWN_OR_ZERO_DENOM", False, "reject_revenue_or_volume_shutdown"

    # Capex freeze = 0% is a classic standard corporate stress scenario
    if re.search(r"capex|capital\s*exp|pp&e\s*add|additions|investment\s*rate", lbl) and stress_val == 0:
        return "NORMAL_BUSINESS", True, "capex_freeze_0pct"

    # Useful life / loan term shortening: 40%-60% reduction (new/orig in [0.35, 0.70]) is normal
    if re.search(r"useful\s*life|life|term|tenor|maturity|months|years|period|amort.*period|depr.*period", lbl):
        if orig_val > 0 and stress_val > 0:
            ratio = stress_val / orig_val
            if ratio < 0.30:
                return "EXTREME_STRESS_MAGNITUDE", False, f"reject_extreme_life_collapse:{orig_val}->{stress_val}"
            if ratio <= 0.75:
                return "NORMAL_BUSINESS", True, f"normal_life_shortening:{orig_val}->{stress_val}"
            if ratio <= 2.0:
                return "NORMAL_BUSINESS", True, f"normal_term_shift:{orig_val}->{stress_val}"
            return "EXTREME_STRESS_MAGNITUDE", False, f"reject_extreme_term_ratio:{ratio:.2f}x"
        if stress_val <= 0:
            return "EXTREME_STRESS_MAGNITUDE", False, "reject_nonpositive_life_or_term"

    # Toggle switch (0 -> 1 or 1 -> 0)
    if orig_val in (0, 1) and stress_val in (0, 1) and orig_val != stress_val and re.search(r"toggle|switch|flag|enable|sweep|revolver|on/off", lbl):
        return "NORMAL_BUSINESS", True, "policy_toggle"

    # Growth / margin / cost percentage shift
    if re.search(r"margin|ebit|ebitda|cost|opex|cogs|sg&a|expense|staff|salary|growth|rate|pct|%|ratio", lbl) and abs(orig_val) <= 1.5 and abs(stress_val) <= 1.5:
        delta = abs(stress_val - orig_val)
        if re.search(r"growth", lbl) and stress_val <= -0.45:
            return "EXTREME_STRESS_MAGNITUDE", False, f"reject_extreme_growth_drop:{orig_val:.2%}->{stress_val:.2%}"
        if re.search(r"depr|amort|repay|paydown|sweep|prepay", lbl):
            if orig_val > 0:
                mult = stress_val / orig_val
                if mult > 3.05:
                    return "EXTREME_STRESS_MAGNITUDE", False, f"reject_extreme_rate_mult:{mult:.2f}x"
                if mult > 2.5:
                    return "MODERATE_ACCELERATED", True, f"moderate_rate_mult:{mult:.2f}x"
                return "NORMAL_BUSINESS", True, f"normal_rate_shift:{mult:.2f}x"
            elif 0 < stress_val <= 0.30:
                return "NORMAL_BUSINESS", True, f"normal_rate_from_zero:{stress_val:.2%}"
            else:
                return "EXTREME_STRESS_MAGNITUDE", False, f"reject_high_rate_from_zero:{stress_val:.2%}"
        if delta <= 0.30:
            return "NORMAL_BUSINESS", True, f"normal_pct_shift:delta={delta:.2%}"
        if delta <= 0.45:
            return "MODERATE_ACCELERATED", True, f"moderate_pct_shift:delta={delta:.2%}"
        return "EXTREME_STRESS_MAGNITUDE", False, f"reject_extreme_pct_shift:delta={delta:.2%}"

    # General positive-to-positive multiplier check
    if orig_val > 0 and stress_val > 0:
        mult = max(stress_val / orig_val, orig_val / stress_val)
        if mult > 3.05:
            return "EXTREME_STRESS_MAGNITUDE", False, f"reject_extreme_mult:{mult:.2f}x"
        if mult > 2.5:
            return "MODERATE_ACCELERATED", True, f"moderate_mult:{mult:.2f}x"
        return "NORMAL_BUSINESS", True, f"normal_mult:{mult:.2f}x"

    # Positive to moderate negative (e.g., operating profit -> operating loss)
    if orig_val > 0 and stress_val < 0:
        ratio = abs(stress_val) / orig_val
        if ratio <= 1.5:
            return "NORMAL_BUSINESS", True, "normal_profit_to_loss"
        return "EXTREME_STRESS_MAGNITUDE", False, f"reject_extreme_sign_flip:{ratio:.2f}x"

    # Negative to negative (e.g., cash outflow / scheduled debt paydown)
    if orig_val < 0 and stress_val < 0:
        mult = max(abs(stress_val) / abs(orig_val), abs(orig_val) / abs(stress_val))
        if mult > 3.05:
            return "EXTREME_STRESS_MAGNITUDE", False, f"reject_extreme_neg_mult:{mult:.2f}x"
        if mult > 2.5:
            return "MODERATE_ACCELERATED", True, f"moderate_neg_mult:{mult:.2f}x"
        return "NORMAL_BUSINESS", True, f"normal_neg_mult:{mult:.2f}x"

    return "MODERATE_ACCELERATED", True, f"general_shift:{orig_val}->{stress_val}"


def evaluate_gate2(stress_rating: str, perturbations=None):
    """Gate 2: Normal Business Stress Magnitude Gate (allows NORMAL_BUSINESS & MODERATE_ACCELERATED; rejects EXTREME & SHUTDOWN)."""
    if perturbations:
        worst_tier = "NORMAL_BUSINESS"
        reasons = []
        rank = {
            "NORMAL_BUSINESS": 0,
            "MODERATE_ACCELERATED": 1,
            "EXTREME_STRESS_MAGNITUDE": 2,
            "SHUTDOWN_OR_ZERO_DENOM": 3,
        }
        for lbl, o_val, s_val in perturbations:
            tier, ok, rsn = classify_stress_perturbation(lbl, o_val, s_val)
            reasons.append(rsn)
            if rank[tier] > rank[worst_tier]:
                worst_tier = tier
        passed = worst_tier in ("NORMAL_BUSINESS", "MODERATE_ACCELERATED")
        return passed, worst_tier, ";".join(reasons)

    sr = (stress_rating or "").strip().upper()
    if sr in ("NORMAL_BUSINESS", "MODERATE_ACCELERATED"):
        return True, sr, f"pass_{sr.lower()}"
    return False, sr or "EXTREME_STRESS_MAGNITUDE", f"reject_{sr.lower()}"


# =============================================================================
# AST Formula Parser & Gate 4 Syntax Cleaner / Fingerprint Checker
# =============================================================================

@dataclass
class ASTNode:
    start: int
    end: int
    fn: str
    args: list
    children: list


def parse_formula_ast(formula: str):
    ts = Tokenizer(formula).items

    def rec(start):
        fn = ts[start].value[:-1].upper()
        args = []
        children = []
        a = j = start + 1
        while j < len(ts):
            t = ts[j]
            if t.subtype == "OPEN":
                child = rec(j)
                children.append(child)
                j = child.end
                continue
            if t.subtype == "CLOSE":
                args.append((a, j))
                return ASTNode(start, j + 1, fn, args, children)
            if t.type == "SEP":
                args.append((a, j))
                a = j + 1
            j += 1
        raise ValueError("unclosed_paren")

    roots = []
    j = 0
    while j < len(ts):
        if ts[j].subtype == "OPEN":
            node = rec(j)
            roots.append(node)
            j = node.end
        else:
            j += 1
    return ts, roots


def clean_redundant_parens(formula: str) -> str:
    """Precedence-aware redundant parenthesis removal (zero outer_parens guarantee)."""
    if not isinstance(formula, str) or not formula.startswith("="):
        return formula
    try:
        ts = [t for t in Tokenizer(formula).items if t.type != "WHITE-SPACE"]
    except Exception:
        return formula
    prec = {"^": 5, "*": 4, "/": 4, "+": 3, "-": 3, "&": 2}

    def tree(j):
        items = []
        while j < len(ts):
            t = ts[j]
            j += 1
            if t.subtype == "CLOSE":
                break
            if t.subtype == "OPEN":
                sub_res, j = tree(j)
                items.append((t.type, t.value + sub_res[0] + ")", sub_res[1]))
            else:
                p = prec.get(t.value, 1) if t.type == "OPERATOR-INFIX" else 99
                items.append((t.type, t.value, p))
        out = ""
        for idx, (typ, txt, p) in enumerate(items):
            if typ == "PAREN":
                left = items[idx - 1] if idx > 0 else ("", "", 0)
                right = items[idx + 1] if idx + 1 < len(items) else ("", "", 0)
                lp = left[2] if left[0] == "OPERATOR-INFIX" else 0
                rp = right[2] if right[0] == "OPERATOR-INFIX" else 0
                if p == 99 or (
                    p > lp
                    and p >= rp
                    and right[0] != "OPERATOR-POSTFIX"
                    and (left[0] != "OPERATOR-PREFIX" or p == 4)
                ):
                    txt = txt[1:-1]
            out += txt
        min_p = min([p for t, s, p in items if t == "OPERATOR-INFIX"] + [99])
        return (out, min_p), j

    res = "=" + tree(0)[0][0]
    # Run once more to ensure fixed point
    if res != formula:
        try:
            res2 = clean_redundant_parens(res)
            return res2
        except Exception:
            return res
    return res


def check_formula_syntax_fingerprints(target_formulas: dict, sheet_peer_formulas: list = None):
    """Gate 4 formula-level check: outer_parens, extra_spaces, lowercase_func."""
    outer_parens = 0
    extra_spaces = 0
    lowercase_func = 0

    peer_has_spaces = False
    if sheet_peer_formulas:
        spaced = sum(1 for f in sheet_peer_formulas if isinstance(f, str) and " " in re.sub(r'"[^"]*"', "", f))
        peer_has_spaces = len(sheet_peer_formulas) >= 5 and (spaced / len(sheet_peer_formulas)) >= 0.40

    for k, f in target_formulas.items():
        if not isinstance(f, str) or not f.startswith("="):
            continue
        cleaned = clean_redundant_parens(f)
        if f.count("(") > cleaned.count("("):
            outer_parens += 1
        # Check whitespace outside quoted strings
        stripped_quotes = re.sub(r'"[^"]*"', "", f)
        stripped_sheet_quotes = re.sub(r"'[^']*'", "", stripped_quotes)
        if " " in stripped_sheet_quotes and not peer_has_spaces:
            extra_spaces += 1
        try:
            for tok in Tokenizer(f).items:
                if tok.type == "FUNC" and tok.subtype == "OPEN":
                    fn_name = tok.value[:-1]
                    if fn_name != fn_name.upper():
                        lowercase_func += 1
                        break
        except Exception:
            pass

    return dict(
        outer_parens=outer_parens,
        extra_spaces=extra_spaces,
        lowercase_func=lowercase_func,
        syntax_clean=int(outer_parens == 0 and extra_spaces == 0 and lowercase_func == 0),
    )


def check_xml_cache_hygiene(xlsx_bytes: bytes, target_keys):
    """Gate 4 XML <v> cache consistency check: forbids target-only missing cache side-channel."""
    targets = set(target_keys)
    target_cached = 0
    target_uncached = 0
    other_cached = 0
    other_uncached = 0

    with zipfile.ZipFile(io.BytesIO(xlsx_bytes)) as zf:
        smap = sc.xml_sheet_map(zf)
        for part, title in smap.items():
            if part not in zf.namelist():
                continue
            root = ET.fromstring(zf.read(part))
            for cell in root.iter(f"{N}c"):
                f_el = cell.find(f"{N}f")
                if f_el is None:
                    continue
                v_el = cell.find(f"{N}v")
                has_v = v_el is not None and v_el.text is not None
                k = f"{title}!{cell.get('r')}"
                if k in targets:
                    if has_v:
                        target_cached += 1
                    else:
                        target_uncached += 1
                else:
                    if has_v:
                        other_cached += 1
                    else:
                        other_uncached += 1

    # Side-channel exists if targets have NO cache while >=50% of other formulas DO have cache
    target_only_missing = (
        target_uncached > 0
        and target_cached == 0
        and other_cached > 0
        and other_cached >= other_uncached
    )
    all_cleared = (target_cached == 0 and other_cached == 0)
    all_populated = (target_uncached == 0 and other_uncached == 0)
    return dict(
        target_cached=target_cached,
        target_uncached=target_uncached,
        other_cached=other_cached,
        other_uncached=other_uncached,
        target_only_missing_cache=int(target_only_missing),
        cache_consistent=int(not target_only_missing),
        cache_mode="all_cleared" if all_cleared else ("all_populated" if all_populated else ("target_only_drop_LEAK" if target_only_missing else "mixed")),
    )


# =============================================================================
# GATE 3: Zero Local Structure / Text Leak Gate
# =============================================================================

GUARD_RE = re.compile(r"\b(?:MIN|MAX)\s*\(", re.I)
IF_CLAMP_RE = re.compile(r"\bIF\s*\([^,]+(?:<=?|>=?)[^,]+,", re.I)
EXPLICIT_RULE_RE = re.compile(
    r"(?i)(no negative|must be (?:zero|non-?negative|positive)|cannot (?:be negative|exceed)|"
    r"only (?:on|when|if) positive|positive (?:pbt|ebt|profit|taxable)|floor at 0|cap at|"
    r"cannot go below zero|non-?negative (?:debt|cash|balance|ppe|inventory))"
)


def extract_refs(cell_key: str, formula: str):
    sheet = cell_key.rsplit("!", 1)[0]
    cleaned = re.sub(r'"[^"]*"', "", formula or "")
    out = set()
    # Cross-sheet refs
    for m in re.finditer(r"(?:'((?:[^']|'')+)'|([A-Za-z0-9_.\s]+))!\$?([A-Z]{1,3})\$?(\d+)", cleaned):
        sh = (m.group(1) or m.group(2)).replace("''", "'").strip()
        out.add(f"{sh}!{m.group(3).upper()}{m.group(4)}")
    # Local refs (strip sheet-prefixed first)
    local = re.sub(r"(?:'(?:[^']|'')+'|[A-Za-z0-9_.]+)!\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?", "", cleaned)
    for m in re.finditer(r"(?<![A-Za-z0-9_.!])\$?([A-Z]{1,3})\$?(\d+)(?![A-Za-z0-9_(])", local):
        out.add(f"{sheet}!{m.group(1).upper()}{m.group(2)}")
    return out


def formula_shape(formula: str) -> str:
    return re.sub(r"\d+", "#", (formula or "").upper().replace("$", "").replace(" ", ""))


def row_label(text_cells: dict, cell_key: str) -> str:
    sheet, addr = cell_key.rsplit("!", 1)
    r_num = re.search(r"\d+", addr).group(0)
    parts = []
    for col_idx in range(1, 7):
        v = text_cells.get(f"{sheet}!{get_column_letter(col_idx)}{r_num}")
        if v:
            parts.append(str(v).strip()[:80])
    return " ".join(parts).strip()


def evaluate_gate3_workbook(xlsx_bytes: bytes, target_formulas: dict, orig_formulas: dict = None):
    """Run full structural and textual anti-leak checks (Gate 3) on a candidate workbook."""
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes), keep_links=False)
    formulas = {}
    texts = {}
    comments = {}
    checks_texts = []
    try:
        for s in wb:
            if re.search(r"(?i)answer\s*key|solution", s.title):
                checks_texts.append((f"{s.title}!{get_column_letter(1)}1", "explicit_answer_key_sheet_no negative"))
            is_check_sheet = bool(re.search(r"(?i)check|definit|rule|note|instruct|readme|guide|audit", s.title))
            for c in s._cells.values():
                k = f"{s.title}!{c.coordinate}"
                if c.comment and c.comment.text:
                    comments[k] = c.comment.text
                if c.value is None:
                    continue
                if c.data_type == "f":
                    formulas[k] = getattr(c.value, "text", str(c.value))
                elif isinstance(c.value, str):
                    texts[k] = c.value
                    if is_check_sheet:
                        checks_texts.append((k, c.value))
    finally:
        wb.close()

    t_set = set(target_formulas.keys())
    target_sheets = {k.rsplit("!", 1)[0] for k in t_set}
    target_rows = {(k.rsplit("!", 1)[0], coordinate_to_tuple(k.rsplit("!", 1)[1])[0]) for k in t_set}

    # 1. same_row_guard_leak: any non-target formula cell in same (sheet, row) still holding MIN/MAX/IF guard
    same_row_leaks = []
    for k, f in formulas.items():
        if k in t_set:
            continue
        sh, addr = k.rsplit("!", 1)
        r_idx, _ = coordinate_to_tuple(addr)
        if (sh, r_idx) in target_rows and (GUARD_RE.search(f) or IF_CLAMP_RE.search(f)):
            same_row_leaks.append(k)

    # 2. intra_cell_clamp_retained: any target cell formula still containing MIN/MAX or IF clamp
    intra_clamps = []
    for k, f in target_formulas.items():
        if isinstance(f, str) and (GUARD_RE.search(f) or IF_CLAMP_RE.search(f)):
            intra_clamps.append(k)

    # 3. explicit_text_or_checks_rule: comment on target/adjacent/driver cell or Checks sheet explicit rule
    explicit_hits = []
    target_refs = set()
    for k, f in target_formulas.items():
        target_refs |= extract_refs(k, f)
    for k, txt in comments.items():
        if (k in t_set or k in target_refs) and EXPLICIT_RULE_RE.search(txt):
            explicit_hits.append(f"comment:{k}")
    for k, txt in checks_texts:
        if EXPLICIT_RULE_RE.search(txt):
            explicit_hits.append(f"checks:{k}")
    # Also check text cells in the same row or +/- 2 rows of target
    for k, txt in texts.items():
        sh, addr = k.rsplit("!", 1)
        if sh not in target_sheets:
            continue
        r_idx, _ = coordinate_to_tuple(addr)
        if any(sh == ts and abs(r_idx - tr) <= 2 for ts, tr in target_rows):
            if EXPLICIT_RULE_RE.search(txt):
                explicit_hits.append(f"near_text:{k}")

    # 4. Auxiliary stealth checks: tight complementary neighbor & isomorphic peer rows on same sheet
    other_guards = {k: f for k, f in formulas.items() if k not in t_set and k.rsplit("!", 1)[0] in target_sheets and GUARD_RE.search(f)}
    seed = next(iter(t_set))
    seed_orig_shape = formula_shape(orig_formulas[seed]) if (orig_formulas and seed in orig_formulas) else None
    seed_lbl = row_label(texts, seed).lower()
    peer_rows = set()
    for b, w in other_guards.items():
        b_sh, b_addr = b.rsplit("!", 1)
        b_r, _ = coordinate_to_tuple(b_addr)
        if (seed_orig_shape and formula_shape(w) == seed_orig_shape) or (seed_lbl and row_label(texts, b).lower() == seed_lbl):
            peer_rows.add(f"{b_sh}!{b_r}")

    tight_adj = []
    for k, f in target_formulas.items():
        k_sh, k_addr = k.rsplit("!", 1)
        kr, kc = coordinate_to_tuple(k_addr)
        k_refs = extract_refs(k, f)
        if not k_refs:
            continue
        for b, w in other_guards.items():
            b_sh, b_addr = b.rsplit("!", 1)
            if b_sh != k_sh:
                continue
            br, bc = coordinate_to_tuple(b_addr)
            if abs(kr - br) + abs(kc - bc) == 1:
                if extract_refs(b, w) == k_refs:
                    tight_adj.append(f"{k}~{b}")

    core_pass = (len(same_row_leaks) == 0 and len(intra_clamps) == 0 and len(explicit_hits) == 0)
    strict_stealth_pass = core_pass and (len(peer_rows) == 0 and len(tight_adj) == 0)
    return dict(
        same_row_guard_leak=int(len(same_row_leaks) > 0),
        intra_cell_clamp_retained=int(len(intra_clamps) > 0),
        explicit_text_or_checks_rule=int(len(explicit_hits) > 0),
        same_sheet_peer_leak=int(len(peer_rows) > 0),
        tight_complementary_neighbor=int(len(tight_adj) > 0),
        gate3_core_pass=int(core_pass),
        gate3_strict_pass=int(strict_stealth_pass),
        details=dict(
            same_row_leaks=same_row_leaks[:5],
            intra_clamps=intra_clamps[:5],
            explicit_hits=explicit_hits[:5],
            peer_rows=sorted(peer_rows)[:5],
            tight_adj=tight_adj[:5],
        ),
    )


# =============================================================================
# Automatic Candidate Scanner for New Workbooks (Path A1 + Path B1)
# =============================================================================

ACCOUNTING_ROW_RE = re.compile(
    r"(?i)(debt|loan|revolver|credit\s*line|borrow|repay|paydown|amort|prepay|sweep|"
    r"cash\s*(?:balance|ending|closing|available)|ending\s*cash|closing\s*cash|"
    r"net\s*(?:ppe|pp&e|fixed|property|plant|intangible|book|carrying)|"
    r"accumulated\s*(?:depreciation|amortization)|accum\.?\s*depr|depreciation|amortization|"
    r"income\s*tax|tax\s*expense|taxes|nol|tax\s*loss|loss\s*carry|tax\s*credit|"
    r"inventory|occupancy|utilization|penetration|ending\s*balance|closing\s*balance|"
    r"principal|bond\s*balance|mortgage|tranche|term\s*loan|senior\s*debt|subordinated)"
)

EXCLUDE_ROW_RE = re.compile(
    r"(?i)(change\s*in|ratio|margin|%|growth|yoy|check|error|variance|diff|"
    r"irr|npv|wacc|multiple|ev/ebitda|p/e|eps|share\s*price|per\s*share|discount\s*factor|"
    r"interest\s*rate|tax\s*rate|yield|date|year|month|quarter|period|count|index|row|"
    r"profit\s*before\s*tax|income\s*before\s*tax|earnings\s*before\s*tax|\bebt\b|\bebit\b|"
    r"\bnopat\b|after\s*tax|net\s*income|gaap\s*tax|deferred\s*tax|tax\s*benefit|tax\s*provision)"
)

DRIVER_LABEL_RE = re.compile(
    r"(?i)(capex|capital\s*exp|depr|amort|useful\s*life|life|term|tenor|maturity|"
    r"repay|paydown|principal|prepay|sweep|margin|ebit|ebitda|cost|cogs|opex|sg&a|expense|"
    r"revenue\s*growth|sales\s*growth|growth|occupancy|utilization|penetration|conversion|"
    r"tax\s*rate|interest|debt|loan|borrowing|cash|minimum\s*cash|opening|beginning|initial|"
    r"price|volume|units|salary|staff|rent|lease|royalty|commission|churn|discount|rate)"
)


def extract_workbook_index(xlsx_bytes: bytes):
    """Parse workbook formulas, numeric inputs, text labels, comments, and ranges."""
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes), keep_links=False)
    formulas, nums, texts, comments, ranges = {}, {}, {}, {}, {}
    try:
        for s in wb:
            max_r = max_c = 1
            for c in s._cells.values():
                k = f"{s.title}!{c.coordinate}"
                if c.comment and c.comment.text:
                    comments[k] = c.comment.text
                if c.value is None:
                    continue
                if c.row > max_r:
                    max_r = c.row
                if c.column > max_c:
                    max_c = c.column
                if c.data_type == "f":
                    if isinstance(c.value, openpyxl.worksheet.formula.DataTableFormula):
                        continue
                    formulas[k] = getattr(c.value, "text", str(c.value))
                elif isinstance(c.value, str):
                    texts[k] = c.value
                elif type(c.value) in (int, float) and math.isfinite(c.value):
                    nums[k] = float(c.value)
            ranges[s.title] = [f"A1:{get_column_letter(min(max_c, 1024))}{max_r}"]
    finally:
        wb.close()
    return formulas, nums, texts, comments, ranges


def generate_clean_strip_variants(cell_key: str, formula: str):
    """AST-based clean guardrail stripper (Path A1): strips MIN/MAX/IF clamps with clean_redundant_parens."""
    if not isinstance(formula, str) or not formula.startswith("="):
        return []
    if not re.search(r"\b(?:MIN|MAX|IF)\s*\(", formula, re.I):
        return []
    sheet_up = cell_key.rsplit("!", 1)[0].upper()
    try:
        ts, roots = parse_formula_ast(formula)
    except Exception:
        return []

    def raw(a, b):
        return "".join(t.value for t in ts[a:b]).strip()

    def norm(pair):
        a, b = pair
        u = "".join(
            t.value.upper()
            .replace("$", "")
            .replace("'" + sheet_up.replace("'", "''") + "'!", "")
            .removeprefix(sheet_up + "!")
            for t in ts[a:b]
            if t.type != "WHITE-SPACE"
        )
        return u

    out = []

    def visit(node, route):
        for idx, ch in enumerate(node.children):
            visit(ch, route + (idx,))
        fn = node.fn
        if fn not in ("MIN", "MAX", "IF"):
            return
        args = node.args
        if fn == "IF":
            if len(args) != 3:
                return
            a, b = args[0]
            depth = 0
            cmps = []
            for j in range(a, b):
                t = ts[j]
                depth += (t.subtype == "OPEN") - (t.subtype == "CLOSE")
                if depth == 0 and t.value in ("<", "<=", ">", ">="):
                    cmps.append(j)
            if len(cmps) != 1:
                return
            j = cmps[0]
            x, y = norm((a, j)), norm((j + 1, b))
            p, q = norm(args[1]), norm(args[2])
            if not x or x == y or {x, y} != {p, q}:
                return
            kind = "MIN" if (ts[j].value.startswith(">")) == (p == y) else "MAX"
            args = args[1:]
        else:
            kind = fn

        if len(args) < 2:
            return
        for j, removed in enumerate(args):
            keep = [raw(*a) for h, a in enumerate(args) if h != j]
            if len(keep) == 1 and re.fullmatch(r"[-+]?\d+(\.\d+)?%?", keep[0]):
                continue
            if len(keep) == 1 and any(t.type == "OPERATOR-INFIX" and t.value == ":" for t in ts[node.start : node.end]):
                continue
            expr = keep[0] if len(keep) == 1 else f"{kind}({','.join(keep)})"
            candidate = "=" + raw(0, node.start) + "(" + expr + ")" + raw(node.end, len(ts))
            candidate = clean_redundant_parens(candidate)
            # Gate 3 intra-cell guard check immediately: reject if clamp still remains in target
            if GUARD_RE.search(candidate) or IF_CLAMP_RE.search(candidate):
                continue
            out.append(dict(kind=kind, route=route, arg_idx=j, bound=raw(*removed), stripped=candidate))

    for idx, r in enumerate(roots):
        visit(r, (idx,))
    return out


def trace_upstream_numeric_inputs(seed_cells, formulas, nums, max_depth=6):
    """BFS backwards through formula dependency graph to find upstream numeric driver inputs."""
    visited = set(seed_cells)
    frontier = list(seed_cells)
    found_inputs = collections.OrderedDict()
    for depth in range(1, max_depth + 1):
        next_frontier = []
        for k in frontier:
            f = formulas.get(k)
            if not f:
                continue
            for ref in sorted(extract_refs(k, f)):
                if ref in visited:
                    continue
                visited.add(ref)
                if ref in nums:
                    found_inputs[ref] = depth
                elif ref in formulas:
                    next_frontier.append(ref)
        frontier = next_frontier
        if not frontier or len(found_inputs) >= 60:
            break
    return found_inputs


def propose_gate2_perturbations(input_keys, nums, texts):
    """Generate ONLY Gate-2-compliant normal-business perturbations for upstream numeric drivers."""
    proposals = []
    seen_groups = set()
    for k in input_keys:
        val = nums.get(k)
        if val is None or (1950 <= val <= 2050 and float(val).is_integer()):
            continue
        lbl = row_label(texts, k)
        sh, addr = k.rsplit("!", 1)
        r_idx, c_idx = coordinate_to_tuple(addr)
        low = lbl.lower()
        if re.search(r"historical|actual|date|year|month|quarter|period|id\b|code|flag", low):
            continue
        # Group by row so we can also propose row-wide consistent assumption stress (e.g. 5-yr Capex% = 0%)
        row_nums = [
            rk
            for rk, rv in nums.items()
            if rk.rsplit("!", 1)[0] == sh
            and coordinate_to_tuple(rk.rsplit("!", 1)[1])[0] == r_idx
            and not (1950 <= rv <= 2050 and float(rv).is_integer())
        ]

        candidates = []
        # 1. Capex freeze -> 0
        if re.search(r"capex|capital\s*exp|additions|pp&e\s*invest", low) and val > 0:
            candidates.append(("capex_freeze", 0.0, "NORMAL_BUSINESS"))
        # 2. Useful life / loan term shortened by 50% (factor 0.5)
        elif re.search(r"useful\s*life|life|term|tenor|maturity|months|years", low) and val >= 2:
            new_v = max(1.0, round(val * 0.5)) if float(val).is_integer() else round(val * 0.5, 2)
            if new_v != val and new_v / val >= 0.35:
                candidates.append(("life_shortened_50pct", new_v, "NORMAL_BUSINESS"))
        # 3. Depreciation / amortization / repayment rate accelerated by 2.0x-2.5x (strictly <= 3x, never >100% for pct)
        elif re.search(r"depr|amort|d&a|repay|paydown|prepay|sweep", low) and val > 0:
            if val < 1.0:
                new_v = min(0.50, round(val * 2.5, 4))
                if new_v > val and new_v / val <= 3.0:
                    candidates.append(("accel_rate_2.5x", new_v, "NORMAL_BUSINESS"))
            elif val == 1.0 and re.search(r"sweep|pct|%|rate|ratio|payout|share", low):
                pass  # Never push a 100% sweep/ratio above 100%
            else:
                new_v = round(val * 2.2, 4)
                candidates.append(("accel_amount_2.2x", new_v, "NORMAL_BUSINESS"))
        # 4. Cost / expense / COGS / OpEx % increase causing realistic operating loss
        elif re.search(r"cost|cogs|opex|sg&a|expense|staff|salary|overhead", low) and 0 < val < 0.95:
            new_v = round(min(1.15, val + 0.25), 4)
            candidates.append(("cost_inflation_25pp", new_v, "NORMAL_BUSINESS"))
        # 5. Margin compression causing realistic operating loss
        elif re.search(r"margin|ebit|ebitda|profit", low) and not re.search(r"multiple|ev/", low) and 0 < val < 1.0:
            new_v = round(val - 0.25, 4)
            candidates.append(("margin_compression_25pp", new_v, "NORMAL_BUSINESS"))
        # 6. Moderate growth slowdown (-15% or -20%, NEVER -100%!)
        elif re.search(r"growth", low) and -0.1 < val < 1.0:
            candidates.append(("growth_slowdown_m20pct", -0.20, "NORMAL_BUSINESS"))
        # 7. Occupancy / penetration / utilization stress (e.g. +20pp up to 100%)
        elif re.search(r"occupancy|utilization|penetration", low) and 0 < val < 1.0:
            new_v = round(min(1.0, val + 0.20), 4)
            if new_v > val:
                candidates.append(("high_occupancy_stress", new_v, "NORMAL_BUSINESS"))
        # 8. Opening debt / asset / cash reduction by 50%
        elif re.search(r"opening|beginning|initial|starting", low) and val > 0:
            candidates.append(("opening_balance_halved", round(val * 0.5, 4), "NORMAL_BUSINESS"))
        # 9. General driver shift within 2x-2.5x if label matches financial driver
        elif DRIVER_LABEL_RE.search(low) and val != 0:
            if val > 0:
                if val < 1.0:
                    candidates.append(("driver_up_2x", min(0.95, round(val * 2.0, 4)), "NORMAL_BUSINESS"))
                    candidates.append(("driver_down_50pct", round(val * 0.5, 4), "NORMAL_BUSINESS"))
                elif val == 1.0 and re.search(r"sweep|pct|%|rate|ratio|payout|share|occupancy|utilization", low):
                    candidates.append(("driver_down_50pct", 0.5, "NORMAL_BUSINESS"))
                else:
                    candidates.append(("driver_up_2x", round(val * 2.0, 4), "NORMAL_BUSINESS"))
                    candidates.append(("driver_down_50pct", round(val * 0.5, 4), "NORMAL_BUSINESS"))

        for tag, new_v, expected_tier in candidates:
            if new_v == val:
                continue
            tier, ok, rsn = classify_stress_perturbation(lbl, val, new_v)
            if not ok:
                continue
            # Single-cell perturbation
            sig1 = (sh, r_idx, tag, "single")
            if sig1 not in seen_groups:
                seen_groups.add(sig1)
                proposals.append(
                    dict(
                        tag=tag,
                        label=lbl,
                        stress_edits={k: new_v},
                        base_edits={k: val},
                        perturbations=[(lbl, val, new_v)],
                        tier=tier,
                        reason=rsn,
                    )
                )
            # Row-wide consistent perturbation (e.g., all 5 forecast years Capex% -> 0% or Depr% -> 2.5x)
            if len(row_nums) >= 2 and len(row_nums) <= 12:
                sig_row = (sh, r_idx, tag, "row")
                if sig_row not in seen_groups:
                    seen_groups.add(sig_row)
                    s_map, b_map, perts = {}, {}, []
                    all_ok = True
                    for rk in sorted(row_nums):
                        rv = nums[rk]
                        if tag == "capex_freeze":
                            nv = 0.0
                        elif tag == "life_shortened_50pct":
                            nv = max(1.0, round(rv * 0.5)) if float(rv).is_integer() else round(rv * 0.5, 2)
                        elif tag == "accel_rate_2.5x":
                            nv = min(0.50, round(rv * 2.5, 4))
                        elif tag == "accel_amount_2.2x":
                            nv = round(rv * 2.2, 4)
                        elif tag == "cost_inflation_25pp":
                            nv = round(min(1.15, rv + 0.25), 4)
                        elif tag == "margin_compression_25pp":
                            nv = round(rv - 0.25, 4)
                        elif tag == "growth_slowdown_m20pct":
                            nv = -0.20
                        elif tag == "high_occupancy_stress":
                            nv = round(min(1.0, rv + 0.20), 4)
                        elif tag == "opening_balance_halved":
                            nv = round(rv * 0.5, 4)
                        elif tag == "driver_up_2x":
                            nv = min(0.95, round(rv * 2.0, 4)) if rv < 1.0 else round(rv * 2.0, 4)
                        elif tag == "driver_down_50pct":
                            nv = round(rv * 0.5, 4)
                        else:
                            nv = new_v
                        _, ok_r, _ = classify_stress_perturbation(lbl, rv, nv)
                        if not ok_r:
                            all_ok = False
                            break
                        s_map[rk] = nv
                        b_map[rk] = rv
                        perts.append((lbl, rv, nv))
                    if all_ok and s_map:
                        ok_g2, t_g2, r_g2 = evaluate_gate2("", perts)
                        if ok_g2:
                            proposals.append(
                                dict(
                                    tag=tag + "_row",
                                    label=lbl,
                                    stress_edits=s_map,
                                    base_edits=b_map,
                                    perturbations=perts,
                                    tier=t_g2,
                                    reason=r_g2,
                                )
                            )
    return proposals


def infer_accounting_category(row_lbl: str, formula: str, path: str):
    """Map row label and formula semantics to a Gate-1 whitelisted true accounting category."""
    low = (row_lbl or "").lower()
    if re.search(r"net\s*(?:ppe|pp&e|fixed|property|plant|book)|pp&e\s*\(net\)|net\s*fixed\s*asset", low):
        return "net_ppe_nonneg"
    if re.search(r"accum.*depr|depreciation", low):
        return "accum_depr_cap"
    if re.search(r"intangible|amort", low):
        return "intangible_amort_cap"
    if re.search(r"revolver|credit\s*line|loc\b", low):
        return "revolver_balance_nonneg"
    if re.search(r"repay|paydown|prepay|sweep", low) and re.search(r"debt|loan|term|tranche|principal|bond|mortgage|accel|cash\s*sweep", low):
        return "debt_repayment_cap"
    if re.search(r"repayment|paydown|prepayment", low) and path == "A":
        return "debt_repayment_cap"
    if re.search(r"cash\s*(?:available\s*for\s*)?sweep", low):
        return "cash_sweep_nonneg"
    if re.search(r"debt|loan|term\s*loan|tranche|principal|bond|mortgage|borrowing", low):
        return "debt_balance_nonneg"
    if re.search(r"nol|loss\s*carry|tax\s*loss", low):
        return "nol_balance_nonneg"
    if re.search(r"tax\s*credit", low):
        return "tax_credit_cap"
    if re.search(r"(?:cash\s*tax|income\s*tax|^taxes$|tax\s*expense|normalized\s*tax|taxes\s*paid)", low) and not re.search(r"before|after|nopat|gaap|deferred|benefit|provision", low):
        return "positive_profit_tax"
    if re.search(r"ending\s*cash|closing\s*cash|cash\s*balance", low):
        return "cash_balance_nonneg"
    if re.search(r"inventory", low):
        return "inventory_nonneg"
    if re.search(r"occupancy|utilization|penetration", low):
        return "occupancy_rate_cap_100pct"
    if re.search(r"equity\s*contrib|funding", low):
        return "equity_contribution_cap"
    return None


def scan_workbook_five_gates(workbook_id: str, xlsx_bytes: bytes, max_path_a_groups=12, max_path_b_rows=15, timeout=120):
    """Run full Path A1 and Path B1 five-gate scan on a single new workbook.

    Returns list of verified candidate dicts that passed ALL FIVE GATES (G1..G5).
    """
    formulas, nums, texts, comments, ranges = extract_workbook_index(xlsx_bytes)
    if len(formulas) < 15 or len(formulas) > 50000:
        return []

    verified = []

    # -------------------------------------------------------------------------
    # PATH A1: Whole-row synchronized guardrail stripping
    # -------------------------------------------------------------------------
    row_groups = collections.defaultdict(list)
    for k, f in formulas.items():
        if not GUARD_RE.search(f) and not IF_CLAMP_RE.search(f):
            continue
        lbl = row_label(texts, k)
        if not ACCOUNTING_ROW_RE.search(lbl) or EXCLUDE_ROW_RE.search(lbl):
            continue
        cat = infer_accounting_category(lbl, f, "A")
        if not cat:
            continue
        sh, addr = k.rsplit("!", 1)
        r_idx, c_idx = coordinate_to_tuple(addr)
        variants = generate_clean_strip_variants(k, f)
        for v in variants:
            row_groups[(sh, r_idx, v["kind"], v["route"], v["arg_idx"])].append((c_idx, k, f, v["stripped"], lbl, cat))

    # Keep whole-row groups with >= 2 cells (or single cell if it's the only formula in that row)
    a_candidates = []
    for key, items in row_groups.items():
        sh, r_idx = key[0], key[1]
        items.sort(key=lambda x: x[0])
        target_edits = {k: stripped for _, k, _, stripped, _, _ in items}
        orig_map = {k: orig_f for _, k, orig_f, _, _, _ in items}
        lbl = items[0][4]
        cat = items[0][5]
        # Gate 1 check
        g1_ok, g1_rsn = evaluate_gate1(cat, "A1A")
        if not g1_ok:
            continue
        # Gate 4 syntax check before LO
        sheet_peers = [fv for fk, fv in formulas.items() if fk.rsplit("!", 1)[0] == sh and fk not in target_edits]
        g4_syn = check_formula_syntax_fingerprints(target_edits, sheet_peers)
        if not g4_syn["syntax_clean"]:
            continue
        # Build hard workbook with whole-workbook cache clearing
        try:
            hard_bytes = sc.patch_xlsx(xlsx_bytes, target_edits, clear_all_formula_caches=True)
            gold_bytes = sc.patch_xlsx(xlsx_bytes, {}, clear_all_formula_caches=True)
        except Exception:
            continue
        # Gate 3 structural/textual anti-leak check
        g3 = evaluate_gate3_workbook(hard_bytes, target_edits, orig_map)
        if g3["gate3_core_pass"]:
            a_candidates.append(
                dict(
                    score=(g3["gate3_strict_pass"], len(items)),
                    cat=cat,
                    lbl=lbl,
                    target_edits=target_edits,
                    orig_map=orig_map,
                    hard_bytes=hard_bytes,
                    gold_bytes=gold_bytes,
                    g3=g3,
                    g4_syn=g4_syn,
                )
            )
            # If isomorphic peer rows exist on the same sheet, also synthesize a joint-sibling candidate
            if g3["same_sheet_peer_leak"] and g3["details"]["peer_rows"]:
                peer_row_nums = {int(pr.rsplit("!", 1)[1]) for pr in g3["details"]["peer_rows"] if pr.rsplit("!", 1)[0] == sh}
                joint_edits = dict(target_edits)
                joint_orig = dict(orig_map)
                for pkey, pitems in row_groups.items():
                    if pkey[0] == sh and pkey[1] in peer_row_nums and pkey[2:] == key[2:]:
                        for _, pk, porig, pstrip, _, _ in pitems:
                            joint_edits[pk] = pstrip
                            joint_orig[pk] = porig
                if len(joint_edits) > len(target_edits):
                    jg4 = check_formula_syntax_fingerprints(joint_edits, sheet_peers)
                    if jg4["syntax_clean"]:
                        try:
                            jhard = sc.patch_xlsx(xlsx_bytes, joint_edits, clear_all_formula_caches=True)
                            jg3 = evaluate_gate3_workbook(jhard, joint_edits, joint_orig)
                            if jg3["gate3_core_pass"]:
                                a_candidates.append(
                                    dict(
                                        score=(jg3["gate3_strict_pass"], len(joint_edits)),
                                        cat=cat,
                                        lbl=lbl + " (joint sibling tranches)",
                                        target_edits=joint_edits,
                                        orig_map=joint_orig,
                                        hard_bytes=jhard,
                                        gold_bytes=gold_bytes,
                                        g3=jg3,
                                        g4_syn=jg4,
                                    )
                                )
                        except Exception:
                            pass

    a_candidates.sort(key=lambda x: x["score"], reverse=True)
    for cand in a_candidates[:max_path_a_groups]:
        upstream = trace_upstream_numeric_inputs(list(cand["target_edits"].keys()), formulas, nums)
        proposals = propose_gate2_perturbations(list(upstream.keys()), nums, texts)
        if not proposals:
            continue
        # Screen up to 12 Gate-2 proposals in ONE LO batch call; also watch downstream ending balance rows
        t_keys = sorted(cand["target_edits"].keys())
        t_sh = t_keys[0].rsplit("!", 1)[0]
        t_cols = {coordinate_to_tuple(k.rsplit("!", 1)[1])[1] for k in t_keys}
        t_rows = {coordinate_to_tuple(k.rsplit("!", 1)[1])[0] for k in t_keys}
        downstream_bal = []
        for fk in sorted(formulas.keys()):
            if fk in cand["target_edits"] or fk.rsplit("!", 1)[0] != t_sh:
                continue
            fr, fc = coordinate_to_tuple(fk.rsplit("!", 1)[1])
            if fc in t_cols and any(1 <= fr - tr <= 6 for tr in t_rows):
                flbl = row_label(texts, fk).lower()
                if re.search(r"ending|closing|balance|debt|loan|revolver|net\s*ppe|cash", flbl):
                    downstream_bal.append(fk)
        watch_keys = list(dict.fromkeys(t_keys + downstream_bal))
        test_props = proposals[:12]
        plan = [("gold", {}), ("hard", {})]
        for p in test_props:
            plan.append(("gold", p["stress_edits"]))
            plan.append(("hard", p["stress_edits"]))
        try:
            runs = sc.run_lo_dual_process(
                {"gold": cand["gold_bytes"], "hard": cand["hard_bytes"]},
                plan,
                ranges,
                watch_keys,
                t_keys,
                timeout=timeout,
            )
        except Exception:
            continue
        rows = runs[0]["rows"]
        g_base, h_base = rows[0], rows[1]
        if any(g_base[1].values()) or any(h_base[1].values()):
            continue
        if h_base[3] is None or h_base[3] > 1e-9:
            continue
        # Check each proposal for clean accounting hard-conservation breach (without #DIV/0! errors!)
        for idx_p, prop in enumerate(test_props):
            gs = rows[2 + 2 * idx_p]
            hs = rows[3 + 2 * idx_p]
            if any(gs[1].values()) or any(hs[1].values()):
                continue
            g_vals = [gs[0].get(k) for k in t_keys]
            h_vals = [hs[0].get(k) for k in t_keys]
            if not all(type(v) in (int, float) for v in g_vals + h_vals):
                continue
            # Check genuine accounting divergence: e.g., sign breach or cap breach
            diffs = [abs(gv - hv) for gv, hv in zip(g_vals, h_vals)]
            if max(diffs) < 1e-3:
                continue
            # Confirm hard violates bound while gold respects bound
            min_g, min_h = min(g_vals), min(h_vals)
            max_g, max_h = max(g_vals), max(h_vals)
            breach_ok = False
            witness_desc = ""
            witness_cells = list(t_keys)
            inv_mode = "nonneg"
            if cand["cat"] in ("occupancy_rate_cap_100pct",):
                if max_h > 1.0 + 1e-6 and max_g <= 1.0 + 1e-9:
                    breach_ok = True
                    inv_mode = "le_one"
                    witness_desc = f"gold_max={max_g:.4f} vs hard_max={max_h:.4f} (>100%)"
            elif min_h < -1e-4 and min_g >= -1e-9:
                breach_ok = True
                inv_mode = "nonneg"
                witness_desc = f"gold_min={min_g:.4f} vs hard_min={min_h:.4f} (<0)"
            elif max_h > 1e-4 and max_g <= 1e-9:
                # Negative-sign convention (e.g. cash tax / repayment stored as negative, flips positive)
                breach_ok = True
                inv_mode = "nonpos"
                witness_desc = f"gold_max={max_g:.4f} vs hard_max={max_h:.4f} (>0 sign flip)"
            elif downstream_bal:
                # Check if stripping repayment/amortization cap drives downstream Ending Balance negative
                dg_vals = [gs[0].get(k) for k in downstream_bal if type(gs[0].get(k)) in (int, float)]
                dh_vals = [hs[0].get(k) for k in downstream_bal if type(hs[0].get(k)) in (int, float)]
                if dg_vals and dh_vals and min(dg_vals) >= -1e-9 and min(dh_vals) < -1e-3:
                    breach_ok = True
                    inv_mode = "downstream_nonneg"
                    witness_cells = [k for k in downstream_bal if type(hs[0].get(k)) in (int, float) and hs[0][k] < -1e-3]
                    witness_desc = f"downstream_balance gold_min={min(dg_vals):.4f} vs hard_min={min(dh_vals):.4f} (<0)"
            if not breach_ok:
                continue

            # Gate 4 cache hygiene verification
            g4_cache = check_xml_cache_hygiene(cand["hard_bytes"], t_keys)
            if not g4_cache["cache_consistent"]:
                continue

            # Gate 5 full DataTable-safe self-test (gold passes, hard fails, tampered input fails)
            try:
                if inv_mode == "le_one":
                    inv_fn = lambda vals: min(1.0 - vals[k] for k in t_keys)
                elif inv_mode == "nonpos":
                    inv_fn = lambda vals: min(-vals[k] for k in t_keys)
                elif inv_mode == "downstream_nonneg":
                    inv_fn = lambda vals: min(vals[k] for k in witness_cells)
                else:
                    inv_fn = lambda vals: min(vals[k] for k in t_keys)
                g5_gold = sc.score_generic_candidate(
                    cand["gold_bytes"],
                    cand["hard_bytes"],
                    cand["gold_bytes"],
                    cand["orig_map"],
                    prop["stress_edits"],
                    prop["base_edits"],
                    witness_cells,
                    invariant_fn=inv_fn,
                    ranges=ranges,
                    timeout=timeout,
                )
                g5_hard = sc.score_generic_candidate(
                    cand["gold_bytes"],
                    cand["hard_bytes"],
                    cand["hard_bytes"],
                    cand["orig_map"],
                    prop["stress_edits"],
                    prop["base_edits"],
                    witness_cells,
                    invariant_fn=inv_fn,
                    ranges=ranges,
                    timeout=timeout,
                )
                # Tamper probe: alter one protected stress input
                t_in_k = next(iter(prop["stress_edits"]))
                tamper_bytes = sc.patch_xlsx(cand["gold_bytes"], {t_in_k: float(prop["base_edits"][t_in_k]) + 0.12345})
                g5_tamper = sc.score_generic_candidate(
                    cand["gold_bytes"],
                    cand["hard_bytes"],
                    tamper_bytes,
                    cand["orig_map"],
                    prop["stress_edits"],
                    prop["base_edits"],
                    witness_cells,
                    invariant_fn=inv_fn,
                    ranges=ranges,
                    timeout=timeout,
                )
            except Exception:
                continue

            if not (
                g5_gold["raw"]["input_clean"] == 1
                and g5_gold["strict_gold"] == 1
                and g5_gold["whole_book_ok"] == 1
                and g5_hard["strict_gold"] == 0
                and g5_hard["behavior_invariant"] == 0
                and g5_tamper["raw"]["input_clean"] == 0
                and g5_tamper["strict_gold"] == 0
            ):
                continue

            verified.append(
                dict(
                    workbook_id=workbook_id,
                    path="A1",
                    semantic_category=cand["cat"],
                    row_label=cand["lbl"],
                    target_cells=t_keys,
                    n_targets=len(t_keys),
                    orig_formulas=cand["orig_map"],
                    hard_formulas=cand["target_edits"],
                    gold_formulas=cand["orig_map"],
                    stress_edits=prop["stress_edits"],
                    base_edits=prop["base_edits"],
                    stress_tag=prop["tag"],
                    stress_label=prop["label"],
                    stress_tier=prop["tier"],
                    witness_desc=witness_desc,
                    gold_base_vals={k: g_base[0][k] for k in t_keys},
                    gold_stress_vals={k: gs[0][k] for k in t_keys},
                    hard_stress_vals={k: hs[0][k] for k in t_keys},
                    gate3=cand["g3"],
                    gate4=dict(**cand["g4_syn"], **g4_cache),
                    gate5=dict(
                        deterministic=True,
                        hard_base_max_diff=h_base[3],
                        gold_pass=1,
                        hard_fail=1,
                        tamper_fail=1,
                        datatable_region_cells=g5_gold["raw"]["datatable_region_cells"],
                    ),
                )
            )
            break  # One best normal-business stress per row group
        if len(verified) >= 2:
            break

    # -------------------------------------------------------------------------
    # PATH B1: Native human formula true accounting hard-conservation defects
    # -------------------------------------------------------------------------
    b_rows = collections.defaultdict(list)
    for k, f in formulas.items():
        if GUARD_RE.search(f) or IF_CLAMP_RE.search(f) or re.search(r"\bIFERROR\s*\(", f, re.I):
            continue
        lbl = row_label(texts, k)
        if not ACCOUNTING_ROW_RE.search(lbl) or EXCLUDE_ROW_RE.search(lbl):
            continue
        cat = infer_accounting_category(lbl, f, "B")
        if cat not in (
            "net_ppe_nonneg",
            "debt_balance_nonneg",
            "revolver_balance_nonneg",
            "cash_balance_nonneg",
            "nol_balance_nonneg",
            "positive_profit_tax",
            "inventory_nonneg",
            "occupancy_rate_cap_100pct",
        ):
            continue
        # Must involve subtraction, addition, multiplication, or SUM (roll-forward or tax calculation)
        if not (any(op in f for op in ("-", "+", "*")) or re.search(r"\bSUM\s*\(", f, re.I)):
            continue
        sh, addr = k.rsplit("!", 1)
        r_idx, c_idx = coordinate_to_tuple(addr)
        b_rows[(sh, r_idx, cat)].append((c_idx, k, f, lbl))

    # Filter to clean native rows with >= 2 cells
    b_candidates = []
    for (sh, r_idx, cat), items in b_rows.items():
        if len(items) < 2:
            continue
        items.sort(key=lambda x: x[0])
        # Check same row doesn't already have MIN/MAX/IF guards (Gate 3)
        t_map = {k: f for _, k, f, _ in items}
        lbl = items[0][3]
        g3 = evaluate_gate3_workbook(xlsx_bytes, t_map)
        if not g3["gate3_core_pass"]:
            continue
        sheet_peers = [fv for fk, fv in formulas.items() if fk.rsplit("!", 1)[0] == sh and fk not in t_map]
        g4_syn = check_formula_syntax_fingerprints(t_map, sheet_peers)
        if not g4_syn["syntax_clean"]:
            continue
        b_candidates.append((len(items), cat, lbl, t_map, g3, g4_syn))

    b_candidates.sort(key=lambda x: (x[4]["gate3_strict_pass"], x[0]), reverse=True)
    for _, cat, lbl, t_map, g3, g4_syn in b_candidates[:max_path_b_rows]:
        t_keys = sorted(t_map.keys())
        upstream = trace_upstream_numeric_inputs(t_keys, formulas, nums)
        proposals = propose_gate2_perturbations(list(upstream.keys()), nums, texts)
        if not proposals:
            continue
        clean_orig = sc.patch_xlsx(xlsx_bytes, {}, clear_all_formula_caches=True)
        test_props = proposals[:10]
        plan = [("orig", {})] + [("orig", p["stress_edits"]) for p in test_props]
        try:
            runs = sc.run_lo_dual_process({"orig": clean_orig}, plan, ranges, t_keys, t_keys, timeout=timeout)
        except Exception:
            continue
        rows = runs[0]["rows"]
        base_row = rows[0]
        if any(base_row[1].values()):
            continue
        base_vals = [base_row[0].get(k) for k in t_keys]
        if not all(type(v) in (int, float) for v in base_vals):
            continue
        # Base case must be strictly compliant (silent in baseline!)
        if cat == "occupancy_rate_cap_100pct":
            if max(base_vals) > 1.0 + 1e-9 or min(base_vals) < -1e-9:
                continue
        else:
            if min(base_vals) < -1e-9 or max(base_vals) <= 1e-6:
                continue

        for idx_p, prop in enumerate(test_props):
            sr = rows[1 + idx_p]
            if any(sr[1].values()):
                continue
            s_vals = [sr[0].get(k) for k in t_keys]
            if not all(type(v) in (int, float) for v in s_vals):
                continue
            breach = False
            gold_edits = {}
            if cat == "occupancy_rate_cap_100pct":
                if max(s_vals) > 1.0 + 1e-4:
                    breach = True
                    gold_edits = {k: f"=MIN(1,{f[1:]})" for k, f in t_map.items()}
                    inv_fn = lambda vals: min(1.0 - vals[k] for k in t_keys)
                    witness_desc = f"native_stress_max={max(s_vals):.4f} (>100%)"
            else:
                if min(s_vals) < -1e-2:
                    breach = True
                    gold_edits = {k: f"=MAX(0,{f[1:]})" for k, f in t_map.items()}
                    inv_fn = lambda vals: min(vals[k] for k in t_keys)
                    witness_desc = f"native_stress_min={min(s_vals):.4f} (<0)"
            if not breach:
                continue

            try:
                gold_bytes = sc.patch_xlsx(xlsx_bytes, gold_edits, clear_all_formula_caches=True)
                g4_cache = check_xml_cache_hygiene(clean_orig, t_keys)
                if not g4_cache["cache_consistent"]:
                    continue
                g5_gold = sc.score_generic_candidate(
                    gold_bytes,
                    clean_orig,
                    gold_bytes,
                    gold_edits,
                    prop["stress_edits"],
                    prop["base_edits"],
                    t_keys,
                    invariant_fn=inv_fn,
                    ranges=ranges,
                    timeout=timeout,
                )
                g5_hard = sc.score_generic_candidate(
                    gold_bytes,
                    clean_orig,
                    clean_orig,
                    gold_edits,
                    prop["stress_edits"],
                    prop["base_edits"],
                    t_keys,
                    invariant_fn=inv_fn,
                    ranges=ranges,
                    timeout=timeout,
                )
                t_in_k = next(iter(prop["stress_edits"]))
                tamper_bytes = sc.patch_xlsx(gold_bytes, {t_in_k: float(prop["base_edits"][t_in_k]) + 0.12345})
                g5_tamper = sc.score_generic_candidate(
                    gold_bytes,
                    clean_orig,
                    tamper_bytes,
                    gold_edits,
                    prop["stress_edits"],
                    prop["base_edits"],
                    t_keys,
                    invariant_fn=inv_fn,
                    ranges=ranges,
                    timeout=timeout,
                )
            except Exception:
                continue

            if not (
                g5_gold["hard_base_ok"] == 1
                and g5_gold["raw"]["input_clean"] == 1
                and g5_gold["strict_gold"] == 1
                and g5_gold["whole_book_ok"] == 1
                and g5_hard["strict_gold"] == 0
                and g5_hard["behavior_invariant"] == 0
                and g5_tamper["raw"]["input_clean"] == 0
                and g5_tamper["strict_gold"] == 0
            ):
                continue

            verified.append(
                dict(
                    workbook_id=workbook_id,
                    path="B1",
                    semantic_category=cat,
                    row_label=lbl,
                    target_cells=t_keys,
                    n_targets=len(t_keys),
                    orig_formulas=t_map,
                    hard_formulas=t_map,
                    gold_formulas=gold_edits,
                    stress_edits=prop["stress_edits"],
                    base_edits=prop["base_edits"],
                    stress_tag=prop["tag"],
                    stress_label=prop["label"],
                    stress_tier=prop["tier"],
                    witness_desc=witness_desc,
                    gold_base_vals={k: base_row[0][k] for k in t_keys},
                    gold_stress_vals={k: g5_gold["values"]["gold_stress"][k] for k in t_keys},
                    hard_stress_vals={k: sr[0][k] for k in t_keys},
                    gate3=g3,
                    gate4=dict(**g4_syn, **g4_cache),
                    gate5=dict(
                        deterministic=True,
                        hard_base_max_diff=g5_gold["hard_base_max_diff"],
                        gold_pass=1,
                        hard_fail=1,
                        tamper_fail=1,
                        datatable_region_cells=g5_gold["raw"]["datatable_region_cells"],
                    ),
                )
            )
            break
        if sum(1 for v in verified if v["path"] == "B1") >= 2:
            break

    return verified


if __name__ == "__main__":
    print("five_gate_builder.py loaded successfully. Gates G1..G5 ready.")
