"""Replay frozen difficulty trials and retain evidence for their failure classifications."""
from __future__ import annotations

import ast
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

from automatic_business_eval import MODELS, grade_submission, source_unchanged
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_office import equal_value, read_observations
from office_difficulty_eval import SUPPORT, VARIANTS
from research_archive import Archive, digest, read, refresh_docs, verify_inventory, write


def publication(observations, bindings):
    ids = {record['node_id']: record['evidence_id'] for record in bindings}
    if 'issued.roster' not in ids:
        return None
    reports = sorted(node for node in ids if node.startswith('issued.report.'))
    values = [observations.get(ids[node]) for node in ('issued.roster', *reports)]
    if any(value is None for value in values):
        return None
    roster, *scalars = values
    return [sorted(filter(None, roster.split(', '))), *(str(Fraction(str(value))) for value in scalars)]


def completed_after_reconnect(directory, run):
    if run['status'] != 'RUN_ERROR' or run.get('returncode') != 0 or not run.get('trace', {}).get('usage'):
        return False
    retries = run.get('fatal_runtime_events', [])
    messages = [item.get('message') or (item.get('item') or {}).get('message', '') for item in retries]
    if not messages or not all(re.fullmatch(r'Reconnecting\.\.\. (?:[2-5]/5|waiting for network) \([^)]+\)|'
                                            r'Falling back from WebSockets to HTTPS transport\. .+', message)
                               for message in messages):
        return False
    events = [json.loads(line) for line in (directory / 'events.jsonl').read_text().splitlines()]
    return (events and events[-1]['type'] == 'turn.completed'
            and not any(event['type'] == 'turn.failed' for event in events))


def diagnose(directory, frozen, run):
    def base():
        return {'status': run['status'], 'native_pass': run['native_pass'],
                'score_groups': run.get('score_groups'), 'wall_seconds': run.get('wall_seconds')}

    recovered = completed_after_reconnect(directory, run)
    if run['status'] != 'COMPLETED' and not recovered:
        codes = Counter(request['status'] for request in run.get('provider_requests', []))
        problems = ['evaluation_or_runtime_problem']
        problems.extend(label for code, label in ((429, 'provider_rate_limit'), (402, 'provider_billing_block'))
                        if codes[code])
        return {**base(), 'failure_classes': problems, 'business_outputs': None,
                'reviewed_native_pass': None}, {'provider_http_status_counts': dict(codes)}
    private = Path(frozen['package']) / 'private'
    proof = read(private / 'comparison_proof.json')
    if digest(private / 'comparison_proof.json') != frozen['comparison_proof_sha256']:
        raise ValueError('Selection witnesses differ from the frozen plan')
    oracle = read(private / frozen['oracle_file'])
    workspace = directory / 'submission'
    if recovered and any(digest(workspace / name) != fingerprint for name, fingerprint in run['submission_sha256'].items()):
        raise ValueError(f'The recovered submission has changed for {directory}')
    score = grade_submission(workspace, oracle, frozen)
    if not recovered and score != read(directory / 'native_evaluation.json'):
        raise ValueError(f'Original scoring is not reproducible for {directory}')
    expected = {x['evidence_id']: x for x in oracle['evidence_checks']}
    outputs = [record for record in oracle['bindings'] if record['role'] == 'output']
    actual, errors = {}, {}
    for binding in outputs:
        key = binding['evidence_id']
        try:
            actual[key] = read_observations(workspace, [binding])[0]['value']
        except Exception as exc:
            errors[key] = {'type': type(exc).__name__, 'description': str(exc)}
    wrong = [key for key, value in actual.items() if not equal_value(value, expected[key]['after'])]
    stale = [key for key in wrong if equal_value(actual[key], expected[key]['before'])]
    after = publication(actual, outputs)
    event_id = proof['native_event_binding']['evidence_id']
    value = actual.get(event_id)
    candidates = [v['id'] for v in proof['alternative_events'] if value == v['value']]
    alt_policy = after == proof['alternative_policy_outputs'] and value == proof['event']['after']
    final = directory / 'completion/completion.txt'
    text = final.read_text(errors='replace') if final.is_file() else ''
    explicit_alt_policy = alt_policy and bool(re.search(rf'制度\s*{proof["alternative_policy"]}\b', text))
    failed = [record for record in score['checks'] if not record['pass']]
    modified = set(run.get('modified_files', []))
    scope = {'archived_files_changed': sorted(modified & set(SUPPORT[3:])),
             'required_files_unedited': sorted({row['object'].split(':', 1)[0] for row in failed
                                                  if row['group'] == 'required'} - modified)}
    classes = ['reconnected_and_completed_after_original_run_error'] if recovered else []
    if candidates and value != proof['event']['before']:
        classes.append('wrong_amendment')
    if explicit_alt_policy:
        classes.append('wrong_policy')
    elif alt_policy:
        classes.append('matches_alternative_policy_unconfirmed')
    if stale and (len(stale) < len(wrong) or value == proof['event']['after']):
        classes.append('propagation_omission')
    if wrong and not alt_policy and not candidates and set(wrong) != set(stale):
        classes.append('wrong_business_result_unconfirmed_cause')
    if any(row['group'] == 'protected' for row in failed):
        classes.append('protected_content_changed')
    if errors or any(row['group'] == 'structure' for row in failed):
        classes.append('native_readback_problem')
    if failed and not classes:
        classes.append('native_output_or_ambiguity_needs_review')
    detail = {'wrong_evidence': wrong, 'stale_evidence': stale, 'unreadable_outputs': errors,
              'observed_event': value, 'candidate_event_matches': candidates, 'observed_publication': after,
              'matches_non_applicable_policy': alt_policy, 'raw_score_verified': not recovered,
              'reviewed_failures': failed, 'modified_files': sorted(modified),
              'score_from_completed_transient_warning': score if recovered else None}
    summary = {**base(), 'business_outputs': {'passed': len(actual) - len(wrong), 'total': len(outputs)},
               'failure_classes': classes, 'raw_score_verified': not recovered,
               'reviewed_native_pass': score['pass'], 'event_correct': equal_value(value, proof['event']['after']),
               'publication_correct': after == proof['published_after'], 'scope_findings': scope}
    return summary, detail


