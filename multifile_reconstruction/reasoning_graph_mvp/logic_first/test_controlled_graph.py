"""Dependency-free tests of the bounded structural search."""
from dataclasses import replace
import math

import pytest

from multifile_reconstruction.reasoning_graph_mvp.logic_first.controlled_graph import (
    ControlledSearch, GraphConfig, Rule, SearchFailure, Terminal, measure,
)
from multifile_reconstruction.reasoning_graph_mvp.logic_first.controlled_program import (
    distance, graph_fingerprint, split_program, validate_history,
)


def rule(node, *inputs, op='NUM', function='metric', score=1.0):
    return Rule(node, node, function, op, tuple(inputs), {}, score)


def infer(rule, inputs):
    if rule.op == 'NUM' and all(x == 'number' for x in inputs):
        return 'number'
    if rule.op == 'TEXT' and all(x == 'number' for x in inputs):
        return 'text'
    if rule.op in {'GOOD', 'BAD'} and all(x == 'number' for x in inputs):
        return 'number'
    raise ValueError('Incompatible test operator schema')


def terminal(selected, main):
    return Terminal(tuple(sorted(selected)), 1.0, 0.0)


def fixture():
    # Two alternative length-D main paths may end at count or channel.
    rules = [rule('shortage', 'orders'), rule('approved', 'orders'),
             rule('eligible', 'shortage', 'approved'), rule('roster', 'eligible'),
             rule('count', 'roster'), rule('channel', 'roster')]
    config = GraphConfig(depth=4, nodes=6, max_in=2, max_out=2, branch_depth=1,
                         exact_branch_depth=True, rollouts=3, seed=42)
    return rules, config


def test_exact_depth_size_branch_and_degree_bounds():
    rules, config = fixture()
    result = ControlledSearch({'orders': 'number'}, ('count', 'channel'), rules, config, infer, terminal).search()
    assert result.measures.depth == 4
    assert result.measures.nodes == 6
    assert result.measures.max_in == 2
    assert result.measures.max_out == 2
    assert result.measures.branch_depth == 1
    assert len(result.main) == 4
    selected = {r.node: r for r in result.rules}
    for left, right in zip(result.main, result.main[1:]):
        assert left in selected[right].inputs
    assert selected[result.main[0]].inputs == ('orders',)
    assert result.diagnostics['completed_rollouts'] > 0
    assert result.diagnostics['checks'] <= config.max_checks


def test_seed_is_reproducible_and_input_order_independent():
    rules, config = fixture()
    def run(items):
        return ControlledSearch({'orders': 'number'}, ('count', 'channel'), items, config, infer, terminal).search()
    a, b = run(rules), run(list(reversed(rules)))
    assert a.main == b.main
    assert [r.key() for r in a.rules] == [r.key() for r in b.rules]
    assert a.decisions == b.decisions
    assert a.diagnostics == b.diagnostics


def test_incremental_schema_rejects_bad_branch_and_cycle():
    rules = [rule('a', 'src'), rule('b', 'a'), rule('root', 'b'),
             rule('side', 'src'), rule('side', 'text'), rule('side', 'loop'),
             rule('text', 'src', op='TEXT'), rule('loop', 'side')]
    cfg = GraphConfig(3, 4, 1, 1, 1, rollouts=2, seed=4)
    result = ControlledSearch({'src': 'number'}, ('root', 'side'), rules, cfg, infer, terminal).search()
    assert {r.node for r in result.rules} == {'a', 'b', 'root', 'side'}
    assert next(r for r in result.rules if r.node == 'side').inputs == ('src',)
    assert result.diagnostics['rejected']['node_budget'] >= 1
    # Explicit cycle and type failure checks at the partial-state boundary.
    search = ControlledSearch({'src': 'number'}, ('root', 'side'), rules,
                              replace(cfg, nodes=5, branch_depth=2), infer, terminal)
    assert search._add({'side': rule('side', 'loop')}, rule('loop', 'side'), ('a', 'b', 'root')) is None
    assert search.diag.rejected['cycle'] == 1
    assert search._add({'text': rule('text', 'src', op='TEXT')}, rule('side', 'text'), ('a', 'b', 'root')) is None
    assert search.diag.rejected['operator_schema'] == 1


