"""Run a label-only controlled study on the frozen finance F Office task."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
from io import BytesIO
from pathlib import Path
import random
import re
from shutil import copy2, copytree
import subprocess
import time
from zipfile import ZipFile

from lxml import etree

from automatic_business_eval import MODELS, api_route, grade_submission, run_one, source_unchanged
from multifile_reconstruction.revision import snapshot
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_agent import freeze_packages
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_office import (
    BUSINESS_FILES, patch_reference, read_observations, structural_key,
)
from research_archive import ROOT, digest, git, read, write


SOURCE_REVISION = '9372b04628ea8c90b9d92548ca47f1397b89fc6d'
ARMS = ('original', 'explicit')
ROUTES = ('gpt62', 'qwen4')
HEADER = '是否最终入选（1＝入选，0＝未入选）'
OLD_HEADER = re.compile(r'资格状态(?:（通过为 1）|（0或1）)?')
TREATED = ('review.xlsx', 'briefing.pptx')
SUBJECT = 'profit_centers-04'


def rename_label(value):
    return OLD_HEADER.sub(HEADER, value)


def transform_package(data, *, nested=False):
    """Change text nodes only, preserving all other OPC part bytes."""
    changed = {}
    with ZipFile(BytesIO(data)) as original, BytesIO() as output:
        with ZipFile(output, 'w') as revised:
            for part in original.infolist():
                name = part.filename
                before = after = original.read(part)
                if name.startswith('ppt/embeddings/') and name.endswith('.xlsx') and not nested:
                    after, embedded = transform_package(before, nested=True)
                    changed.update({f'{name}!{path}': entries for path, entries in embedded.items()})
                elif name.startswith(('xl/worksheets/', 'xl/sharedStrings.', 'ppt/slides/', 'ppt/charts/')) and name.endswith('.xml'):
                    tree = etree.fromstring(before)
                    edits = []
                    for node in tree.iter():
                        if not node.text or not OLD_HEADER.search(node.text):
                            continue
                        text = node.text
                        node.text = rename_label(text)
                        edits.append({'before': text, 'after': node.text})
                    if edits:
                        after = etree.tostring(tree, encoding='UTF-8', xml_declaration=before.startswith(b'<?xml'))
                        changed[name] = edits
                revised.writestr(part, after)
        updated = output.getvalue()
    return (updated if changed else data), changed


def label_delta(before, after, oracle):
    names = tuple(oracle['files'])
    old, new = snapshot(before, names), snapshot(after, names)
    if old.keys() != new.keys():
        raise ValueError('Native object inventory differs across headers')

    def rename_value(value):
        if isinstance(value, str):
            return rename_label(value)
        if isinstance(value, list):
            return [rename_value(item) for item in value]
        if isinstance(value, dict):
            return {key: rename_value(item) for key, item in value.items()}
        return value

    differing = {key for key in old if old[key] != new[key]}
    if not differing or any(key.split(':', 1)[0] not in TREATED or rename_value(old[key]) != new[key] for key in differing):
        raise ValueError('A non-label native object changed')
    return new, sorted(differing)


def prepare_explicit(original, explicit, frozen):
    copytree(original, explicit)
    private = explicit / 'private'
    previous = read(original / 'private/oracle.json')
    changes = {}
    for location, key in (('public', 'initial'), ('private/reference', 'reference')):
        changes[key] = {}
        for name in TREATED:
            path = explicit / location / name
            after, delta = transform_package(path.read_bytes())
            if not delta:
                raise ValueError(f'Missing header in {path}')
            path.write_bytes(after)
            changes[key][name] = delta
    initial_state, public_delta = label_delta(original / 'public', explicit / 'public', previous)
    final_state, reference_delta = label_delta(original / 'private/reference', private / 'reference', previous)
    same = set(frozen['public_sha256']) - set(TREATED)
    if any(digest(explicit / 'public' / name) != frozen['public_sha256'][name] for name in same):
        raise ValueError('A shared prompt or document changed')
    if public_delta != reference_delta:
        raise ValueError('Header locations differ between initial and reference files')
    old_bindings = [{**binding} for binding in previous['bindings']]
    for binding in previous['bindings']:
        if binding['file'] in TREATED:
            for field in ('label', 'chart', 'series'):
                if field in binding:
                    binding[field] = rename_label(binding[field])
    for location in ('public', 'private/reference'):
        original_read = {row['evidence_id']: row['value'] for row in read_observations(original / location, old_bindings)}
        explicit_read = {row['evidence_id']: row['value'] for row in read_observations(explicit / location, previous['bindings'])}
        if original_read != explicit_read:
            raise ValueError('Treatment changed a business value')
    required = {row['object'] for row in previous['checks'] if row['group'] == 'required'}
    if required != {key for key in final_state if initial_state[key] != final_state[key]}:
        raise ValueError('Expected modification boundaries differ across label conditions')
    for check in previous['checks']:
        check['expected'] = final_state[check['object']]
    write(private / 'oracle.json', previous)
    write(private / 'evidence_map.json', previous['bindings'])
    manifest = read(private / 'native_manifest.json')
    for name in TREATED:
        manifest['public_sha256'][name] = digest(explicit / 'public' / name)
        manifest['reference_sha256'][name] = digest(private / 'reference' / name)
    write(private / 'native_manifest.json', manifest)
    return {'initial_and_reference_native_keys': public_delta, 'changed_package_labels': changes,
            'shared_public_files': sorted(same), 'oracle_evidence_values_unchanged': True}


def validate_controls(case, frozen, out):
    private = case / 'private'
    oracle = read(private / frozen['oracle_file'])
    correct = out / 'correct'
    copytree(private / 'reference', correct)
    for name in frozen['supplementary']:
        copy2(case / 'public' / name, correct / name)
    good = grade_submission(correct, oracle, frozen)
    if not good['pass']:
        raise ValueError('The reference failed the unmodified grader')
    states = {row['node_id']: row['after'] for row in oracle['evidence_checks']}
    wrong = correct.parent / 'wrong_mark_04'
    bindings = [row for row in oracle['bindings'] if row['value_type'] == 'bool' and row['label'].startswith(f'{SUBJECT} · ')]
    if len(bindings) != 4 or {row['file'] for row in bindings} != set(TREATED) or any(states[row['node_id']] for row in bindings):
        raise ValueError('Expected the four frozen copies of the excluded subject flag')
    altered = states | {row['node_id']: True for row in bindings}
    patch_reference(correct, wrong, bindings, states, altered, files=BUSINESS_FILES)
    for name in frozen['supplementary']:
        copy2(correct / name, wrong / name)
    bad = grade_submission(wrong, oracle, frozen)
    failed = {(check['group'], check['object']) for check in bad['checks'] if not check['pass']}
    expected = {('semantic', row['evidence_id']) for row in bindings}
    expected.update(('required', key) for row in bindings for key in structural_key(correct, row))
    if bad['pass'] or failed != expected or digest(wrong / 'policy.docx') != digest(correct / 'policy.docx'):
        raise ValueError(f'The negative control must fail exactly at the Excel/PPT mark: {sorted(failed ^ expected)}')
    write(out / 'correct.json', good)
    write(out / 'wrong_mark_04.json', bad)
    return good['groups'], bad['groups'], sorted(failed)


def prepare(source_run, out):
    historical = read(source_run / 'plan.json')
    origin = historical['packages']['finance__F']
    if not source_unchanged(origin):
        raise ValueError('The original finance F has changed since the historical trial')
    old_grade = subprocess.check_output(['git', 'show', f'{SOURCE_REVISION}:automatic_business_eval.py'])
    if sha256(old_grade).hexdigest() != digest(ROOT / 'automatic_business_eval.py'):
        raise ValueError('The evaluated harness must match commit 9372b04')
    out.mkdir(parents=True, exist_ok=False)
    original, explicit = (out / 'cases' / arm for arm in ARMS)
    copytree(Path(origin['package']), original)
    delta = prepare_explicit(original, explicit, origin)
    frozen = freeze_packages(dict(zip(ARMS, (original, explicit), strict=True)), original_oracle=True,
                            supplementary=origin['supplementary'])
    for arm, package in frozen.items():
        for key in ('scope_in_task', 'minimum_depth', 'minimum_files', 'supplementary'):
            package[key] = origin[key]
        assert package['public_sha256']['instruction.md'] == origin['public_sha256']['instruction.md']
        assert source_unchanged(package)
    for key in ('public_sha256', 'oracle_sha256', 'reference_sha256'):
        if frozen['original'][key] != origin[key]:
            raise ValueError(f'Original freeze changed in {key}')
    control = {arm: validate_controls(Path(package['package']), package, out / 'controls' / arm)
               for arm, package in frozen.items()}
    if control['original'] != control['explicit']:
        raise ValueError('The frozen grader reacts differently to the identical wrong edit')
    write(out / 'label_diff.json', delta)
    write(out / 'prepared.json', {'base_commit': SOURCE_REVISION, 'frozen': frozen, 'verified_controls': control,
          'historical_plan_sha256': digest(source_run / 'plan.json'), 'historical_run': str(source_run),
          'historical_effort': historical['effort_requested'], 'historical_libraries': historical['libraries']})
    print('Both reference files pass and the identical wrong mark fails at the same checks.', flush=True)


def randomized_jobs(seed):
    rng = random.Random(seed)
    sequence = [(route, arm, repeat) for route in ROUTES for arm in ARMS for repeat in (1, 2)]
    rng.shuffle(sequence)
    return sequence


def qwen_arrears(record):
    return (record['status'] == 'RUN_ERROR' and any(
        'Arrearage' in (event.get('message') or (event.get('error') or {}).get('message')
                        or (event.get('item') or {}).get('message') or '')
        for event in record.get('fatal_runtime_events', [])))


def run_sequence(sequence, root, packages, effort):
    sequence = tuple(sequence)
    root.mkdir(exist_ok=False)
    with ThreadPoolExecutor(max_workers=len(sequence)) as pool:
        jobs = []
        for index, (route, arm, repeat) in sequence:
            directory = root / f'{index:02d}_{route}_{arm}_{repeat}'
            job = pool.submit(run_one, route, f'{arm}_{repeat}', packages[arm], directory, effort)
            jobs.append((directory.name, job))
            while not job.done() and not (directory / 'started.json').is_file():
                time.sleep(0.05)
        return {name: job.result() for name, job in jobs}


def evaluate(out, seed):
    prepared = read(out / 'prepared.json')
    packages = prepared['frozen']
    if not all(source_unchanged(package) for package in packages.values()):
        raise ValueError('Prepared conditions changed')
    case_runs = out / 'trials'
    if case_runs.exists():
        raise FileExistsError(case_runs)
    api_route('qwen4')
    setup = {name: version(name) for name in prepared['historical_libraries']}
    if setup != prepared['historical_libraries']:
        raise ValueError('Installed Office library versions differ from the earlier study')
    sequence = randomized_jobs(seed)
    write(out / 'plan.json', {'run_id': out.name, 'seed': seed, 'run_order': sequence, 'planned_trials': len(sequence),
          'models': {route: MODELS[route] for route in ROUTES}, 'effort': prepared['historical_effort'],
          'frozen_sha256': digest(out / 'prepared.json'), 'runner_sha256': digest(ROOT / 'automatic_business_eval.py'),
          'runner_commit': git('rev-parse', 'HEAD'), 'started_utc': datetime.now(timezone.utc).isoformat()})

    results = run_sequence(enumerate(sequence, 1), case_runs, packages, prepared['historical_effort'])
    write(out / 'results.json', results)
    print('OUTPUT', out, flush=True)


def resume_qwen(out):
    prepared, plan, records = (read(out / name) for name in ('prepared.json', 'plan.json', 'results.json'))
    if digest(out / 'prepared.json') != plan['frozen_sha256']:
        raise ValueError('Frozen inputs changed since the original eight sessions')
    pending = [(index, (route, arm, repeat)) for index, (route, arm, repeat) in enumerate(plan['run_order'], 1)
               if route == 'qwen4' and qwen_arrears(records[f'{index:02d}_{route}_{arm}_{repeat}'])]
    if not pending:
        raise ValueError('No Qwen session was blocked by the account arrearage')
    api_route('qwen4')
    if {name: version(name) for name in prepared['historical_libraries']} != prepared['historical_libraries']:
        raise ValueError('Installed Office library versions differ from the original run')
    results = run_sequence(pending, out / 'resumed_qwen', prepared['frozen'], prepared['historical_effort'])
    write(out / 'resumed_qwen_results.json', results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='mode', required=True)
    build = commands.add_parser('prepare')
    build.add_argument('--historical-run', type=Path, required=True)
    build.add_argument('--out', type=Path, required=True)
    trial = commands.add_parser('evaluate')
    trial.add_argument('--out', type=Path, required=True)
    trial.add_argument('--seed', type=int, default=937204)
    resume = commands.add_parser('resume-qwen')
    resume.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if args.mode == 'prepare':
        prepare(args.historical_run.resolve(), args.out.resolve())
    elif args.mode == 'evaluate':
        evaluate(args.out.resolve(), args.seed)
    else:
        resume_qwen(args.out.resolve())