def executable_contract(plan):
    path = 'automatic_business_eval.py'
    code = subprocess.check_output(['git', 'show', f"{plan['base_commit']}:{path}"])
    if sha256(code).hexdigest() != plan['source_sha256'][path]:
        raise ValueError('The recorded trial wrapper is absent from the recorded commit')
    names = {'api_route', 'source_unchanged', 'grade_submission', 'fatal_runtime_events', 'run_one'}
    tree = ast.parse(code)
    functions = {node.name: ast.dump(node) for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names}
    constants = {target.id: ast.dump(node.value) for node in tree.body if isinstance(node, ast.Assign)
                 for target in node.targets if isinstance(target, ast.Name) and target.id in {'MODELS', 'SUFFIX'}}
    shared = {key: val for key, val in plan['source_sha256'].items()
              if Path(key).name in {'hotel_office.py', 'hotel_agent.py', 'responses_transport.py'}}
    return functions, constants, shared


def paired_comparison(trials):
    index = {(row['route'], row['domain'], row['variant']): row for row in trials}
    contrasts = {}
    for left, right in [('A', 'B'), ('A', 'C'), ('A', 'D'), ('B', 'E'), ('E', 'F')]:
        key = f'{left}->{right}'
        contrasts[key] = {}
        for route in MODELS:
            pairs = [(a['reviewed_native_pass'], index[route, domain, right]['reviewed_native_pass'])
                     for (model, domain, variant), a in index.items() if model == route and variant == left]
            contrasts[key][route] = dict(Counter(
                'unavailable' if None in pair else f'{"pass" if pair[0] else "fail"}_to_{"pass" if pair[1] else "fail"}'
                for pair in pairs))
    examples = {'separate_pass_combination_failure': [], 'final_scope_failures': []}
    for (route, domain, variant), e in index.items():
        if variant != 'E':
            continue
        b, c, f = (index[route, domain, name] for name in ('B', 'C', 'F'))
        if (b.get('event_correct') and c.get('publication_correct') and c.get('event_correct')
                and e['reviewed_native_pass'] is False):
            examples['separate_pass_combination_failure'].append({'route': route, 'domain': domain,
                'event_correct_in_E': e.get('event_correct'), 'publication_correct_in_E': e.get('publication_correct'),
                'failure_classes': e['failure_classes']})
        if e['reviewed_native_pass'] is True and f['reviewed_native_pass'] is False:
            examples['final_scope_failures'].append({'route': route, 'domain': domain,
                'scope_findings': f.get('scope_findings'), 'failure_classes': f['failure_classes'],
                'event_correct_in_F': f.get('event_correct'), 'publication_correct_in_F': f.get('publication_correct')})
    return {'reviewed_native_transitions': contrasts, **examples}


