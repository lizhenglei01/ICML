"""Reproduce and archive the original Office lineage scores and paired outcomes."""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
from zipfile import BadZipFile

from automatic_business_eval import MODELS, grade_submission, source_unchanged
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_office import equal_value, read_observations
from office_lineage_eval import CASES, VARIANTS
from research_archive import ROOT, Archive, digest, read, refresh_docs, verify_inventory, write


def analyze_trial(route, task, directory, frozen):
    run = read(directory / 'run.json')
    package, workspace = Path(frozen['package']), directory / 'submission'
    if not source_unchanged(frozen) or digest(package.parent / 'proof.json') != frozen['lineage_proof_sha256']:
        raise ValueError(f'Frozen evaluation evidence differs for {task}')
    if any(digest(workspace / name) != checksum for name, checksum in run.get('submission_sha256', {}).items()):
        raise ValueError(f'Submitted evidence differs for {route}/{task}')
    domain, variant = task.split('__')
    status = run['status']
    requests = sorted({item['status'] for item in run.get('provider_requests', [])})
    warnings = str(run.get('trace', {}).get('runtime_events', ())).lower()
    outcome = {'route': route, 'model': MODELS[route], 'task': task, 'domain': domain,
               'variant': variant, 'original_status': status, 'original_pass': run.get('native_pass'),
               'reviewed_pass': None, 'provider_statuses': requests, 'wall_seconds': run.get('wall_seconds')}
    if status != 'COMPLETED':
        completed = (status == 'RUN_ERROR' and run.get('trace', {}).get('usage')
                     and run.get('modified_files') and (directory / 'completion/completion.txt').is_file())
        if not completed:
            if 402 in requests or 'arrearage' in warnings or 'insufficient balance' in warnings:
                reason = 'billing'
            elif 429 in requests:
                reason = 'rate_limit'
            else:
                reason = 'execution'
            return outcome | {'availability': reason}, None
    oracle = read(package / 'private' / frozen['oracle_file'])
    score = grade_submission(workspace, oracle, frozen)
    official = directory / 'native_evaluation.json'
    if status == 'COMPLETED' and score != read(official):
        raise ValueError(f'Could not reproduce original native score for {route}/{task}')

    observations = {}
    expected_by_evidence = {row['evidence_id']: row for row in oracle['evidence_checks']}
    failures = [row['object'] for row in score['checks'] if not row['pass']]
    for binding in oracle['bindings']:
        if binding['role'] != 'output':
            continue
        evidence = binding['evidence_id']
        try:
            actual = read_observations(workspace, [binding])[0]['value']
        except (ValueError, TypeError, KeyError, OSError, IndexError, AttributeError, BadZipFile) as exc:
            observations[evidence] = {'matches': False, 'read_error': type(exc).__name__}
        else:
            expected = expected_by_evidence[evidence]
            observations[evidence] = {'matches': equal_value(actual, expected['after']),
                                      'stale': equal_value(actual, expected['before']),
                                      'actual': actual, 'expected': expected['after']}
    mismatches = [binding for binding in oracle['bindings']
                  if binding['role'] == 'output' and not observations[binding['evidence_id']]['matches']]
    if any(not binding['node_id'].startswith('issued.') for binding in mismatches):
        first = '更正没有写入指定的 Excel 记录或该记录无法读回'
    elif any(binding['node_id'].startswith(('issued.roster', 'issued.report.')) for binding in mismatches):
        first = 'Word 正式名单或汇总与 GT 不符。上游原因未确定'
    elif mismatches:
        first = 'Word 正式名单与汇总正确，Excel 或 PPT 发布标记出现偏差'
    elif failures:
        first = '业务输出读回正确，原生结构或被保护内容检查出现差异'
    else:
        first = None
    outcome.update(availability='scored' if status == 'COMPLETED' else 'scored_after_transient_warning',
                   reviewed_pass=score['pass'], score_groups=score['groups'], first_observed_deviation=first,
                   deviations=[{'id': item['evidence_id'], 'file': item['file'], 'label': item['label']}
                               for item in mismatches])
    return outcome, {'observations': observations, 'raw_failures': failures, 'reviewed_score': score}


