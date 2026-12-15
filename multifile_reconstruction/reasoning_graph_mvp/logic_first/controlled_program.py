"""Connect the constrained graph search to the existing business compiler.

An author supplies a pool of *alternative local productions*. The search, not
an authored complete DAG, chooses the producing rule and its input bindings
for each required semantic slot. All operator semantics remain in the original
registry; terminal graphs pass the original finalize/evaluate/reference path.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict
import json
import random
import sqlite3
from typing import Mapping

from .controlled_graph import ControlledSearch, ConstraintViolation, GraphConfig, Rule, Terminal, measure


FUNCTIONS = {
    'ADD': 'metric', 'SUB': 'metric', 'MUL': 'metric', 'DIV': 'metric',
    'JOIN': 'link', 'LOOKUP': 'link',
    'GROUP_BY': 'group', 'GROUP_SUM': 'group', 'GROUP_AVG': 'group',
    'RANK': 'rank', 'TOP_K': 'rank', 'ARGMAX': 'rank',
    'FILTER_NUM': 'eligibility', 'AND': 'eligibility', 'OR': 'eligibility',
    'PROJECT_SET': 'selection', 'FILTER_IN': 'selection',
    'COUNT': 'report', 'TOTAL': 'report', 'MEAN': 'report',
}


def graph_fingerprint(rules: Mapping[str, Rule], sources: set[str]) -> dict[str, int]:
    """ID-independent multiset of operator and typed edge motifs.

    This is a structural diversity proxy, not graph isomorphism or a proof of
    semantic diversity. Edge multiplicities are retained.
    """
    motifs = Counter(f'op:{r.op}' for r in rules.values())
    for rule in rules.values():
        motifs[f'in:{rule.op}:{len(rule.inputs)}'] += 1
        for parent in rule.inputs:
            upstream = 'SOURCE' if parent in sources else rules[parent].op
            motifs[f'edge:{upstream}>{rule.op}'] += 1
    return dict(sorted(motifs.items()))


def distance(left: Mapping[str, int], right: Mapping[str, int]) -> float:
    keys = left.keys() | right.keys()
    denom = sum(max(left.get(k, 0), right.get(k, 0)) for k in keys)
    return 1.0 - sum(min(left.get(k, 0), right.get(k, 0)) for k in keys) / denom if denom else 0.0


def validate_history(history):
    if not isinstance(history, list) or any(not isinstance(item, dict) or any(
            not isinstance(k, str) or type(v) is not int or v < 1 for k, v in item.items()) for item in history):
        raise ValueError('History must be a JSON list of positive-integer fingerprint objects')
    return history


def parse_inventory(raw, schemas, registry):
    """Discard malformed local alternatives, and report every discarded rule.

    An invalid alternative need not invalidate all the other possible graphs.
    Unknown or unproducible dependencies are removed to a fixed point.
    """
    from .scenario_graph import identifier, label

    if not isinstance(raw, dict) or not isinstance(raw.get('rules'), list):
        raise ValueError('Expected a local rule inventory object')
    if not 1 <= len(raw['rules']) <= 360:
        raise ValueError('Expected one to 360 local alternatives')
    forward = raw.get('forward_target')
    reports = raw.get('reports')
    if not isinstance(forward, dict) or not isinstance(forward.get('definition'), str) or not forward['definition'].strip():
        raise ValueError('The forward target needs a business definition')
    if not isinstance(reports, list) or not 1 <= len(reports) <= 2:
        raise ValueError('Expected one or two scalar report targets')
    forward_id = identifier(forward['id'])
    targets = (identifier(raw['roster']), *(identifier(key) for key in reports))
    if len(set(targets)) != len(targets) or forward_id in targets:
        raise ValueError('Forward, roster and report target IDs must be distinct')
    errors, rules, labels = [], [], {}
    for i, item in enumerate(raw['rules']):
        try:
            if not isinstance(item, dict):
                raise ValueError('Expected a local rule object')
            node, op = identifier(item['id']), item['op']
            if node in schemas or node == 'policy_gate':
                raise ValueError('Reserved or source ID')
            if op not in registry or op not in FUNCTIONS:
                raise ValueError('Unregistered operator or function class')
            title = label(item['label'])
            if node in labels and labels[node] != title:
                raise ValueError('Alternatives for one semantic node must share its label')
            if not isinstance(item['inputs'], list):
                raise ValueError('Inputs must be an ordered list')
            inputs = tuple(identifier(k) for k in item['inputs'])
            spec = registry[op]
            if (len(inputs) < 2 if spec.variadic else len(inputs) != len(spec.inputs)):
                raise ValueError('Invalid operator arity')
            params = item['params']
            if not isinstance(params, dict) or params.keys() != spec.parameters.keys():
                raise ValueError('Invalid operator parameter keys')
            if op in {'JOIN', 'LOOKUP'} and not isinstance(params.get('on'), list):
                raise ValueError('Declare both link fields')
            score = item.get('semantic_score', 1.0)
            if isinstance(score, bool) or not isinstance(score, (int, float)):
                raise ValueError('Semantic score must be numeric')
            rule = Rule(node, title, FUNCTIONS[op], op, inputs, params, float(score))
            rule.key()  # also ensure JSON-safe operator parameters
            labels[node] = title
            rules.append((i, rule))
        except (ValueError, KeyError, TypeError, ArithmeticError) as exc:
            errors.append({'index': i, 'reason': str(exc)})
    while True:
        available = set(schemas) | {r.node for _, r in rules}
        kept = []
        for i, rule in rules:
            if set(rule.inputs) <= available and rule.node not in rule.inputs:
                kept.append((i, rule))
            else:
                errors.append({'index': i, 'reason': 'Unknown, unproducible or self-dependent input'})
        if len(kept) == len(rules):
            break
        rules = kept
    if not set((*targets, forward_id)) <= {r.node for _, r in rules}:
        raise ValueError(f'No valid local rule for a required target; rejected {len(errors)} alternatives')
    return forward_id, forward['definition'].strip(), targets, [r for _, r in rules], errors


def split_program(selected, schemas, forward_id, definition, targets):
    """Recover the two stages expected by the original compiler from a DAG."""
    if forward_id not in selected:
        raise ValueError('The forward target was not used by the selected program')
    ancestors = set()
    stack = [forward_id]
    while stack:
        node = stack.pop()
        if node in schemas or node in ancestors:
            continue
        ancestors.add(node)
        stack.extend(selected[node].inputs)
    if set(targets) & ancestors:
        raise ValueError('The forward computation cannot contain a final policy/report target')
    _, order = measure(selected, set(schemas), ())
    forward = {'target': forward_id, 'definition': definition,
               'nodes': [selected[key].program_node() for key in order if key in ancestors]}
    policy = {'roster': targets[0], 'reports': list(targets[1:]),
              'nodes': [selected[key].program_node() for key in order if key in selected and key not in ancestors]}
    return forward, policy


def generate(base, schemas, inventory, level, config: GraphConfig, *, history=(), validation_worlds=8,
             minimum_valid_worlds=4):
    """Search exact D/N, degree bounds and auxiliary branch depth.

    Each terminal graph must satisfy the original business compiler and an
    independent SQLite reference on common sampled worlds. Failed or unfinished
    rollouts contribute zero. The model semantic score is only a heuristic.
    """
    from .program_graph import evaluate
    from .program_operators import OPERATORS, compile_operator
    from .program_reference import reference
    from .unified_program import finalize, partial, sample

    if level not in (1, 2, 3, 4):
        raise ValueError('Invalid business program level')
    if not 1 <= minimum_valid_worlds <= validation_worlds:
        raise ValueError('Invalid validation-world configuration')
    history = validate_history(list(history))
    forward_id, definition, targets, rules, discarded = parse_inventory(inventory, schemas, OPERATORS)
    # Every graph sees identical exogenous sample worlds. This avoids rewarding
    # a candidate merely because it was checked on easier data.
    rng = random.Random(config.seed ^ 0xD461)
    worlds = [sample(base, rng, clustered=i % 2 == 0) for i in range(validation_worlds)]
    output_kinds = {}
    for rule in rules:
        output_kinds.setdefault(rule.node, set()).add(OPERATORS[rule.op].output)

    def infer(rule, inputs):
        return compile_operator(rule.op, inputs, dict(rule.params))[0]

    def partial_check(selected):
        # Early kind compatibility even when upstream fields are not yet bound.
        # Full field/unit/key validation is performed as soon as their schemas
        # become available, and again by finalize for every terminal graph.
        labels = [obj['label'] for obj in base['objects'].values()] + [r.label for r in selected.values()]
        if len(labels) != len(set(labels)):
            raise ConstraintViolation('duplicate_business_label')
        for rule in selected.values():
            spec = OPERATORS[rule.op]
            expected = [spec.inputs[0]] * len(rule.inputs) if spec.variadic else spec.inputs
            for parent, kind in zip(rule.inputs, expected, strict=True):
                possible = ({schemas[parent].kind} if parent in schemas else
                            {OPERATORS[selected[parent].op].output} if parent in selected else
                            output_kinds[parent])
                if kind not in possible:
                    raise ConstraintViolation('operator_kind')

    def terminal(selected, main):
        forward, policy = split_program(selected, schemas, forward_id, definition, targets)
        partial(base, schemas, forward)
        graph = finalize(base, schemas, forward, policy, level)
        valid = 0
        for source in worlds:
            try:
                result = evaluate(graph, source)
            except (ValueError, ZeroDivisionError):
                continue
            try:
                independent = reference(graph, source)
            except sqlite3.Error as exc:
                raise ValueError('Independent SQLite evaluation failed') from exc
            if result != independent:
                raise ValueError('Independent SQLite evaluation disagrees')
            valid += 1
        if valid < minimum_valid_worlds:
            raise ValueError('Too few executable validation worlds')
        fingerprint = graph_fingerprint(selected, set(schemas))
        novelty = min((distance(fingerprint, previous) for previous in history), default=0.0)
        return Terminal({'graph': graph, 'forward': forward, 'policy': policy, 'fingerprint': fingerprint,
                         'valid_worlds': valid, 'validation_worlds': validation_worlds},
                        valid / validation_worlds, novelty)

    search = ControlledSearch(schemas, targets, rules, config, infer, terminal, partial_check)
    result = search.search()
    payload = result.terminal.payload
    diagnostics = {'config': asdict(config), 'metrics': asdict(result.measures),
                   'main_chain': list(result.main), 'reward': result.reward,
                   'quality': {'semantic_heuristic': result.semantic_quality,
                               'calculation': result.terminal.calculation_quality,
                               'diversity': result.terminal.diversity},
                   'decisions': list(result.decisions), 'search': result.diagnostics,
                   'inventory_alternatives': len(inventory['rules']), 'valid_alternatives': len(rules),
                   'discarded_alternatives': discarded,
                   'fingerprint': payload['fingerprint'], 'validation_worlds': payload['validation_worlds'],
                   'valid_worlds': payload['valid_worlds'], 'history_size': len(history)}
    return payload['graph'], payload['forward'], payload['policy'], diagnostics
