"""Freeze, dispatch and archive Office factor trials without a cross-provider barrier."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import ExitStack
from importlib.metadata import version
import json
from pathlib import Path
import random
from threading import Lock

from automatic_business_eval import MODELS, api_route, grade_submission, run_one, source_unchanged
from office_factor_eval import CASES, DESIGN, PRIOR, SEED, Case, build_one
from office_lineage_report import analyze_trial
from research_archive import Archive, ROOT, digest, git, read, refresh_docs, verify_inventory, write

ROUTES = ('gpt62', 'qwen4')
EFFORT = 'medium'
LABEL = 'office_factor_screen'
OPERATIONAL = {'automatic_business_eval.py', 'hotel_agent.py', 'hotel_office.py',
               'hotel_visibility.py', 'scenario_bench.py', 'scenario_graph.py', 'responses_transport.py'}


def reuse_baseline(case, route, prior_plan):
    task = f'{case.name}__C'
    frozen = prior_plan['packages'][task]
    if not source_unchanged(frozen) or Path(frozen['package']) != case.base:
        raise ValueError('Prior C package hashes did not match the frozen baseline')
    original = PRIOR / route / task
    row, _ = analyze_trial(route, task, original, frozen)
    row.update(case=case.name, version='base', reused=True)
    return row, original


def validate_baseline_contract(plan):
    if (plan['effort_requested'] != EFFORT or any(plan['models'].get(route) != MODELS[route] for route in ROUTES)
            or any(version(name) != old for name, old in plan['libraries'].items())):
        raise ValueError('Model or tool settings differ from the prior baseline')
    checked = {Path(name).name for name, sha in plan['source_sha256'].items()
               if Path(name).name in OPERATIONAL and digest(ROOT / name) == sha}
    if checked != OPERATIONAL:
        raise ValueError('Core runner or scoring hashes differ from the prior baseline')


def classify(directory, frozen, run):
    status = run['status']
    requests = {r['status'] for r in run.get('provider_requests', ())}
    warning = json.dumps(run.get('trace', {}).get('runtime_events', ())).lower()
    package = Path(frozen['package'])
    if not source_unchanged(frozen):
        raise ValueError('Frozen issue materials changed')
    availability = 'scored'
    if status != 'COMPLETED':
        if (status == 'RUN_ERROR' and run.get('trace', {}).get('usage') and run.get('modified_files')
                and (directory / 'completion/completion.txt').is_file()):
            availability = 'scored_after_transient_warning'
        elif 402 in requests or 'arrearage' in warning or 'insufficient balance' in warning:
            return {'availability': 'billing', 'reviewed_pass': None}
        else:
            return {'availability': 'rate_limit' if 429 in requests else 'execution', 'reviewed_pass': None}
    oracle = read(package / 'private/oracle.json')
    score = grade_submission(directory / 'submission', oracle, frozen)
    if status == 'COMPLETED' and score != read(directory / 'native_evaluation.json'):
        raise ValueError('Raw grade did not replay')
    negative = read(package / 'private/negative_score.json')
    failed = [item for item in score['checks'] if not item['pass']]
    bindings = {row['evidence_id']: row for row in oracle['bindings']}
    expected_error = {item['object']: item.get('observed') for item in negative['checks']
                      if not item['pass'] and (item['group'] == 'semantic' or frozen['layout'] == 'V10')}
    observed = {item['object']: item.get('observed') for item in failed if item['object'] in expected_error}
    matched = bool(expected_error) and observed == expected_error
    semantic = [item for item in failed if item['group'] == 'semantic']
    differences = []
    for item in semantic or failed:
        object_name = item['object']
        bound = bindings.get(object_name, {})
        differences.append({'object': object_name, 'label': bound.get('label'), 'file': bound.get('file')})
    return {'availability': availability, 'reviewed_pass': score['pass'], 'reviewed_groups': score['groups'],
            'first_observed_deviation': differences[0] if differences else None,
            'failures': differences, 'matches_constructed_error': matched}


def score_model(route, task, frozen, output):
    trial = output / 'runs' / route / task
    try:
        run = run_one(route, task, frozen, trial, EFFORT)
    except Exception as exc:
        run = {'status': 'HARNESS_ERROR', 'native_pass': None, 'error_type': type(exc).__name__}
        write(trial / 'run.json', run)
    diagnostic = classify(trial, frozen, run)
    case, variant = task.split('__')
    row = {'route': route, 'model': MODELS[route], 'case': case, 'version': variant,
           'original_status': run['status'], 'original_pass': run['native_pass'],
           'wall_seconds': run.get('wall_seconds'), 'reused': False, **diagnostic}
    write(trial / 'diagnosis.json', row)
    return row, trial


def summarize(designs, baseline, outcomes):
    indexed = {(row['case'], row['version'], row['route']): row for row in outcomes}
    references = {(row['case'], row['route']): row for row in baseline}
    result = {}
    for variant, (description, expectation) in DESIGN.items():
        cases = [case for case in CASES if designs.get(f'{case}__{variant}', {}).get('accepted')]
        pairs = []
        for case in cases:
            for route in ROUTES:
                b, v = references[case, route], indexed[case, variant, route]
                pairs.append({'case': case, 'model': MODELS[route], 'base_pass': b['reviewed_pass'],
                              'variant_pass': v['reviewed_pass'], 'variant_status': v['availability'],
                              'matches_constructed_error': v.get('matches_constructed_error', False),
                              'first_observed_deviation': v.get('first_observed_deviation')})
        falls = [row for row in pairs if row['base_pass'] is True and row['variant_pass'] is False]
        repeated = {row['case'] for row in falls if row['matches_constructed_error']}
        priority = ('new_cases' if len(repeated) > 1 else 'repeat_pair' if repeated else
                    'unconfirmed_deviation' if falls else 'no_observed_drop' if cases else 'unvalidated')
        result[variant] = {'factor': description, 'prediction': expectation, 'valid_cases': len(cases),
                           'baseline_passed': sum(row['base_pass'] is True for row in pairs),
                           'jointly_scored': sum(None not in (row['base_pass'], row['variant_pass']) for row in pairs),
                           'drops': len(falls), 'matching_observed_cases': len(repeated),
                           'pairs': pairs, 'retest_priority': priority}
    return result


def execute(output, *, gpt_workers, qwen_workers, builders, previous_attempts):
    output.mkdir(parents=True, exist_ok=False)
    prior_plan = read(PRIOR / 'plan.json')
    validate_baseline_contract(prior_plan)
    sources = (Path(__file__), ROOT / 'office_factor_eval.py', ROOT / 'automatic_business_eval.py')
    order = [(case, variant) for case in CASES for variant in DESIGN]
    random.Random(SEED).shuffle(order)
    design_log = {'commit': git('rev-parse', 'HEAD'), 'factors': DESIGN, 'seed': SEED,
                  'build_queue': order, 'models': {route: MODELS[route] for route in ROUTES},
                  'source_sha256': {path.name: digest(path) for path in sources},
                  'baseline_plan_sha256': digest(PRIOR / 'plan.json'), 'effort': EFFORT,
                  'workers': {'gpt62': gpt_workers, 'qwen4': qwen_workers, 'build': builders},
                  'selected_before_models': list(CASES), 'historical_baseline_reuse': True}
    lock_path = output / 'design.json'
    write(lock_path, design_log)
    design_hash = digest(lock_path)
    archive = Archive(LABEL, output.name)
    archive.add(lock_path, 'design.json', 'preregistered_design')
    if previous_attempts is not None:
        archive.add(previous_attempts, 'validation/earlier_attempts.json', 'pre_model_build_attempts')
    baselines, outcomes, receipts, model_jobs = [], [], {}, {}
    archive_lock = Lock()

    def archived_worker(route, task, frozen):
        row, path = score_model(route, task, frozen, output)
        with archive_lock:
            archive.tree(path, Path('runs') / route / task, 'original_submission_trajectory_and_score')
        return row

    with ExitStack() as stack:
        build = stack.enter_context(ThreadPoolExecutor(max_workers=builders))
        provider = {route: stack.enter_context(ThreadPoolExecutor(max_workers=count)) for route, count in
                    [('gpt62', gpt_workers), ('qwen4', qwen_workers)]}
        contexts = {build.submit(Case.load, name): name for name in CASES}
        pending = {}
        for ready in as_completed(contexts):
            context = ready.result()
            for route in ROUTES:
                row, path = reuse_baseline(context, route, prior_plan)
                baselines.append(row)
                with archive_lock:
                    archive.tree(path, Path('baseline') / route / context.name, 'byte_identical_baseline_submission')
            with archive_lock:
                archive.tree(context.base, Path('baseline/packages') / context.name, 'frozen_baseline_inputs_and_oracle')
            for name, variant in order:
                if name == context.name:
                    task = f'{name}__{variant}'
                    package = output / 'packages' / task
                    future = build.submit(build_one, context, variant, package, run_contract=design_hash)
                    pending[future] = task, package
        for ready in as_completed(pending):
            task, package = pending[ready]
            try:
                frozen, proof = ready.result()
            except (ValueError, KeyError, OSError, ArithmeticError) as exc:
                found = {'accepted': False, 'reason': str(exc)}
                print('REJECTED', task, found['reason'], flush=True)
            else:
                found = {'accepted': True, **proof}
                for route, pool in provider.items():
                    model_jobs[pool.submit(archived_worker, route, task, frozen)] = route, task
                print('FROZEN_QUEUED', task, flush=True)
                with archive_lock:
                    archive.tree(package, Path('packages') / task, 'frozen_variant_reference_and_negative')
            receipts[task] = found
            write(output / 'construction_status.json', receipts)
        for ready in as_completed(model_jobs):
            outcomes.append(ready.result())
            write(output / 'results.json', outcomes)
    for name in sources:
        if digest(name) != design_log['source_sha256'][name.name]:
            raise ValueError('Preregistered source changed during the trial')
    summary = {'builds': receipts, 'baseline': baselines, 'new_trials': outcomes,
               'accepted': sum(row['accepted'] for row in receipts.values()), 'total_candidate_packages': len(receipts),
               'factors': summarize(receipts, baselines, outcomes),
               'status_counts': dict(Counter(row['availability'] for row in outcomes))}
    write(output / 'summary.json', summary)
    archive.add(output / 'construction_status.json', 'validation/build_receipts.json', 'all_candidate_build_receipts')
    archive.add(output / 'results.json', 'results.json', 'finished_model_results')
    write(archive.public / 'test_summary.json', summary)
    archive.seal('Office 候选难度因素筛选', LABEL,
                 {'design_sha256': design_hash, 'git_commit': design_log['commit'], 'baseline_reused': len(baselines)})
    verify_inventory(archive.private, read(archive.public / 'manifest.json')['private_archive']['inventory_sha256'])
    refresh_docs()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--gpt-workers', type=int, default=8)
    parser.add_argument('--qwen-workers', type=int, default=8)
    parser.add_argument('--builders', type=int, default=12)
    parser.add_argument('--previous-attempts', type=Path)
    args = parser.parse_args()
    api_route('qwen4')
    execute(args.out.resolve(), gpt_workers=args.gpt_workers, qwen_workers=args.qwen_workers,
            builders=args.builders, previous_attempts=args.previous_attempts)
