"""Run the six composition tests and their conditional identifier follow-up."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import ExitStack
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import subprocess
from time import monotonic

from automatic_business_eval import MODELS, grade_submission, source_unchanged
from office_combo_eval import COMBINATIONS, FACTORS, IDENTIFIERS, compile_combo, make_mapping_pair, validated_old
from office_factor_eval import PRIOR, Case
from office_factor_run import EFFORT, classify, reuse_baseline, score_model, validate_baseline_contract
from research_archive import ROOT, Archive, digest, git, read, refresh_docs, verify_inventory, write

ROUTE = 'gpt62'
LABELS = {'combo': 'office_composition_screen', 'mapping': 'office_handover_mapping'}
TITLES = {'combo': 'Office 两因素交互筛选', 'mapping': 'Office 编号交接对照'}


def verify_prior():
    plan = read(PRIOR / 'plan.json')
    validate_baseline_contract(plan)
    prior = read(FACTORS / 'design.json')
    if (prior['models'][ROUTE] != MODELS[ROUTE] or prior['effort'] != EFFORT
            or any(digest(ROOT / name) != sha for name, sha in prior['source_sha256'].items())):
        raise ValueError('Prior factor execution settings differ from the locked runner')
    return plan


def control_trials(stage, archive):
    plan = verify_prior()
    design = COMBINATIONS if stage == 'combo' else IDENTIFIERS
    trials = {}
    cases = {task.split('__')[0] for task in design}
    for case in sorted(cases):
        row, path = reuse_baseline(Case.load(case), ROUTE, plan)
        trials[f'{case}__base'] = {'pass': row['reviewed_pass'], 'run_sha256': digest(path / 'run.json')}
        archive.tree(path, Path('controls')/case/'base', 'matched_baseline_submission')
    for task, factors in design.items():
        case = task.split('__')[0]
        for variant in factors:
            name = f'{case}__{variant}'
            if name in trials:
                continue
            package = validated_old(name)
            receipt = read(package / 'private/proof.json')
            frozen = read(package / 'private/freeze.json')
            directory = FACTORS / 'runs' / ROUTE / name
            run = read(directory / 'run.json')
            reviewed = classify(directory, frozen, run)
            if reviewed['reviewed_pass'] is not True:
                raise ValueError(f'The prior control did not pass: {name}')
            trials[name] = {'pass': True, 'run_sha256': digest(directory / 'run.json'),
                            'controls': receipt['metrics'], 'oracle_sha256': frozen['oracle_sha256']}
            archive.tree(directory, Path('controls') / case / variant, 'matched_single_factor_submission')
    return trials


def execute(stage, output, previous):
    started = monotonic()
    if stage == 'mapping':
        prior = read(previous / 'summary.json')
        if (len(prior['runs']) != 6 or not all(row['reviewed_pass'] is True for row in prior['runs'])):
            raise ValueError('The registered follow-up requires all six combination trials to pass')
    output.mkdir(parents=True, exist_ok=False)
    parent = output / 'packages'
    parent.mkdir()
    source = (Path(__file__), ROOT / 'office_combo_eval.py', ROOT / 'office_factor_eval.py',
              ROOT / 'office_factor_run.py', ROOT / 'automatic_business_eval.py')
    design = COMBINATIONS if stage == 'combo' else IDENTIFIERS
    lock = {'stage': stage, 'run_id': output.name, 'model': MODELS[ROUTE], 'effort': EFFORT,
            'parallel_trials': 6, 'source_sha256': {p.name: digest(p) for p in source},
            'commit': git('rev-parse', 'HEAD'), 'tasks': design,
            'started_utc': datetime.now(timezone.utc).isoformat(),
            'parent_combo': previous.name if previous else None}
    lock_path = output / 'design.json'
    write(lock_path, lock)
    lock_hash = digest(lock_path)
    archive = Archive(LABELS[stage], output.name)
    archive.add(lock_path, 'design.json', 'preregistered_design')
    controls = control_trials(stage, archive)
    write(output / 'controls.json', controls)
    built = {}
    outputs = []
    failed = {}
    with ExitStack() as stack:
        builder = stack.enter_context(ThreadPoolExecutor(max_workers=6))
        scorer = stack.enter_context(ThreadPoolExecutor(max_workers=6))
        if stage == 'combo':
            construct = {builder.submit(compile_combo, task, parent, lock_hash): task for task in design}
        else:
            construct = {}
            for task, variants in design.items():
                case = task.split('__')[0]
                future = builder.submit(make_mapping_pair, Case.load(case), task, parent,
                                        validated_old(f'{case}__{variants[0]}'), lock_hash)
                construct[future] = task
        pending = {}
        for job in as_completed(construct):
            task = construct[job]
            try:
                payload = job.result()
            except (ValueError, KeyError, ArithmeticError, OSError) as exc:
                failed[task] = str(exc)
                print('CONSTRUCTION_REJECTED', task, failed[task], flush=True)
                continue
            for key, (frozen, evidence) in ({task: payload} if stage == 'combo' else payload).items():
                if not source_unchanged(frozen):
                    raise ValueError(f'Frozen package changed before scheduling: {key}')
                built[key] = {**evidence, 'frozen_after_seconds': round(monotonic() - started, 3)}
                pending[scorer.submit(score_model, ROUTE, key, frozen, output)] = key
                print('FROZEN_QUEUED', key, flush=True)
                archive.tree(Path(frozen['package']), Path('packages') / key, 'frozen_inputs_and_control_errors')
        for job in as_completed(pending):
            row, path = job.result()
            key = pending[job]
            row.update(task=key, finished_after_seconds=round(monotonic() - started, 3),
                       business_error_candidate=row['reviewed_pass'] is False)
            outputs.append(row)
            write(output / 'results.json', outputs)
            archive.tree(path, Path('runs') / key, 'actual_submission_trajectory_and_original_score')
    if any(digest(p) != lock['source_sha256'][p.name] for p in source):
        raise ValueError('The registered software changed during the trial')
    report = {'stage': stage, 'planned_new': 6 if stage == 'combo' else 4,
              'controls': controls, 'builds': built, 'rejected': failed, 'runs': outputs,
              'elapsed_seconds': round(monotonic() - started, 3)}
    write(output / 'summary.json', report)
    archive.add(output / 'summary.json', 'summary.json', 'summary_with_replayed_scores')
    write(archive.public / 'test_summary.json', report)
    archive.seal(TITLES[stage], LABELS[stage], {'design_sha256': lock_hash, 'git_commit': lock['commit']})
    verify_inventory(archive.private, read(archive.public / 'manifest.json')['private_archive']['inventory_sha256'])
    refresh_docs()
    print('RESULT', stage, len(outputs), sum(row['reviewed_pass'] is True for row in outputs),
          report['elapsed_seconds'], flush=True)


def recover_mapping(output):
    """Replay existing outputs after the archived negative score was misnamed."""
    lock_path = output / 'design.json'
    lock = read(lock_path)
    if lock['stage'] != 'mapping' or (output / 'summary.json').exists():
        raise ValueError('Expected an unfinished mapping trial')
    for filename, expected in lock['source_sha256'].items():
        version = subprocess.check_output(['git', 'show', f"{lock['commit']}:{filename}"], cwd=ROOT)
        if sha256(version).hexdigest() != expected:
            raise ValueError(f'Could not locate the original evaluation code for {filename}')
    archive = Archive(LABELS['mapping'], output.name)
    archive.add(lock_path, 'design.json', 'preregistered_design')
    controls = control_trials('mapping', archive)
    if controls != read(output / 'controls.json'):
        raise ValueError('Pre-existing control receipts differ')
    epoch = datetime.fromisoformat(lock['started_utc'])
    builds, runs, repaired = {}, [], []
    tasks = [f'{pair}_{layout}' for pair in IDENTIFIERS for layout in ('direct', 'handover')]
    for task in tasks:
        package = output / 'packages' / task
        private = package / 'private'
        frozen = read(private / 'freeze.json')
        proof = read(private / 'proof.json')
        if proof['design_sha256'] != digest(lock_path) or not source_unchanged(frozen):
            raise ValueError(f'Frozen evidence differs for {task}')
        oracle = read(private / frozen['oracle_file'])
        negative = grade_submission(private / 'negative', oracle, frozen)
        matches = [path for path in private.glob('*_score.json') if read(path) == negative]
        if negative['pass'] or len(matches) != 1:
            raise ValueError(f'The original negative control could not be verified for {task}')
        write(private / 'negative_score.json', negative)
        repaired.append({'task': task, 'original_negative_score': matches[0].name})

        trial = output / 'runs' / ROUTE / task
        run = read(trial / 'run.json')
        if any(digest(trial / 'submission' / name) != expected for name, expected in run['submission_sha256'].items()):
            raise ValueError(f'Original submission differs for {task}')
        elapsed = (datetime.fromisoformat(run['started_utc']) - epoch).total_seconds() + run['wall_seconds']
        diagnosis = classify(trial, frozen, run)
        row = {'task': task, 'case': task.split('__')[0], 'version': task.split('__')[1],
               'route': ROUTE, 'model': MODELS[ROUTE], 'original_status': run['status'],
               'original_pass': run['native_pass'], 'wall_seconds': run['wall_seconds'],
               'finished_after_seconds': round(elapsed, 3), 'reused': False, **diagnosis}
        write(trial / 'diagnosis.json', row)
        runs.append(row)
        builds[task] = proof
        archive.tree(package, Path('packages') / task, 'frozen_inputs_and_control_errors')
        archive.tree(trial, Path('runs') / task, 'actual_submission_trajectory_and_original_score')
    report = {'stage': 'mapping', 'planned_new': 4, 'controls': controls, 'builds': builds, 'rejected': {},
              'runs': runs, 'elapsed_seconds': max(row['finished_after_seconds'] for row in runs),
              'archive_recovered_after_seconds': round((datetime.now(timezone.utc) - epoch).total_seconds(), 3),
              'archive_recovery': {'reason': 'negative score filename was overwritten by a source filename',
                                   'original_receipts': repaired, 'model_calls_added': 0}}
    write(output / 'summary.json', report)
    archive.add(output / 'summary.json', 'summary.json', 'summary_with_replayed_scores')
    write(archive.public / 'test_summary.json', report)
    archive.seal(TITLES['mapping'], LABELS['mapping'], {'design_sha256': digest(lock_path),
                 'git_commit': lock['commit'], 'recovery_git_commit': git('rev-parse', 'HEAD')})
    verify_inventory(archive.private, read(archive.public / 'manifest.json')['private_archive']['inventory_sha256'])
    refresh_docs()
    print('RECOVERED', len(runs), sum(row['reviewed_pass'] is True for row in runs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', required=True, choices=LABELS)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--previous-combo', type=Path)
    parser.add_argument('--recover-mapping', action='store_true')
    args = parser.parse_args()
    if args.recover_mapping:
        if args.stage != 'mapping':
            parser.error('--recover-mapping requires the mapping stage')
        recover_mapping(args.out.resolve())
    elif args.stage == 'mapping' and not args.previous_combo:
        parser.error('--previous-combo is required for the conditional follow-up')
    else:
        execute(args.stage, args.out.resolve(), args.previous_combo)
