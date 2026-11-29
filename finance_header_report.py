"""Read every publication surface in the repeated finance F trials."""
from pathlib import Path

from automatic_business_eval import grade_submission, source_unchanged
from finance_header_eval import ARMS, ROUTES, SUBJECT, qwen_arrears
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_office import read_observations
from office_difficulty_report import completed_after_reconnect
from research_archive import Archive, ROOT, digest, read, refresh_docs, verify_inventory, write


VIEWS = {'cell': 'excel', 'table': 'ppt_table', 'chart_cache': 'ppt_chart', 'chart_workbook': 'ppt_embedded'}


def read_submission(directory, frozen):
    private = Path(frozen['package']) / 'private'
    oracle = read(private / frozen['oracle_file'])
    expected = next(row['after'] for row in oracle['evidence_checks'] if row['node_id'] == 'issued.roster')

    def names(value):
        return sorted(value.split(', ')) if value else []

    views = {name: {} for name in VIEWS.values()}
    errors = []
    roster = None
    for binding in oracle['bindings']:
        node = binding['node_id']
        if node != 'issued.roster' and not node.startswith(('issued.excel.', 'issued.ppt.')):
            continue
        value = None
        try:
            value = read_observations(directory, [binding])[0]['value']
        except Exception as exc:
            errors.append({'object': binding['evidence_id'], 'error': type(exc).__name__})
        if node == 'issued.roster':
            roster = None if value is None else names(value)
        else:
            label = binding['label'].split(' · ', 1)[0]
            views[VIEWS[binding['location']['kind']]][label] = value
    marks = {}
    for key, flags in views.items():
        marked = sorted(entity for entity, value in flags.items() if value is True)
        agrees = None if not flags or None in flags.values() or roster is None else marked == roster
        marks[key] = {'subject_04': flags.get(SUBJECT), 'marked': marked, 'matches_word': agrees}
    values = [item['matches_word'] for item in marks.values()]
    agree = False if False in values else None if None in values else True
    word_correct = None if roster is None else roster == names(expected)
    return {'word_roster': roster, 'word_roster_correct': word_correct, 'flags': marks,
            'all_flags_match_word': agree, 'correct_roster_incorrect_flags': word_correct is True and agree is False,
            'readback_errors': errors}


def replay(trial, frozen, record):
    if record['initial_sha256'] != frozen['public_sha256'] or record['oracle_sha256'] != frozen['oracle_sha256']:
        raise ValueError(f'Trial does not match its frozen files: {trial}')
    if record['status'] != 'COMPLETED' and not completed_after_reconnect(trial, record):
        return {'scored': False, 'raw_status': record['status'], 'raw_native_pass': record['native_pass'],
                'reason': 'qwen_arrearage' if qwen_arrears(record) else 'runtime_interruption'}, None
    work = trial / 'submission'
    if any(digest(work / name) != checksum for name, checksum in record['submission_sha256'].items()):
        raise ValueError(f'The submitted files were modified after the run: {trial}')
    oracle = read(Path(frozen['package']) / 'private' / frozen['oracle_file'])
    result = grade_submission(work, oracle, frozen)
    if record['status'] == 'COMPLETED' and result != read(trial / 'native_evaluation.json'):
        raise ValueError(f'Original score does not replay: {trial}')
    groups = result['groups']
    public = {'scored': True, 'raw_status': record['status'], 'raw_native_pass': record['native_pass'],
              'native_pass': result['pass'], 'groups': groups,
              'total_checks': {'passed': sum(group['passed'] for group in groups.values()),
                               'total': sum(group['total'] for group in groups.values())}}
    return public | read_submission(work, frozen), result