def report(source, run_dir, rejected):
    plan = read(run_dir / 'plan.json')
    if (plan['preflight_only'] or plan['models'] != MODELS or plan['planned_trials'] != 27
            or len(plan['launch_order']) != 27 or len({tuple(item) for item in plan['launch_order']}) != 27
            or plan['shuffle_seed'] is None):
        raise ValueError('Expected the registered shuffled 27-session run')
    build = read(source / 'summary.json')
    recorded = read(run_dir / 'results.json')
    analysis, rows = {}, []
    for route, task in plan['launch_order']:
        directory = run_dir / route / task
        if recorded[route][task] != read(directory / 'run.json'):
            raise ValueError(f'Inconsistent raw record for {route}/{task}')
        outcome, evidence = analyze_trial(route, task, directory, plan['packages'][task])
        rows.append(outcome)
        if evidence is not None:
            analysis[f'{route}/{task}'] = evidence
    index = {(row['route'], row['domain'], row['variant']): row for row in rows}
    paired = []
    for domain in CASES:
        for route in MODELS:
            a, b, c = (index[route, domain, key] for key in VARIANTS)
            paired.append({'domain': domain, 'model': MODELS[route],
                           'A': a['reviewed_pass'], 'B': b['reviewed_pass'], 'C': c['reviewed_pass'],
                           'available': [trial['availability'] for trial in (a, b, c)],
                           'first_deviations': {trial['variant']: trial['first_observed_deviation']
                                                for trial in (a, b, c) if trial.get('first_observed_deviation')}})
    verified = [trial['reviewed_pass'] for trial in rows if trial['reviewed_pass'] is not None]
    attempts = [{'run_id': path.parent.name, 'cases': read(path)['cases']} for path in rejected]
    package_summary = {domain: {key: proof[key] for key in
                                ('intermediate', 'intermediate_rows', 'group_metrics', 'no_shortcut')}
                       for domain, proof in build['cases'].items()}
    summary = {'frozen_cases': len(build['cases']), 'frozen_packages': len(build['packages']),
               'construction': package_summary,
               'construction_rejections': [{'run_id': item['run_id'],
                                             'cases': {key: row['reason'] for key, row in item['cases'].items()
                                                       if row.get('status') == 'rejected'}}
                                            for item in attempts],
               'planned': len(rows), 'scored': len(verified), 'passed': sum(verified),
               'original_statuses': dict(Counter(trial['original_status'] for trial in rows)),
               'availability': dict(Counter(trial['availability'] for trial in rows)),
               'paired': paired, 'trials': rows}
    archive = Archive('office_lineage_study', plan['run_id'])
    archive.tree(source, 'construction', 'frozen_source_reference_and_proofs')
    for domain, (prior, _, _, _) in CASES.items():
        private = prior / 'private'
        graph = private / 'graph.json'
        if digest(graph) != build['cases'][domain]['origin_graph_sha256']:
            raise ValueError(f'Origin graph mismatch for {domain}')
        for path in (graph, private / 'truth.json'):
            archive.add(path, Path('origin') / domain / path.name, 'original_graph_and_truth')
    archive.tree(run_dir, 'runs', 'raw_agent_workspace_trajectory_and_scores')
    archive.derived('construction/attempts.json', attempts, 'earlier_construction_attempts')
    archive.derived('diagnostics/observations.json', analysis, 'native_readback_diagnostics')
    write(archive.public / 'test_summary.json', summary)
    archive.seal('Office 中间汇总表有无对照', 'office_lineage_study',
                 {'build_commit': plan['base_commit'], 'plan_sha256': digest(run_dir / 'plan.json'),
                  'build_sha256': digest(source / 'summary.json'), 'shuffle_seed': plan['shuffle_seed'],
                  'effort': plan['effort_requested'], 'historical_scores_replaced': False})
    verify_inventory(archive.private, read(archive.public / 'manifest.json')['private_archive']['inventory_sha256'])
    refresh_docs()
    print(f"Scored {len(verified)}/{len(rows)}, {sum(verified)} passed", flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--run', required=True, type=Path)
    parser.add_argument('--rejected-build', type=Path, action='append', default=[])
    args = parser.parse_args()
    report(args.source, args.run, args.rejected_build)
