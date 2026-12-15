"""Paired ablation of reward guidance on a frozen semantic inventory.

Run graph generation only; no API calls, no Office rendering. Each pair shares
sources, candidate rules, structure bounds, seed and independent validation
worlds. This isolates guidance, not the cost of the LLM proposal stage.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, replace
import json
from pathlib import Path
from statistics import mean
from time import perf_counter

from .controlled_graph import GraphConfig, SearchFailure
from .controlled_program import generate, validate_history


def compare(observations, inventory, level, config, seeds, *, history=(), validation_worlds=8,
            minimum_valid_worlds=4):
    from .unified_program import compile_objects

    if config.rollouts <= 0:
        raise ValueError('The guided configuration requires at least one rollout')
    base, schemas = compile_objects(observations)
    if not seeds or len(set(seeds)) != len(seeds):
        raise ValueError('Provide distinct paired seeds')
    rows = []
    for seed in seeds:
        for name, k in [('unguided', 0), ('guided', config.rollouts)]:
            trial = replace(config, seed=seed, rollouts=k)
            started = perf_counter()
            row = {'mode': name, 'seed': seed, 'rollouts_per_candidate': k}
            try:
                _, _, _, diagnostics = generate(
                    base, schemas, inventory, level, trial, history=history,
                    validation_worlds=validation_worlds, minimum_valid_worlds=minimum_valid_worlds)
                row.update(passed=True, metrics=diagnostics['metrics'], quality=diagnostics['quality'],
                           reward=diagnostics['reward'], fingerprint=diagnostics['fingerprint'],
                           search=diagnostics['search'], main_chain=diagnostics['main_chain'])
            except SearchFailure as exc:
                row.update(passed=False, reason=str(exc), search=exc.diagnostics)
            # Input/implementation errors deliberately propagate, not counted as search failures.
            row['seconds'] = perf_counter() - started
            rows.append(row)
    summary = {}
    for mode in ('unguided', 'guided'):
        selected = [row for row in rows if row['mode'] == mode]
        passed = [row for row in selected if row['passed']]
        summary[mode] = {'trials': len(selected), 'successes': len(passed),
                         'success_rate': len(passed) / len(selected),
                         'mean_candidate_checks': mean(row['search']['checks'] for row in selected),
                         'mean_terminal_checks': mean(row['search']['terminal_checks'] for row in selected),
                         'mean_backtracks': mean(row['search']['backtracks'] for row in selected),
                         'mean_seconds': mean(row['seconds'] for row in selected),
                         'mean_reward_on_successes': mean(row['reward'] for row in passed) if passed else None}
    return {'config': asdict(config), 'level': level, 'seeds': list(seeds), 'history': list(history),
            'validation_worlds': validation_worlds, 'minimum_valid_worlds': minimum_valid_worlds,
            'rows': rows, 'summary': summary,
            'scope': 'frozen-inventory graph search only; paired success and compute cost, not LLM or Office cost'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--observations', required=True, type=Path)
    parser.add_argument('--inventory', required=True, type=Path)
    parser.add_argument('--level', type=int, choices=(1, 2, 3, 4), required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--depth', type=int, required=True)
    parser.add_argument('--nodes', type=int, required=True)
    parser.add_argument('--max-in', type=int, required=True)
    parser.add_argument('--max-out', type=int, required=True)
    parser.add_argument('--branch-depth', type=int, required=True)
    parser.add_argument('--exact-branch-depth', action='store_true')
    parser.add_argument('--rollouts', type=int, default=3)
    parser.add_argument('--max-checks', type=int, default=20000)
    parser.add_argument('--epsilon', type=float, default=0.05)
    parser.add_argument('--weights', type=float, nargs=3, default=(1, 1, 1))
    parser.add_argument('--seeds', type=int, nargs='+', default=[11, 22, 33, 44, 55])
    parser.add_argument('--history', type=Path)
    parser.add_argument('--validation-worlds', type=int, default=8)
    parser.add_argument('--minimum-valid-worlds', type=int, default=4)
    args = parser.parse_args()
    try:
        cfg = GraphConfig(args.depth, args.nodes, args.max_in, args.max_out, args.branch_depth,
                          exact_branch_depth=args.exact_branch_depth, rollouts=args.rollouts,
                          max_checks=args.max_checks, epsilon=args.epsilon, weights=tuple(args.weights))
        read = lambda path: json.loads(path.read_text(encoding='utf-8'))
        history = validate_history(read(args.history)) if args.history else []
        report = compare(read(args.observations), read(args.inventory), args.level, cfg, args.seeds,
                         history=history, validation_worlds=args.validation_worlds,
                         minimum_valid_worlds=args.minimum_valid_worlds)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        # Never silently replace archived experimental evidence.
        with args.out.open('x', encoding='utf-8') as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2, allow_nan=False)
            handle.write('\n')
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(report['summary'], ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