def archive_finance_header(root):
    prepared, plan, results = (read(root / key) for key in ('prepared.json', 'plan.json', 'results.json'))
    if (digest(root / 'prepared.json') != plan['frozen_sha256'] or plan['planned_trials'] != 8
            or digest(ROOT / 'automatic_business_eval.py') != plan['runner_sha256']):
        raise ValueError('Expected eight frozen finance header trials')
    if any(not source_unchanged(package) for package in prepared['frozen'].values()):
        raise ValueError('Frozen conditions changed')

    archive = Archive('finance_f_header_control', plan['run_id'])
    historic = Path(prepared['historical_run'])
    if digest(historic / 'plan.json') != prepared['historical_plan_sha256']:
        raise ValueError('Historical plan changed')
    slots = {'hotel_agent.py', 'hotel_office.py', 'responses_transport.py'}
    for path, checksum in read(historic / 'plan.json')['source_sha256'].items():
        if Path(path).name in slots and digest(ROOT / path) != checksum:
            raise ValueError(f'Historical runner support code changed: {path}')
    historical = {}
    for route in ROUTES:
        original = historic / route / 'finance__F'
        row = read(original / 'run.json')
        historical[route] = {key: row.get(key) for key in ('status', 'native_pass', 'score_groups', 'submission_sha256')}
        for name in ('run.json', 'native_evaluation.json'):
            archive.add(original / name, Path('historical') / route / name, 'historical_original_score')

    restored = read(root / 'resumed_qwen_results.json') if (root / 'resumed_qwen_results.json').is_file() else {}
    trials, threads = [], set()
    for index, (route, arm, repeat) in enumerate(plan['run_order'], 1):
        name = f'{index:02d}_{route}_{arm}_{repeat}'
        original_path = root / 'trials' / name
        original = read(original_path / 'run.json')
        if results[name] != original:
            raise ValueError(f'Original trial status changed: {name}')
        path, record = original_path, original
        if name in restored:
            if route != 'qwen4' or not qwen_arrears(original):
                raise ValueError(f'Resume may only follow a billing interruption: {name}')
            path, record = root / 'resumed_qwen' / name, restored[name]
            if read(path / 'run.json') != record:
                raise ValueError(f'Billing recovery record changed: {name}')
        row, score = replay(path, prepared['frozen'][arm], record)
        if row['scored']:
            ids = record['trace']['thread_ids']
            if len(ids) != 1 or not ids[0] or ids[0] in threads:
                raise ValueError(f'Expected a fresh model session: {name}')
            threads.add(ids[0])
            archive.derived(Path('score_replays') / (name + '.json'), score, 'independent_replay_of_frozen_grader')
        trials.append({'order': index, 'route': route, 'arm': arm, 'repeat': repeat, 'wall_seconds': record['wall_seconds'],
                       'first_attempt_status': original['status'], **row})
    summary = {}
    for route in ROUTES:
        summary[route] = {}
        for arm in ARMS:
            rows = [row for row in trials if row['route'] == route and row['arm'] == arm]
            summary[route][arm] = {'planned': len(rows), 'scored': sum(row['scored'] for row in rows),
                                  'native_passed': sum(row.get('native_pass') is True for row in rows),
                                  'correct_roster_incorrect_flags': sum(row.get('correct_roster_incorrect_flags') is True for row in rows)}
    archive.tree(root, 'study', 'frozen_arms_controls_and_raw_model_runs')
    write(archive.public / 'label_diff.json', read(root / 'label_diff.json'))
    write(archive.public / 'test_summary.json', {'trials': trials, 'by_model': summary, 'completed_threads': len(threads),
          'control_original': prepared['verified_controls']['original'], 'control_explicit': prepared['verified_controls']['explicit'],
          'historical': historical})
    archive.seal('财务 F 发布状态标签对照', 'finance_f_header_control', {
        'historical_commit': prepared['base_commit'], 'evaluation_commit': plan['runner_commit'],
        'plan_sha256': digest(root / 'plan.json'), 'evaluation_effort': plan['effort'], 'models': plan['models'],
        'launch_order_seed': plan['seed'], 'frozen_same_instruction': True,
    })
    verify_inventory(archive.private, read(archive.public / 'manifest.json')['private_archive']['inventory_sha256'])
    refresh_docs()
    return archive
