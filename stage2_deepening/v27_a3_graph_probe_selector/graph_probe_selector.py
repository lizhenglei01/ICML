"""Formula and dependency aware counterfactual probe selection (offline)."""
from pathlib import Path
import re
from openpyxl import load_workbook

CELL = re.compile(r"(?<![A-Z0-9_])(?:'[^']+'|[A-Za-z0-9_ ]+)!?\$?([A-Z]{1,3})\$?(\d+)(?![A-Z0-9_])", re.I)

def graph_probe_selector(workbook_path: Path, target_sheet: str, target_cell: str,
                         declared_inputs: list[str], budget_k: int) -> list[dict]:
    """Return exactly budget_k probes as {name, changes}; changes map cell to value."""
    if budget_k < 0: raise ValueError('budget_k must be non-negative')
    wb = load_workbook(Path(workbook_path), data_only=False, read_only=False)
    ws = wb[target_sheet]
    formula = str(ws[target_cell].value or '')
    deps = {m.group(1).upper()+m.group(2) for m in CELL.finditer(formula)}
    declared = list(dict.fromkeys(c.upper().replace('$','') for c in declared_inputs))
    upstream = [c for c in declared if c in deps]
    # Declared but formula-uncovered sources are still probed: this exposes ignored inputs.
    upstream += [c for c in declared if c not in deps]
    values = {c: ws[c].value for c in declared}
    numbers = [float(x) for x in re.findall(r'(?<![A-Z])(?:\d+\.\d+|\d+)(?![A-Z])', formula, re.I)]
    probes=[]
    input_probes=[]
    for c in upstream:
        v=values.get(c)
        if isinstance(v,(int,float)):
            step=max(5, round(abs(v)*0.1))
            input_probes.append({'name':'input_'+c+'_plus','changes':{c:v+step},'reason':'declared_dependency_coverage'})
    # Branch literals inform boundary crossing candidates. Apply to numeric declared inputs;
    # choose the input participating in the formula first, then remaining declared sources.
    for threshold in numbers:
        for c in (list(x for x in upstream if x in deps) + [x for x in upstream if x not in deps]):
            v=values.get(c)
            if isinstance(v,(int,float)):
                side = 1 if v <= threshold else -1
                candidate = threshold + side*10
                probes.append({'name':f'boundary_{threshold:g}_{c}_{candidate:g}',
                               'changes':{c:candidate},'reason':'formula_literal_boundary'})
                break
    # Boundary probes carry branch information gain; keep one ahead of routine coverage.
    probes = probes[:1] + input_probes + probes[1:]
    # Rank by branch and declared-source coverage; deduplicate identical assignments.
    unique=[]; seen=set()
    for p in probes:
        key=tuple(sorted(p['changes'].items()))
        if key not in seen: seen.add(key); unique.append(p)
    # Fill remaining budget with deterministic graph-derived perturbations.
    for c in upstream:
        v=values.get(c)
        if isinstance(v,(int,float)):
            for delta in (-max(5,round(abs(v)*.1)), max(10,round(abs(v)*.2))):
                p={'name':f'coverage_{c}_{v+delta:g}','changes':{c:v+delta},'reason':'dependency_coverage'}
                key=tuple(sorted(p['changes'].items()))
                if key not in seen: seen.add(key); unique.append(p)
    # Spend the budget across distinct declared input nodes before repeating a node.
    diversified=[]; used_cells=set()
    for p in unique:
        cell=next(iter(p['changes']))
        if cell not in used_cells:
            diversified.append(p); used_cells.add(cell)
    for p in unique:
        if p not in diversified: diversified.append(p)
    unique=diversified
    wb.close()
    if budget_k and not unique: raise ValueError('no numeric declared inputs available for probes')
    while len(unique)<budget_k:
        p=unique[len(unique)%max(1,len(unique))].copy(); p['name'] += '_repeat'+str(len(unique)); unique.append(p)
    return unique[:budget_k]
