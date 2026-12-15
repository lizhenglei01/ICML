"""Place business columns and prove the registered minimum from Office readback."""
from __future__ import annotations

from itertools import combinations
import random

from .hotel_visibility import solve_public
from .program_graph import evaluate
from .program_operators import require
from .unified_program import key_values


def witnesses(graph, state, event, seed):
    """Find alternate legal values of one column that change a registered target.

    The approved amendment is fixed in every alternate world. Other published
    pre-edit outcomes are not admissible as corrected input evidence.
    """
    rng = random.Random(seed)
    sources = {k: state[k] for k in graph['objects']}
    result = {}
    for source, spec in graph['objects'].items():
        rows = sources[source]
        for field in spec['fields']:
            col = field['id']
            if field['kind'] == 'number':
                domain = range(field['min'], field['max'] + 1, field['step'])
            elif field['kind'] == 'reference':
                domain = key_values(graph, field['target'])
            else:
                domain = field['values']
            for constant in [domain[0], domain[-1], None, None, None]:
                trial = []
                for i, row in enumerate(rows):
                    fixed = (source, i, col) == (event['source'], event['record_index'], event['field'])
                    value = rng.choice(domain) if constant is None else constant
                    trial.append(row if fixed else {**row, col: value})
                try:
                    alt = evaluate(graph, {**sources, source: tuple(trial)})
                except (ValueError, ZeroDivisionError):
                    continue
                changed = [k for k in graph['targets'] if alt[k] != state[k]]
                if changed:
                    result[source, col] = {'source': source, 'field': col, 'changed_targets': changed,
                                           'values': [row[col] for row in trial]}
                    break
    return result


def plan_columns(graph, state, event, count, seed):
    """Word owns the policy. Every other file owns a unique material input."""
    amendment = event['source'], event['field']
    proof = witnesses(graph, state, event, seed)
    if amendment not in proof or len(proof) < count - 1:
        return None
    others = [k for k in proof if k != amendment]
    # Prefer small source tables for presentation legibility.
    others.sort(key=lambda k: len(state[k[0]]))
    locations = {amendment: 'excel', others[0]: 'ppt'}
    for index, key in enumerate(others[1:count - 2], 1):
        locations[key] = f'evidence_{index:02d}.xlsx'
    certificates = {file: proof[k] for k, file in locations.items()}
    for source, obj in graph['objects'].items():
        for field in obj['fields']:
            locations.setdefault((source, field['id']), 'excel')
    return locations, certificates


def audit_columns(graph, observed, locations, expected, event):
    """Enumerate physical file subsets; assemble a table only from its observed columns.

    No incomplete table or evaluator-only state is passed to solve_public.
    The correction itself is available in the instruction for all subsets.
    """
    files = sorted(set(locations.values()) | {'word'})
    required = {source: {folder for (s, _), folder in locations.items() if s == source}
                for source in graph['objects']}
    targets = {key: expected[key] for key in graph['targets']}
    tables = {}
    for source, obj in graph['objects'].items():
        pk = obj['key']['id']
        rows = []
        for i, identity in enumerate(key_values(graph, source)):
            row = {pk: identity}
            for field in obj['fields']:
                key = field['id']
                value = observed[locations[source, key], source, identity, key]
                if (source, i, key) == (event['source'], event['record_index'], event['field']):
                    require(value in (event['before'], event['after']), 'Invalid amended evidence')
                    value = event['after']
                row[key] = value
            rows.append(row)
        tables[source] = tuple(rows)
        require(tables[source] == expected[source], 'Native evidence does not reconstruct the source')
    sufficient, depth, checked = [], None, 0
    for size in range(len(files) + 1):
        for subset in combinations(files, size):
            selected = set(subset)
            inputs = {s: table for s, table in tables.items() if required[s] <= selected}
            solution = solve_public(graph, inputs, ['policy_gate'] if 'word' in selected else [])
            checked += 1
            if (not solution['missing_targets'] and not solution['conflicts'] and not solution['direct_answer_leaks']
                    and all(solution['proofs'][k]['value'] == v for k, v in targets.items())):
                sufficient.append(subset)
                if len(subset) == len(files):
                    depth = solution['minimum_depth']
    require(sufficient == [tuple(files)], 'Expected exactly one sufficient set containing all evidence files')
    return {'minimum_files': min(map(len, sufficient)), 'minimum_depth': depth, 'necessary_files': files,
            'subsets_checked': checked, 'scope': 'Registered whole-table operators and the issued policy'}
