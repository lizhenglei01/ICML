"""Integration tests against the repository's actual compiler and reference.

No model calls. Run inside the complete ICML repository after applying the patch.
"""
from copy import deepcopy
from dataclasses import replace
import random

import pytest

from .controlled_graph import GraphConfig, SearchFailure
from .controlled_program import generate
from .controlled_search_eval import compare
from .program_graph import evaluate
from .program_reference import reference
from .test_unified_program import proposal
from .unified_program import compile_objects, sample, verify_backward


def frozen_inventory():
    observations, forward, policy = proposal()
    inventory = {'forward_target': {'id': forward['target'], 'definition': forward['definition']},
                 'roster': policy['roster'], 'reports': policy['reports'],
                 'rules': deepcopy(forward['nodes'] + policy['nodes'])}
    # LOOKUP and one-field JOIN have the same business meaning and output.
    candidate = next(r for r in inventory['rules'] if r['id'] == 'linked_clinic')
    alternative = deepcopy(candidate)
    alternative['op'] = 'JOIN'
    alternative['params']['fields'] = [alternative['params'].pop('field')]
    inventory['rules'].append(alternative)
    # Registered but invalid for a table input; reject before accepting a graph.
    candidate = next(r for r in inventory['rules'] if r['id'] == 'chosen_net')
    inventory['rules'].append({**candidate, 'op': 'COUNT', 'params': {}})
    # Unknown identifier: discard this alternative, rather than discarding the inventory.
    inventory['rules'].append({**candidate, 'inputs': ['unknown_source']})
    return observations, forward, inventory


def test_real_registry_and_independent_reference():
    observations, backward, inventory = frozen_inventory()
    base, schemas = compile_objects(observations)
    cfg = GraphConfig(10, 11, 2, 2, 1, exact_branch_depth=True, rollouts=2, seed=23)
    graph, forward, policy, diag = generate(base, schemas, inventory, 4, cfg,
                                            validation_worlds=4, minimum_valid_worlds=4)
    assert diag['metrics'] == {'depth': 10, 'nodes': 11, 'max_in': 2, 'max_out': 2, 'branch_depth': 1}
    assert len(diag['main_chain']) == 10
    assert diag['valid_worlds'] == 4
    assert len(diag['discarded_alternatives']) == 1
    assert next(r for r in policy['nodes'] if r['id'] == 'chosen_net')['op'] == 'TOTAL'
    inputs = sample(base, random.Random(98))
    assert evaluate(graph, inputs) == reference(graph, inputs)
    assert verify_backward(base, schemas, forward, backward, 23)['worlds_checked'] >= 8


def test_real_schema_and_degree_constraint_rejects_impossible_pool():
    observations, _, inventory = frozen_inventory()
    base, schemas = compile_objects(observations)
    cfg = GraphConfig(10, 11, 1, 2, 1, rollouts=0, seed=23)
    with pytest.raises(SearchFailure):
        generate(base, schemas, inventory, 4, cfg, validation_worlds=2, minimum_valid_worlds=2)


def test_frozen_pair_has_same_config_and_reproducible_structural_metrics():
    observations, _, inventory = frozen_inventory()
    cfg = GraphConfig(10, 11, 2, 2, 1, exact_branch_depth=True, rollouts=1, seed=23)
    report = compare(observations, inventory, 4, cfg, [31, 32],
                     validation_worlds=2, minimum_valid_worlds=2)
    assert len(report['rows']) == 4
    assert all(row['passed'] for row in report['rows'])
    assert all(row['metrics']['nodes'] == 11 for row in report['rows'])
    assert report['summary']['guided']['successes'] == 2
    assert report['summary']['unguided']['successes'] == 2
