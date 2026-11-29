"""Replay frozen difficulty trials and retain evidence for their failure classifications."""
from __future__ import annotations

from collections import Counter
from fractions import Fraction
from pathlib import Path
import re

from automatic_business_eval import MODELS, grade_submission, source_unchanged
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_office import equal_value, read_observations
from office_difficulty_eval import VARIANTS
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


def diagnose(directory, frozen, run):
    def base():
        return {'status': run['status'], 'native_pass': run['native_pass'],
                'score_groups': run.get('score_groups'), 'wall_seconds': run.get('wall_seconds')}

    if run['status'] != 'COMPLETED':
        return {**base(), 'failure_classes': ['evaluation_or_runtime_problem'], 'business_outputs': None}, {}
    private = Path(frozen['package']) / 'private'
    proof = read(private / 'comparison_proof.json')
    if digest(private / 'comparison_proof.json') != frozen['comparison_proof_sha256']:
        raise ValueError('Selection witnesses differ from the frozen plan')
    oracle = read(private / frozen['oracle_file'])
    workspace = directory / 'submission'
    score = grade_submission(workspace, oracle, frozen)
    if score != read(directory / 'native_evaluation.json'):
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
    classes = []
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
              'matches_non_applicable_policy': alt_policy, 'raw_score_verified': True,
              'raw_failures': failed, 'modified_files': run.get('modified_files')}
    summary = {**base(), 'business_outputs': {'passed': len(actual) - len(wrong), 'total': len(outputs)},
               'failure_classes': classes, 'raw_score_verified': True}
    return summary, detail


def archive_study(source, runs):
    phases = [read(run / 'plan.json') for run in runs]
    if [plan.get('study_phase') for plan in phases] != ['AB', 'C', 'D']:
        raise ValueError('Provide the original AB, C and D phases in order')
    if any(plan['models'] != MODELS or plan['preflight_only'] for plan in phases):
        raise ValueError('Expected three actual model routes in every phase')
    for key in ('source_sha256', 'effort_requested', 'base_commit'):
        if any(plan[key] != phases[0][key] for plan in phases):
            raise ValueError(f'The evaluated setup changed across phases: {key}')
    accepted = read(source / 'summary.json')
    if not accepted['passed'] or sum(len(plan['packages']) for plan in phases) != len(accepted['packages']):
        raise ValueError('Expected every frozen task to have a trial')
    archive = Archive('automatic_business_difficulty_study', phases[0]['run_id'])
    entries, threads = [], set()
    for path, plan in zip(runs, phases, strict=True):
        for model, results in read(path / 'results.json').items():
            if set(results) != set(plan['packages']):
                raise ValueError(f'The original results are incomplete for {model}')
            for task, record in results.items():
                trial = path / model / task
                frozen = plan['packages'][task]
                if not source_unchanged(frozen) or read(trial / 'run.json') != record:
                    raise ValueError(f'The evidence or original result changed for {model}/{task}')
                if record['status'] == 'COMPLETED':
                    ids = record['trace']['thread_ids']
                    if len(ids) != 1 or not ids[0] or ids[0] in threads:
                        raise ValueError(f'Expected a fresh evaluation session at {model}/{task}')
                    threads.add(ids[0])
                stats, detail = diagnose(trial, frozen, record)
                domain, variant = task.split('__')
                entries.append({'route': model, 'model': MODELS[model], 'domain': domain, 'variant': variant, **stats})
                archive.derived(Path('diagnoses') / model / f'{task}.json', detail, 'reason_and_value_readback')
        archive.tree(path, Path('runs') / plan['study_phase'], 'original_agent_evaluation')
    if len(entries) != len(MODELS) * len(accepted['packages']):
        raise ValueError('Missing evaluated trial records')
    by_variant = {}
    for variant in VARIANTS:
        by_variant[variant] = {}
        for model in MODELS:
            selected = [row for row in entries if row['route'] == model and row['variant'] == variant]
            counts = Counter(kind for row in selected for kind in row['failure_classes'])
            by_variant[variant][model] = {'trials': len(selected), 'completed': sum(r['status'] == 'COMPLETED' for r in selected),
                'native_passed': sum(r['native_pass'] is True for r in selected),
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
          'scope': 'Matched study with byte-identical native assets within each case; only task wording changes.'})
    archive.seal('五主题 Office 难度因素对照', 'office_difficulty_study', {
        'code_commit': phases[0]['base_commit'], 'models': MODELS, 'effort': phases[0]['effort_requested'],
        'phase_plan_hashes': {p['study_phase']: digest(root / 'plan.json') for root, p in zip(runs, phases, strict=True)},
        'gen_plan_sha256': digest(source / 'generation_plan.json'),
        'selection': 'First matched case passing the generative/validation requirements, before any evaluated model runs.',
    })
    verify_inventory(archive.private, read(archive.public / 'manifest.json')['private_archive']['inventory_sha256'])
    refresh_docs()
    return archive