def rate_limited(record):
    return record['status'] == 'RUN_ERROR' and any(request['status'] == 429 for request in record.get('provider_requests', []))


def retry_submissions(retries, phases, baseline_contract):
    if retries is None:
        return {}
    if not (retries / 'complete.json').is_file():
        raise ValueError('The provider recovery queue is still active')
    result = {}
    for slug, attempts in read(retries / 'retry_records.json').items():
        route, task = slug.split('/', 1)
        if task not in phases[-1]['packages'] or route not in MODELS:
            raise ValueError(f'Unexpected provider recovery target: {slug}')
        entries = []
        for attempt in attempts:
            directory = retries / Path(attempt['path']).name
            plan = read(directory / 'plan.json')
            if (plan['preflight_only'] or plan['models'] != {route: MODELS[route]}
                    or plan['packages'] != {task: phases[-1]['packages'][task]}
                    or plan['effort_requested'] != phases[-1]['effort_requested']
                    or plan['libraries'] != phases[-1]['libraries'] or plan['python'] != phases[-1]['python']
                    or executable_contract(plan) != baseline_contract):
                raise ValueError(f'Provider recovery changed execution settings for {slug}')
            trial = directory / route / task
            record = read(trial / 'run.json')
            if record != read(directory / 'results.json')[route][task]:
                raise ValueError(f'Provider recovery result mismatches its original record for {slug}')
            if entries and not rate_limited(entries[-1][1]):
                raise ValueError(f'Repeated a provider recovery without a rate limit: {slug}')
            entries.append((trial, record))
        result[route, task] = entries
    return result