def test_reward_guidance_matches_average_rollout_probability():
    rules = [rule('a', 'src'), rule('b', 'a'), rule('root', 'b'),
             rule('side', 'src', op='GOOD'), rule('side', 'src', op='BAD')]
    cfg = GraphConfig(3, 4, 1, 1, 1, rollouts=4, weights=(0.0, 2.0, 0.0), epsilon=0.1, seed=8)
    def value(selected, main):
        return Terminal(None, 1.0 if selected['side'].op == 'GOOD' else 0.0, 0.0)
    result = ControlledSearch({'src': 'number'}, ('root', 'side'), rules, cfg, infer, value).search()
    choice = result.decisions[-1]
    r = math.exp(2.0) if choice['op'] == 'GOOD' else 1.0
    assert choice['lookahead_reward'] == pytest.approx(r)
    assert choice['conditional_probability'] == pytest.approx((r + cfg.epsilon) / (math.exp(2) + 1 + 2*cfg.epsilon))
    assert result.diagnostics['rollouts'] == 8
    assert result.diagnostics['completed_rollouts'] == 8
    assert result.diagnostics['terminal_cache_hits'] >= 6


def test_failed_rollout_is_zero_and_local_backtracking_recovers():
    rules = [rule('a', 'src'), rule('b', 'a'), rule('root', 'b'),
             rule('side', 'src', op='GOOD'), rule('side', 'src', op='BAD')]
    cfg = GraphConfig(3, 4, 1, 1, 1, rollouts=2, seed=9)
    def validate(selected, main):
        if selected['side'].op == 'BAD':
            raise ValueError('Independent verification rejected this terminal')
        return Terminal(None, 1.0, 0.0)
    result = ControlledSearch({'src': 'number'}, ('root', 'side'), rules, cfg, infer, validate).search()
    assert result.decisions[-1]['op'] == 'GOOD'
    assert result.diagnostics['rollouts'] == 4
    assert result.diagnostics['completed_rollouts'] == 2
    assert result.diagnostics['rejected']['terminal_validation'] == 1


def test_unguided_ablation_still_enforces_constraints():
    rules, cfg = fixture()
    result = ControlledSearch({'orders': 'number'}, ('count', 'channel'), rules, replace(cfg, rollouts=0),
                              infer, terminal).search()
    assert result.measures.nodes == cfg.nodes
    assert result.diagnostics['rollouts'] == 0
    assert all(row['lookahead_reward'] == 0 for row in result.decisions)


def test_no_feasible_degree_configuration_is_rejected():
    rules, cfg = fixture()
    with pytest.raises(SearchFailure, match='No feasible') as error:
        ControlledSearch({'orders': 'number'}, ('count', 'channel'), rules, replace(cfg, max_in=1),
                         infer, terminal).search()
    assert error.value.diagnostics['rejected']['depth_or_degree'] > 0


def test_budget_exhaustion_returns_no_unverified_graph():
    rules, cfg = fixture()
    with pytest.raises(SearchFailure, match='budget exhausted') as error:
        ControlledSearch({'orders': 'number'}, ('count', 'channel'), rules, replace(cfg, max_checks=1),
                         infer, terminal).search()
    assert error.value.diagnostics['checks'] == 1


def test_forward_policy_split_and_structural_novelty():
    rules, _ = fixture()
    selected = {r.node: r for r in rules}
    fwd, policy = split_program(selected, {'orders': 'number'}, 'shortage', 'shortage', ('roster', 'count'))
    assert [r['id'] for r in fwd['nodes']] == ['shortage']
    assert policy['roster'] == 'roster'
    assert len(policy['nodes']) == 5
    first = graph_fingerprint(selected, {'orders'})
    changed = dict(selected, channel=rule('channel', 'eligible', op='GOOD'))
    second = graph_fingerprint(changed, {'orders'})
    assert distance(first, first) == 0
    assert 0 < distance(first, second) <= 1
    assert distance(first, second) == distance(second, first)
    assert validate_history([first]) == [first]


def test_structure_metrics_count_only_computed_outdegree_and_off_main_run():
    selected = {r.node: r for r in [rule('a', 'src'), rule('b', 'a'), rule('c', 'b'),
                                     rule('x', 'src'), rule('y', 'x'), rule('z', 'y', 'a')]}
    m, _ = measure(selected, {'src'}, ('a', 'b', 'c'))
    assert m.depth == 3 and m.branch_depth == 3 and m.max_out == 2 and m.max_in == 2
