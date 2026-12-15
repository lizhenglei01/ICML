"""Reproducible offline build + scoring checks. Does not invoke any editing agent."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path

from .controlled_office import build
from .controlled_profiles import PROFILES
from .hotel_agent import freeze_packages
from .hotel_graph import read_json, save_json


def run_case(job):
    root, tier, seed = job
    name = f'{tier}_{seed}'
    directory = root / name
    target = PROFILES[tier]
    result = build(None, None, None, directory, target.config(seed=seed), profile=target, attempts=1)
    row = {'case': name, 'tier': tier, 'seed': seed, 'passed': result['passed']}
    if not result['passed']:
        return {**row, 'rejections': result['rejected_proposals']}
    target.accept(result['measured'])
    frozen = freeze_packages({name: directory / 'case'}, original_oracle=True)[name]
    save_json(directory / 'frozen.json', frozen)
    return {**row, 'measured': result['measured'], 'controls': result['controls'],
            'event_trials': result['search']['event_trials'], 'worlds': result['search']['worlds']}


def run(root, per_tier, first_seed, workers):
    root = Path(root).resolve()
    if per_tier <= 0 or workers <= 0:
        raise ValueError('Expected a positive cohort size and worker count')
    root.mkdir(parents=True, exist_ok=False)
    jobs = [(root, tier, seed) for seed in range(first_seed, first_seed + per_tier) for tier in PROFILES]
    save_json(root / 'plan.json', {'tiers': {k: asdict(v) for k, v in PROFILES.items()},
                                  'first_seed': first_seed, 'per_tier': per_tier, 'graph_attempts': 1})
    rows = []
    with ProcessPoolExecutor(max_workers=min(len(jobs), workers)) as pool:
        for row in pool.map(run_case, jobs):
            rows.append(row)
            print(f"{len(rows)}/{len(jobs)} {row['case']} passed={row['passed']}", flush=True)
    summary = {'passed': all(r['passed'] for r in rows), 'agent_attempts': 0, 'agent_pass_rate': None, 'tiers': {}}
    for tier in PROFILES:
        group = [r for r in rows if r['tier'] == tier and r['passed']]
        summary['tiers'][tier] = {
            'planned': per_tier, 'accepted': len(group),
            'reference_passed': sum(r['controls']['reference'] for r in group),
            'negative_controls': sum(len(r['controls']) - 1 for r in group),
            'false_positives': sum(v for r in group for k, v in r['controls'].items() if k != 'reference'),
            'observed_max_out': sorted({r['measured']['max_out'] for r in group}),
        }
    save_json(root / 'rows.json', rows)
    save_json(root / 'summary.json', summary)
    return summary


def freeze_suite(root):
    """Check the planned population and re-verify public copies before a blind run."""
    root = Path(root)
    plan = read_json(root / 'plan.json')
    if plan['tiers'] != {key: asdict(p) for key, p in PROFILES.items()}:
        raise ValueError('The frozen tiers differ from the registered profiles')
    first, count = plan['first_seed'], plan['per_tier']
    expected = {(tier, seed) for tier in PROFILES for seed in range(first, first + count)}
    rows = read_json(root / 'rows.json')
    if not expected or len(rows) != len(expected) or {(r['tier'], r['seed']) for r in rows} != expected:
        raise ValueError('Missing or duplicate planned cases')
    packages = {}
    for row in rows:
        tier, seed, name = row['tier'], row['seed'], row['case']
        if not row['passed'] or name != f'{tier}_{seed}':
            raise ValueError('Invalid or failed profile case')
        PROFILES[tier].accept(row['measured'])
        packages[name] = root / name / 'case'
    verified = freeze_packages(packages, original_oracle=True)
    for row in rows:
        name, tier = row['case'], row['tier']
        record = verified[name]
        saved = read_json(root / name / 'frozen.json')
        if any(saved[key] != record[key] for key in ('oracle_sha256', 'public_sha256', 'reference_sha256')):
            raise ValueError(f'Frozen asset changed for {name}')
        acceptance = read_json(packages[name] / 'private' / 'acceptance.json')
        if acceptance != {'requested': plan['tiers'][tier], 'measured': row['measured']}:
            raise ValueError('Profile receipt differs from frozen manifest')
        record.update(topic='warehouse', layout=tier, tier=tier, minimum_depth=row['measured']['depth'],
                      minimum_files=row['measured']['minimum_files'])
    return verified


def tier_scores(frozen, reports):
    """Unattempted, preflight, interrupted and unscored tasks have no pass/fail label."""
    scores = {}
    for tier in PROFILES:
        names = [name for name, record in frozen.items() if record['tier'] == tier]
        attempted = [reports.get(name, {}) for name in names]
        scored = [r['native_pass'] for r in attempted if r.get('status') == 'COMPLETED'
                  and type(r.get('native_pass')) is bool and r.get('source_unchanged', True)]
        scores[tier] = dict(planned=len(names), scored=len(scored), passed=sum(scored),
                            unscored=len(names) - len(scored),
                            full_pass_rate=sum(scored) / len(scored) if scored else None)
    return scores


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--per-tier', type=int, default=1)
    parser.add_argument('--first-seed', type=int, default=8128)
    parser.add_argument('--workers', type=int, default=1)
    args = parser.parse_args()
    summary = run(args.out, args.per_tier, args.first_seed, args.workers)
    if not summary['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