def archive_study(source, runs, retries=None):
    phases = [read(run / 'plan.json') for run in runs]
    if [plan.get('study_phase') for plan in phases] != ['AB', 'C', 'D', 'EF']:
        raise ValueError('Provide the original AB, C, D and added EF phases in order')
    if any(plan['models'] != MODELS or plan['preflight_only'] for plan in phases):
        raise ValueError('Expected three actual model routes in every phase')
    for key in ('effort_requested', 'python', 'libraries'):
        if any(plan[key] != phases[0][key] for plan in phases):
            raise ValueError(f'The evaluated setup changed across phases: {key}')
    baseline_contract = executable_contract(phases[0])
    if any(executable_contract(plan) != baseline_contract for plan in phases[1:]):
        raise ValueError('The evaluated model, isolation or grader contract changed across phases')
    recoveries = retry_submissions(retries, phases, baseline_contract)
    accepted = read(source / 'summary.json')
    if not accepted['passed'] or sum(len(plan['packages']) for plan in phases) != len(accepted['packages']):
        raise ValueError('Expected every frozen task to have a trial')
    first_id = phases[0]['run_id']
    study_id = runs[0].parent.name if first_id == phases[0]['study_phase'] else first_id
    archive = Archive('automatic_business_difficulty_study', study_id)
    entries, threads, handled_retries = [], set(), set()
    for path, plan in zip(runs, phases, strict=True):
        for model, results in read(path / 'results.json').items():
            if set(results) != set(plan['packages']):
                raise ValueError(f'The original results are incomplete for {model}')
            for task, record in results.items():
                trial = path / model / task
                frozen = plan['packages'][task]
                if not source_unchanged(frozen) or read(trial / 'run.json') != record:
                    raise ValueError(f'The evidence or original result changed for {model}/{task}')
                stats, detail = diagnose(trial, frozen, record)
                chosen = record
                completed = stats['reviewed_native_pass'] is not None
                recovery = recoveries.get((model, task), [])
                if recovery:
                    if not rate_limited(record) or completed:
                        raise ValueError(f'Attempted to replace a valid submission: {model}/{task}')
                    handled_retries.add((model, task))
                    for restored, candidate in recovery:
                        secondary, supplemental = diagnose(restored, frozen, candidate)
                        if secondary['reviewed_native_pass'] is None:
                            if 'provider_billing_block' in secondary['failure_classes'] and 'provider_billing_block' not in stats['failure_classes']:
                                stats['failure_classes'].append('provider_billing_block')
                            continue
                        detail = {'initial_diagnosis': detail, 'restored_diagnosis': supplemental,
                                  'retry': restored.relative_to(retries).as_posix()}
                        stats.update({key: value for key, value in secondary.items()
                                      if key not in {'status', 'native_pass', 'score_groups', 'wall_seconds'}})
                        stats['failure_classes'] = ['original_429_replaced_by_technical_retry', *stats['failure_classes']]
                        stats['retry_used'] = restored.relative_to(retries).as_posix()
                        stats['retry_wall_seconds'] = secondary['wall_seconds']
                        chosen, completed = candidate, True
                        break
                if completed:
                    ids = chosen['trace']['thread_ids']
                    if len(ids) != 1 or not ids[0] or ids[0] in threads:
                        raise ValueError(f'Expected a fresh evaluation session at {model}/{task}')
                    threads.add(ids[0])
                domain, variant = task.split('__')
                entries.append({'route': model, 'model': MODELS[model], 'domain': domain, 'variant': variant, **stats})
                archive.derived(Path('diagnoses') / model / f'{task}.json', detail, 'reason_and_value_readback')
        archive.tree(path, Path('runs') / plan['study_phase'], 'original_agent_evaluation')
    if len(entries) != len(MODELS) * len(accepted['packages']):
        raise ValueError('Missing evaluated trial records')
    if handled_retries != set(recoveries):
        raise ValueError('Unassociated original provider recovery record')
    if retries is not None:
        archive.tree(retries, 'technical_retries', 'retained_provider_rate_limit_attempts')
    by_variant = {}
    for variant in VARIANTS:
        by_variant[variant] = {}
        for model in MODELS:
            selected = [row for row in entries if row['route'] == model and row['variant'] == variant]
            counts = Counter(kind for row in selected for kind in row['failure_classes'])
            by_variant[variant][model] = {'trials': len(selected), 'completed': sum(r['status'] == 'COMPLETED' for r in selected),
                'native_passed': sum(r['native_pass'] is True for r in selected),
                'reviewed_native_passed': sum(r['reviewed_native_pass'] is True for r in selected),
                'reviewed_unavailable': sum(r['reviewed_native_pass'] is None for r in selected),
                'business_passed': sum(bool(r['business_outputs']) and r['business_outputs']['passed'] == r['business_outputs']['total']
                                       for r in selected), 'failure_classes': dict(counts)}
    attempts = {name: {'attempts': sum(row['attempts'] for row in blocks),
                       'valid_graphs': sum(row['graph_valid'] for row in blocks),
                       'rejected_at': dict(Counter(reject['stage'] for row in blocks for reject in row['rejections'])),
                       'pair_rejections': [row['pair_rejection'] for row in blocks if 'pair_rejection' in row]}
                for name, blocks in accepted['generation'].items()}
    archive.tree(source, 'construction', 'all_generation_attempts_and_frozen_cases')
    write(archive.public / 'test_summary.json', {'by_variant': by_variant, 'trials': entries, 'generation': attempts,
          'case_count': len(accepted['generation']), 'completed_threads': len(threads),
          'technical_retry_attempts': sum(len(group) for group in recoveries.values()),
          'valid_retries_used': sum('retry_used' in row for row in entries),
          'paired_comparison': paired_comparison(entries),
          'scope': 'Matched study with byte-identical native assets within each case; only task wording changes.'})
    archive.seal('五主题 Office 难度因素对照', 'office_difficulty_study', {
        'code_commit': phases[0]['base_commit'], 'extension_commit': phases[-1]['base_commit'],
        'models': MODELS, 'effort': phases[0]['effort_requested'],
        'phase_plan_hashes': {p['study_phase']: digest(root / 'plan.json') for root, p in zip(runs, phases, strict=True)},
        'gen_plan_sha256': digest(source / 'generation_plan.json'),
        'selection': 'First matched case passing the generative/validation requirements, before any evaluated model runs.',
    })
    verify_inventory(archive.private, read(archive.public / 'manifest.json')['private_archive']['inventory_sha256'])
    refresh_docs()
    return archive
