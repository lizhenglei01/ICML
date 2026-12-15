"""Bounded, goal-directed generation of typed DAGs from local rule alternatives.

The search operates on a finite semantic inventory, not on a model's completed
DAG. It selects a main path backward, fills outstanding inputs and other report
roots, checks partial graphs, and uses rollouts to guide stochastic backtracking.
No LLM or Office dependencies are needed by this module.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from graphlib import CycleError, TopologicalSorter
import json
import math
import random
from typing import Any, Callable, Mapping, Sequence


@dataclass(frozen=True)
class GraphConfig:
    depth: int
    nodes: int
    max_in: int
    max_out: int
    branch_depth: int
    exact_branch_depth: bool = False
    rollouts: int = 3
    max_checks: int = 20000
    epsilon: float = 0.05
    weights: tuple[float, float, float] = (1.0, 1.0, 1.0)
    seed: int = 8128

    def __post_init__(self):
        for name in ('depth', 'nodes', 'max_in', 'max_out', 'branch_depth', 'rollouts', 'max_checks', 'seed'):
            if type(getattr(self, name)) is not int:
                raise ValueError(f'{name} must be an integer')
        if not (1 <= self.depth <= self.nodes <= 36):
            raise ValueError('Require 1 <= depth <= nodes <= 36 (existing compiler limit)')
        if self.max_in < 1 or self.max_out < 1 or not 0 <= self.branch_depth <= self.nodes - self.depth:
            raise ValueError('Invalid degree bound or branch depth (outside-main nodes are N-D)')
        if self.exact_branch_depth and self.branch_depth == 0 and self.nodes != self.depth:
            raise ValueError('Exact zero branch depth requires N=D')
        if self.rollouts < 0 or self.max_checks < 1 or not math.isfinite(self.epsilon) or self.epsilon <= 0:
            raise ValueError('Invalid search budget, rollout count or exploration constant')
        if len(self.weights) != 3 or any(not math.isfinite(w) or w < 0 or w > 20 for w in self.weights):
            raise ValueError('Three finite reward weights in [0,20] are required')


@dataclass(frozen=True)
class Rule:
    node: str
    label: str
    function: str
    op: str
    inputs: tuple[str, ...]
    params: Mapping[str, Any]
    semantic_score: float = 1.0

    def __post_init__(self):
        if not all(isinstance(x, str) and x for x in (self.node, self.label, self.function, self.op)):
            raise ValueError('Nonempty node, label, function and operator required')
        if not self.inputs or len(set(self.inputs)) != len(self.inputs) or not all(isinstance(x, str) and x for x in self.inputs):
            raise ValueError('Each rule requires distinct named inputs')
        if not isinstance(self.params, Mapping) or not math.isfinite(self.semantic_score) or not 0 <= self.semantic_score <= 1:
            raise ValueError('Invalid operator parameters or semantic score')

    def program_node(self) -> dict:
        return {'id': self.node, 'label': self.label, 'op': self.op,
                'inputs': list(self.inputs), 'params': dict(self.params)}

    def key(self) -> str:
        return json.dumps(self.program_node(), ensure_ascii=False, sort_keys=True, allow_nan=False)


@dataclass(frozen=True)
class Measures:
    depth: int
    nodes: int
    max_in: int
    max_out: int
    branch_depth: int


@dataclass
class Diagnostics:
    checks: int = 0
    main_paths: int = 0
    rejected: Counter = field(default_factory=Counter)
    rollouts: int = 0
    completed_rollouts: int = 0
    terminal_checks: int = 0
    terminal_cache_hits: int = 0
    backtracks: int = 0

    def json(self):
        return {**asdict(self), 'rejected': dict(self.rejected)}


@dataclass(frozen=True)
class Terminal:
    payload: Any
    calculation_quality: float
    diversity: float


@dataclass(frozen=True)
class SearchResult:
    rules: tuple[Rule, ...]
    main: tuple[str, ...]
    measures: Measures
    terminal: Terminal
    semantic_quality: float
    reward: float
    decisions: tuple[dict, ...]
    diagnostics: dict


class SearchFailure(ValueError):
    def __init__(self, message, diagnostics):
        super().__init__(message)
        self.diagnostics = diagnostics


class ConstraintViolation(ValueError):
    pass


def required_nodes(selected: Mapping[str, Rule], targets: Sequence[str], sources: set[str]) -> set[str]:
    return (set(targets) | {p for r in selected.values() for p in r.inputs}) - sources


def measure(selected: Mapping[str, Rule], sources: set[str], main: Sequence[str]) -> tuple[Measures, tuple[str, ...]]:
    """Partial depth/branch metrics are lower bounds while dependencies are unresolved.

    Source collections are layer zero. max_in counts all explicitly bound data
    inputs, max_out counts edges from computed (including pending) nodes only.
    Branch depth counts a consecutive run of computed nodes outside the chosen
    main path; a path entering the main chain resets that run.
    """
    try:
        order = tuple(TopologicalSorter({key: rule.inputs for key, rule in selected.items()}).static_order())
    except CycleError as exc:
        raise ConstraintViolation('cycle') from exc
    depth, branch, out = {}, {}, Counter()
    main_set = set(main)
    for key in order:
        if key not in selected:
            depth[key] = branch[key] = 0
            continue
        rule = selected[key]
        depth[key] = 1 + max(depth[p] for p in rule.inputs)
        branch[key] = 0 if key in main_set else 1 + max(branch[p] for p in rule.inputs)
        out.update(p for p in rule.inputs if p not in sources)
    return Measures(max(depth.values(), default=0), len(selected),
                    max((len(r.inputs) for r in selected.values()), default=0),
                    max(out.values(), default=0), max(branch.values(), default=0)), order


def useful_slots(sources, targets, inventory):
    """Upper bound on usable distinct nodes, excluding orphans and ungrounded cycles."""
    available = set(sources)
    while True:
        added = {r.node for r in inventory if available.issuperset(r.inputs)} - available
        if not added:
            break
        available.update(added)
    needed = set(targets)
    while True:
        added = {k for r in inventory if r.node in needed and available.issuperset(r.inputs)
                 for k in r.inputs} - needed
        if not added:
            return (needed & available) - set(sources)
        needed.update(added)


class ControlledSearch:
    def __init__(self, sources: Mapping[str, Any], targets: Sequence[str], inventory: Sequence[Rule],
                 config: GraphConfig, infer: Callable[[Rule, list[Any]], Any],
                 validate_terminal: Callable[[Mapping[str, Rule], tuple[str, ...]], Terminal],
                 validate_partial: Callable[[Mapping[str, Rule]], None] | None = None):
        self.sources = dict(sources)
        self.source_ids = set(sources)
        self.targets = tuple(targets)
        self.cfg = config
        self.infer = infer
        self.validate_terminal = validate_terminal
        self.validate_partial = validate_partial
        self.rng = random.Random(config.seed)
        self.diag = Diagnostics()
        self.cache = {}
        self.pool: dict[str, list[Rule]] = defaultdict(list)
        keys = set()
        for rule in inventory:
            if rule.node in self.source_ids:
                raise ValueError('Operation IDs must not shadow source IDs')
            key = rule.key()
            if key not in keys:
                keys.add(key)
                self.pool[rule.node].append(rule)
        known = self.source_ids | set(self.pool)
        if not self.source_ids or not self.targets or len(set(self.targets)) != len(self.targets):
            raise ValueError('Distinct targets and at least one source are required')
        if not set(self.targets) <= self.pool.keys():
            raise ValueError('Each target must have a candidate producing rule')
        if any(not set(rule.inputs) <= known for rules in self.pool.values() for rule in rules):
            raise ValueError('Candidate inventory contains undeclared input IDs')
        count = len(useful_slots(self.source_ids, targets, inventory))
        if config.nodes > count:
            raise ValueError(f'Inventory has {count} usable distinct nodes, need N={config.nodes}. '
                             f'Connect at least {config.nodes - count} more productive slots to the target(s).')
        # Stable order independent of author ordering; seed controls all sampling.
        for rules in self.pool.values():
            rules.sort(key=Rule.key)

    def _budget(self):
        if self.diag.checks >= self.cfg.max_checks:
            raise SearchFailure('Candidate-check budget exhausted; no accepted graph returned', self.diag.json())
        self.diag.checks += 1

    def _check(self, selected, main):
        m, order = measure(selected, self.source_ids, main or ())
        c = self.cfg
        pending = required_nodes(selected, self.targets, self.source_ids)
        if len(set(selected) | pending) > c.nodes:
            raise ConstraintViolation('node_budget')
        if m.depth > c.depth or m.max_in > c.max_in or m.max_out > c.max_out:
            raise ConstraintViolation('depth_or_degree')
        if main is not None and m.branch_depth > c.branch_depth:
            raise ConstraintViolation('branch_depth')
        if self.validate_partial is not None:
            self.validate_partial(selected)
        schemas = dict(self.sources)
        for key in order:
            if key in selected and all(p in schemas for p in selected[key].inputs):
                rule = selected[key]
                try:
                    schemas[key] = self.infer(rule, [schemas[p] for p in rule.inputs])
                except (ValueError, TypeError, KeyError, ArithmeticError) as exc:
                    raise ConstraintViolation('operator_schema') from exc
        return m

    def _add(self, selected, rule, main):
        self._budget()
        state = {**selected, rule.node: rule}
        try:
            self._check(state, main)
            return state
        except (ValueError, TypeError, KeyError, ArithmeticError) as exc:
            self.diag.rejected[str(exc) if isinstance(exc, ConstraintViolation) else 'partial_validation'] += 1
            return None

    def _draw(self, options, weights=None):
        """Three-level conditional sampling: function -> operator -> instance.

        Uniform conditional proposal in rollouts. With reward weights the
        marginal group sums preserve p(a) proportional to its supplied weight.
        """
        by_func = defaultdict(list)
        for i, rule in enumerate(options):
            by_func[rule.function].append(i)
        def pick(groups):
            names = sorted(groups)
            if weights is None:
                return self.rng.choice(names)
            return self.rng.choices(names, weights=[sum(weights[i] for i in groups[n]) for n in names], k=1)[0]
        indices = by_func[pick(by_func)]
        by_op = defaultdict(list)
        for i in indices:
            by_op[options[i].op].append(i)
        indices = by_op[pick(by_op)]
        return (self.rng.choice(indices) if weights is None else
                self.rng.choices(indices, weights=[weights[i] for i in indices], k=1)[0])

    def _pending(self, selected):
        return required_nodes(selected, self.targets, self.source_ids) - selected.keys()

    def _extensions(self, selected, main):
        pending = self._pending(selected)
        if not pending:
            return []
        # Most constrained outstanding input first, deterministic ties.
        key = min(pending, key=lambda k: (len(self.pool[k]), k))
        out = []
        for rule in self.pool[key]:
            state = self._add(selected, rule, main)
            if state is not None:
                out.append((rule, state))
        return out

    def _terminal(self, selected, main):
        if self._pending(selected):
            return None
        # All operations must be ancestors of some final target by construction.
        m, order = measure(selected, self.source_ids, main)
        c = self.cfg
        if (m.nodes != c.nodes or m.depth != c.depth or m.max_in > c.max_in or m.max_out > c.max_out
                or m.branch_depth > c.branch_depth or
                (c.exact_branch_depth and m.branch_depth != c.branch_depth)):
            self.diag.rejected['terminal_structure'] += 1
            return None
        cache_key = (tuple(main), tuple(sorted(rule.key() for rule in selected.values())))
        if cache_key in self.cache:
            self.diag.terminal_cache_hits += 1
            return self.cache[cache_key]
        self.diag.terminal_checks += 1
        try:
            self._check(selected, main)
            terminal = self.validate_terminal(selected, main)
            qs = sum(rule.semantic_score for rule in selected.values()) / len(selected)
            q = (qs, terminal.calculation_quality, terminal.diversity)
            if any(not math.isfinite(x) or not 0 <= x <= 1 for x in q):
                raise ValueError('Terminal quality components must be in [0,1]')
            reward = math.exp(sum(w * x for w, x in zip(c.weights, q)))
            result = (terminal, qs, reward, m, tuple(selected[k] for k in order if k in selected))
        except (ValueError, TypeError, KeyError, ArithmeticError) as exc:
            self.diag.rejected['terminal_validation'] += 1
            result = None
        self.cache[cache_key] = result
        return result

    def _rollout(self, state, main):
        self.diag.rollouts += 1
        while self._pending(state):
            options = self._extensions(state, main)
            if not options:
                return 0.0
            state = options[self._draw([r for r, _ in options])][1]
        result = self._terminal(state, main)
        if result is None:
            return 0.0
        self.diag.completed_rollouts += 1
        return result[2]

    def _complete(self, selected, main, trace=()):
        if not self._pending(selected):
            result = self._terminal(selected, main)
            if result:
                terminal, qs, reward, m, rules = result
                return SearchResult(rules, main, m, terminal, qs, reward, trace, self.diag.json())
            return None
        extensions = self._extensions(selected, main)
        if not extensions:
            return None
        k = self.cfg.rollouts
        estimates = [sum(self._rollout(state, main) for _ in range(k)) / k if k else 0.0
                     for _, state in extensions]
        weights = [estimate + self.cfg.epsilon for estimate in estimates]
        while extensions:
            ix = self._draw([r for r, _ in extensions], weights)
            rule, state = extensions.pop(ix)
            estimate = estimates.pop(ix)
            probability = weights[ix] / sum(weights)
            weights.pop(ix)
            record = {'node': rule.node, 'function': rule.function, 'op': rule.op,
                      'inputs': list(rule.inputs), 'params': dict(rule.params),
                      'lookahead_reward': estimate, 'conditional_probability': probability}
            found = self._complete(state, main, trace + (record,))
            if found:
                return found
            self.diag.backtracks += 1
        return None

    def _main_paths(self, key, reverse_path, selected):
        # Select a path from target to source first. Other inputs are obligations
        # filled by the subsequent constrained expansion, not a prebuilt DAG.
        if key in self.source_ids:
            if len(reverse_path) != self.cfg.depth:
                return None
            main = tuple(reversed(reverse_path))
            self.diag.main_paths += 1
            try:
                self._check(selected, main)
            except (ValueError, TypeError, KeyError, ArithmeticError):
                self.diag.rejected['main_path_constraints'] += 1
                return None
            return self._complete(selected, main)
        if key in reverse_path or len(reverse_path) >= self.cfg.depth:
            return None
        choices = list(self.pool[key])
        while choices:
            rule = choices.pop(self._draw(choices))
            state = self._add(selected, rule, None)
            if state is None:
                continue
            parents = list(rule.inputs)
            self.rng.shuffle(parents)
            for parent in parents:
                found = self._main_paths(parent, reverse_path + (key,), state)
                if found:
                    return found
                self.diag.backtracks += 1
        return None

    def search(self):
        roots = list(self.targets)
        self.rng.shuffle(roots)
        for root in roots:
            found = self._main_paths(root, (), {})
            if found:
                return found
        raise SearchFailure('No feasible graph in the supplied inventory and search budget', self.diag.json())
