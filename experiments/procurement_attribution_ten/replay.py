"""Reuse the original procurement builder and score both submitted stages."""
from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path
import random
from zipfile import ZipFile

from openpyxl import load_workbook

PROJECT = Path(__file__).resolve().parents[2]
SOURCE = PROJECT / 'experiments/infoorgbench_two_stage_handoff/infoorgbench-two-stage.zip'
FIELDS = ('decision', 'quantity', 'action', 'owner', 'date')
GROUPS = {'decision': FIELDS[:2], 'action': FIELDS[2:]}
STAGES = (
    'Complete both steps in this order in one submission.\n'
    '1. Read the meeting records and save attribution.json. Use each record ID as a key '
    'and the original meeting site as its value. Use UNCERTAIN if you cannot resolve a record.\n'
    '2. Use your recorded assignments to complete the workbook below and save output.xlsx. '
    'Keep the submitted attribution.json unchanged during this step.\n\n'
)


def original(root):
    """Load the unchanged builder from the frozen handoff package."""
    with ZipFile(SOURCE) as bundle:
        source = bundle.read('decision_transfer_01/run.py')
    script = root / 'run.py'
    if script.exists() and script.read_bytes() != source:
        raise ValueError('Original builder differs from its archived source')
    if not script.exists():
        script.write_bytes(source)
    spec = importlib.util.spec_from_file_location('original_procurement', script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    protocol = module.read(root / 'private/protocol.json')
    cases = protocol['cases']
    desks = random.Random(76031).sample(range(1000, 9999), 2 * len(cases))
    module.DESKS = {key: (f'desk{desks[2*i]}', f'desk{desks[2*i+1]}') for i, key in enumerate(cases)}
    module.SEEDS = {key: unit['seed'] for key, unit in cases.items()}
    module.PROMPT = STAGES + module.PROMPT.replace(
        'The register is the only deliverable.', 'Submit both attribution.json and output.xlsx.')
    return module, cases


def build(root, engine, cases):
    oracle = {}
    for path in sorted((root / 'oracle').glob('*.json')):
        batch = engine.read(path)
        if oracle.keys() & batch.keys():
            raise ValueError(f'Duplicate independently read oracle in {path}')
        oracle.update(batch)
    expected_tags = {meeting['tag'] for case in cases.values() for meeting in case['meetings']}
    if oracle.keys() != expected_tags:
        raise ValueError('The independent oracle must cover every source meeting')
    ground = {}
    for case in cases.values():
        for meeting in case['meetings']:
            tag = meeting['tag']
            verdict = oracle[tag]
            row = verdict['truth']
            if (row['site'], row['decision']) != (meeting['site'], meeting['disposition']):
                raise ValueError(f'Raw transcript conflicts with the assigned disposition in {tag}')
            turns = (root / 'raw' / f'{tag}.txt').read_text().splitlines()
            if not 24 <= len(turns) <= 32:
                raise ValueError(f'Unexpected transcript length in {tag}')
            if any(not verdict[key] or any(type(i) is not int or not 1 <= i <= len(turns)
                                          for i in verdict[key]) for key in ('decision_turns', 'action_turns')):
                raise ValueError(f'Oracle lacks raw support for {tag}')
            ground[tag] = [row['site'], *(row[field] for field in FIELDS)]
    engine.dump(root / 'private/source_check.json', ground)
    engine.build()
    truth = engine.read(root / 'private/gt.json')
    swapped = 0
    for case in truth.values():
        for site, row in case['rows'].items():
            expected = [row['truth'][f] for f in FIELDS]
            assert engine.extract(site, expected + ['', ''], case)['row_ok']
            for other, example in case['rows'].items():
                if other != site:
                    wrong = [example['truth'][f] for f in FIELDS]
                    assert not engine.extract(site, wrong + ['', ''], case)['row_ok']
                    swapped += 1
    for a, b in engine.DESKS.values():
        grouped, mixed = (root / 'desks' / arm for arm in (a, b))
        for filename in ('task.txt', 'template.xlsx'):
            assert engine.digest(grouped / filename) == engine.digest(mixed / filename)
        assert sorted(line for line in (grouped / 'records.txt').read_text().splitlines() if line.startswith('F')) == sorted(
            (mixed / 'records.txt').read_text().splitlines())
    engine.dump(root / 'desks.json', engine.DESKS)
    print(f'{len(cases)} paired cases, {len(ground)} independently checked rows, {swapped} detected swaps.')


def template_script(root, engine, cases):
    path = root / 'authoring/build_templates.mjs'
    with ZipFile(SOURCE) as bundle:
        code = bundle.read('decision_transfer_01/authoring/build_templates.mjs').decode()
    start, end = code.index('const sitesByCase = '), code.index('\n\nawait fs.mkdir')
    sites = {key: sorted(meeting['site'] for meeting in case['meetings']) for key, case in cases.items()}
    engine.dump(root / 'authoring/template_sites.json', sites)
    code = (code[:start] + 'const sitesByCase = JSON.parse(await fs.readFile('
            'new URL("./template_sites.json", import.meta.url), "utf-8"));' + code[end:])
    path.write_text(code, encoding='utf-8')


def mismatched_field(site, field, cell, labels, truth):
    """Identify whether the submitted grouping already puts cited evidence in the wrong row."""
    group = 'decision' if field in GROUPS['decision'] else 'action'
    refs = cell['evidence'][group]['origins']
    expected_refs = truth['rows'][site]['support'][field]
    adopted = []
    for source in {*refs.values()} - {site}:
        expected = truth['rows'][source]
        foreign = set(expected['support'][field]) & refs.keys()
        if foreign and expected['truth'][field] == cell['actual'][field]:
            adopted.extend(sorted(foreign))
    if adopted:
        if all(labels.get(ref) == site for ref in adopted):
            outcome = 'attribution_propagated'
        elif all(labels.get(ref) == refs[ref] for ref in adopted):
            outcome = 'workbook_after_correct_attribution'
        else:
            outcome = 'both_stages_origin_unclear'
    elif all(labels.get(ref) == site for ref in expected_refs):
        outcome = 'workbook_after_correct_attribution'
    else:
        outcome = 'both_stages_origin_unclear'
    return {'site': site, 'field': field, 'stage': outcome, 'adopted': adopted,
            'expected': truth['rows'][site]['truth'][field], 'observed': cell['actual'][field]}


def score_phases(engine, case_id, arm, topic, truth, folder, rows):
    original_sites = {ref: source['site'] for ref, source in truth['records'].items()}
    path = folder / 'attribution.json'
    labels = engine.read(path)
    if not isinstance(labels, dict):
        raise ValueError(f'Expected one mapping in {path}')
    workbook = folder / 'output.xlsx'
    mismatches = {ref: {'expected': site, 'observed': labels.get(ref)}
                  for ref, site in original_sites.items() if labels.get(ref) != site}
    bad_cells = [
        mismatched_field(site, field, cell, labels, truth)
        for site, cell in rows.items() for field in FIELDS if not cell['correct'][field]
    ]
    wrong_citations = [
        {'site': site, 'group': group, 'record': ref, 'origin': source, 'attributed': labels.get(ref)}
        for site, cell in rows.items() for group, evidence in cell['evidence'].items()
        for ref, source in evidence['origins'].items() if source != site
    ]
    field_count = len(FIELDS) * len(truth['rows'])
    return {
        'case': case_id, 'arm': arm, 'topic': topic,
        'attribution_passed': len(original_sites) - len(mismatches), 'record_count': len(original_sites),
        'attribution_mismatches': mismatches, 'extra_labels': sorted(labels.keys() - original_sites.keys()),
        'field_score': field_count - len(bad_cells), 'field_count': field_count,
        'workbook_passed': not bad_cells, 'wrong_cells': bad_cells, 'wrong_citations': wrong_citations,
        'attribution_sha256': engine.digest(path), 'workbook_sha256': engine.digest(workbook),
        'attribution_written_first': path.stat().st_mtime_ns <= workbook.stat().st_mtime_ns,
    }


def phase_scores(root, engine, cases):
    engine.score()
    rows = engine.read(root / 'results.json')
    truth = engine.read(root / 'private/gt.json')
    out = {}
    for key, workbook in rows.items():
        case = workbook['case']
        out[key] = score_phases(engine, case, workbook['arm'], cases[case]['topic'], truth[case],
                                root / 'desks' / workbook['desk'], workbook['rows'])
        report = out[key]
        print(key, f"{report['attribution_passed']}/{report['record_count']}", report['field_score'],
              sorted({cell['stage'] for cell in report['wrong_cells']}))
    engine.dump(root / 'phase_scores.json', out)


def score_office(root, engine, cases, replay):
    contract = engine.read(root / 'private/gt.json')
    summary = engine.read(replay / 'summary.json')
    trials = engine.read(replay / 'trials.json')
    scores = {}
    for trial, directory in trials.items():
        case_id = trial.split('-')[0]
        truth = contract[case_id]
        folder = replay / directory
        expected = summary['cases'][case_id]['public_sha256']['B']
        if any(engine.digest(folder / name) != hashed for name, hashed in expected.items()):
            raise ValueError(f'Office replay input changed in {trial}')
        workbook = load_workbook(folder / 'output.xlsx', data_only=True, read_only=True)
        try:
            rows = {}
            for cells in workbook['Register'].iter_rows(min_row=2, values_only=True):
                if all(value is None for value in cells):
                    continue
                site = cells[0]
                if site not in truth['rows'] or site in rows:
                    raise ValueError(f'Unexpected or duplicated site in {trial}: {site}')
                rows[site] = engine.extract(site, list(cells[1:8]), truth, workbook.epoch)
            if rows.keys() != truth['rows'].keys():
                raise ValueError(f'Workbook omitted sites in {trial}')
        finally:
            workbook.close()
        score = score_phases(engine, case_id, 'B', cases[case_id]['topic'], truth, folder, rows)
        scores[trial] = score
        print(trial, f"{score['attribution_passed']}/{score['record_count']}", score['field_score'],
              sorted({cell['stage'] for cell in score['wrong_cells']}))
    engine.dump(replay / 'phase_scores.json', scores)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('templates', 'build', 'score', 'score-office'))
    parser.add_argument('run', type=Path)
    parser.add_argument('--office-replay', type=Path)
    args = parser.parse_args()
    folder = args.run.resolve()
    engine, cases = original(folder)
    if args.command == 'score-office':
        if args.office_replay is None:
            parser.error('score-office requires --office-replay')
        score_office(folder, engine, cases, args.office_replay)
    else:
        {'templates': template_script, 'build': build, 'score': phase_scores}[args.command](folder, engine, cases)
