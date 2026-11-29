"""Preregister, freeze and dispatch two blinded A/B Office task lines."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from importlib import metadata, util
from pathlib import Path
from shutil import copy2, which
from tempfile import TemporaryDirectory
from uuid import uuid4
import hashlib
import json
import os
import re
import subprocess
import sys
import time

from multifile_reconstruction.reasoning_graph_mvp.logic_first import hotel_agent as native
from research_archive import ROOT, digest, git, read


PROTOCOL = ROOT / 'overnight_ab_protocol.json'
LINES = {'assignment': ROOT / 'night_assignment.py', 'repair': ROOT / 'night_repair.py'}
VERSIONS = ('A', 'B')
LABEL = 'overnight_ab_study'
SAFE_ID = re.compile(r'[a-z][a-z0-9_]*\Z')
INFRA_PATTERNS = (
    'codex-linux-sandbox was missing', 'sandbox helper', 'sandbox executable',
    'insufficient balance', 'payment required', 'failed to authenticate',
    'authentication failed', 'rate limit', 'quota exceeded', 'permission denied while launching',
    'filesystem isolation probe', 'unable to start process',
)
LIKE_BILLING = ('balance', 'payment required', 'quota exceeded')


def now():
    return datetime.now(timezone.utc)


def tool_version(command):
    executable = which(command)
    if executable is None:
        return None
    version = subprocess.run([executable, '--version'], capture_output=True, text=True, timeout=15, check=False)
    return (version.stdout.strip() or version.stderr.strip()).splitlines()[0] if version.stdout or version.stderr else None


def atomic(path, item):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='.json-', dir=path.parent) as stage:
        pending = Path(stage) / path.name
        pending.write_text(json.dumps(item, ensure_ascii=False, indent=2, sort_keys=True) + '\n', encoding='utf-8')
        pending.replace(path)


def init(out, started):
    protocol = read(PROTOCOL)
    out.mkdir(parents=True, exist_ok=False)
    start = datetime.fromisoformat(started.replace('Z', '+00:00'))
    if start.tzinfo is None:
        raise ValueError('Start time must include a time zone')
    cutoff = start + timedelta(minutes=protocol['wall_minutes'])
    config = dict(protocol, id=out.name, started_utc=start.isoformat(), deadline_utc=cutoff.isoformat(),
                  admit_until_utc=(cutoff-timedelta(minutes=protocol['archive_reserve_minutes'])).isoformat(),
                  registered_commit=git('rev-parse', 'HEAD'), registered_sha256=digest(PROTOCOL),
                  environment={'codex': tool_version('codex'), 'libreoffice': tool_version('libreoffice'),
                               'python': sys.version.split()[0], 'bubblewrap': tool_version('bwrap'),
                               'libraries': {name:metadata.version(name) for name in ('openpyxl','python-docx','python-pptx')}})
    atomic(out / 'protocol.json', config)
    print('REGISTERED', config['started_utc'], config['deadline_utc'], flush=True)


def configuration(out):
    return read(out / 'protocol.json')


def pool(protocol, line, case):
    return next((item for item in protocol['lines'][line]['case_order'] if item['id'] == case), None)


def fingerprint(path):
    if not path.is_dir():
        raise ValueError(f'Expected asset directory: {path.name}')
    files = {}
    for item in sorted(path.rglob('*')):
        if item.is_symlink():
            raise ValueError(f'Unexpected symlink in package: {item.name}')
        if item.is_file():
            files[item.relative_to(path).as_posix()] = digest(item)
    return files


def load_kernel(path):
    name = '_overnight_' + uuid4().hex
    spec = util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ValueError(f'Cannot load builder source for {path.name}')
    module = util.module_from_spec(spec)
    sys.modules[name] = module
    # Compile the hashed file directly. No mutable import-cache files are added
    # inside a frozen pair that will later be replayed.
    exec(compile(path.read_bytes(), str(path), 'exec'), module.__dict__)
    return module


def prompt_difference(root):
    assets = {version: fingerprint(root / version / 'public') for version in VERSIONS}
    if any('/' in name for versions in assets.values() for name in versions):
        raise ValueError('Public task inputs must be flat files')
    if any('instruction.md' not in versions for versions in assets.values()):
        raise ValueError('Missing instruction.md')
    if {name: sha for name, sha in assets['A'].items() if name != 'instruction.md'} != {
            name: sha for name, sha in assets['B'].items() if name != 'instruction.md'}:
        raise ValueError('A and B assets must be byte-identical')
    a, b = [(root / v / 'public/instruction.md').read_text(encoding='utf-8').splitlines(keepends=True) for v in VERSIONS]
    ops = [op for op in SequenceMatcher(a=b, b=a, autojunk=False).get_opcodes() if op[0] != 'equal']
    if len(ops) != 1 or ops[0][0] != 'insert':
        raise ValueError('A must contain exactly one inserted hint block')
    hint = ''.join(a[ops[0][3]:ops[0][4]]).strip()
    if not hint:
        raise ValueError('The sole A hint must carry information')
    return assets, hint


def frozen_build(out, line, case):
    if not SAFE_ID.fullmatch(case):
        raise ValueError('Invalid case identifier')
    protocol = configuration(out)
    plan = pool(protocol, line, case)
    if plan is None:
        raise ValueError(f'Unregistered trial: {line}/{case}')
    if now() >= datetime.fromisoformat(protocol['admit_until_utc']):
        raise TimeoutError('Build start is after the experiment admission cutoff')
    pair = f'{line}__{case}'
    destination = out / 'cases' / pair
    ready = out / 'ready' / f'{pair}.json'
    if ready.exists() or destination.exists():
        raise FileExistsError(f'An existing freeze for {pair} must be preserved')
    destination.parent.mkdir(parents=True, exist_ok=True)
    for seed in plan['seeds']:
        logged = out / 'build_attempts' / pair / f'{seed}.json'
        if logged.exists():
            continue
        report = {'line': line, 'case': case, 'seed': seed, 'started_utc': now().isoformat()}
        with TemporaryDirectory(prefix=f'.{pair}-', dir=destination.parent) as temporary:
            stage = Path(temporary)
            kernel = stage / 'kernel.py'
            copy2(LINES[line], kernel)
            report['kernel_sha256'] = digest(kernel)
            root = stage / 'case'
            try:
                module = load_kernel(kernel)
                proof = module.build_case(case, root, seed)
                if not isinstance(proof, dict) or proof.get('accepted', True) is not True:
                    raise ValueError('Line builder rejected its verification evidence')
                assets, hint = prompt_difference(root)
                private = fingerprint(root / 'private')
                editable = proof.get('editable_files')
                if not private or not editable or not isinstance(editable, (list, tuple)):
                    raise ValueError('A private grade contract and declared editable files are required')
                if any(Path(name).name != name or name == 'instruction.md' for name in editable):
                    raise ValueError('Invalid editable path')
                if now() >= datetime.fromisoformat(protocol['admit_until_utc']):
                    raise TimeoutError('The completed build missed the admission cutoff')
                proof_dir = root / 'private'
                copy2(kernel, proof_dir / 'frozen_kernel.py')
                if (proof_dir / 'builder_receipt.json').exists():
                    raise ValueError('Builder used a reserved receipt filename')
                atomic(proof_dir / 'builder_receipt.json', proof)
                receipt = {'line': line, 'case': case, 'stage': plan['stage'], 'seed': seed,
                           'frozen_utc': now().isoformat(), 'assets': assets, 'hint_sha256': hashlib.sha256(hint.encode()).hexdigest(),
                           'editable_files': list(editable), 'private': fingerprint(proof_dir),
                           'protocol_sha256': digest(out / 'protocol.json'),
                           'runner_sha256': digest(Path(__file__)), 'native_runner_sha256': digest(Path(native.__file__)),
                           'commit': git('rev-parse', 'HEAD')}
                root.rename(destination)
                atomic(logged, {**report, 'status': 'accepted', 'ended_utc': now().isoformat()})
                atomic(ready, receipt)
                print('FROZEN', pair, seed, flush=True)
                return
            except (ValueError, FileNotFoundError, KeyError, TypeError, ArithmeticError, TimeoutError, subprocess.SubprocessError) as exc:
                atomic(logged, {**report, 'status': 'rejected', 'reason': str(exc), 'error_type': type(exc).__name__,
                                'ended_utc': now().isoformat()})
                print('BUILD_REJECTED', pair, seed, type(exc).__name__, str(exc), flush=True)
    print('BUILD_EXHAUSTED', pair, flush=True)


def unchanged(root, receipt):
    return (fingerprint(root / 'private') == receipt['private'] and
            all(fingerprint(root / version / 'public') == receipt['assets'][version] for version in VERSIONS))


def no_submission_infra(trace, returncode, final_text):
    warnings = json.dumps(trace.get('runtime_events', []), ensure_ascii=False).lower()
    private_probe = final_text.lower()
    return ((returncode != 0 and (not trace.get('usage') or not final_text.strip()))
            or any(token in warnings or token in private_probe for token in INFRA_PATTERNS))


def attempt_session(out, pair, version, folder, receipt, protocol):
    case = out / 'cases' / pair
    public = case / version / 'public'
    names = tuple(receipt['assets'][version])
    before = receipt['assets'][version]
    if not unchanged(case, receipt):
        raise ValueError(f'Frozen task modified: {pair}')
    work, completion = folder / 'submission', folder / 'completion'
    native.prepare_workspace(public, work, names)
    completion.mkdir()
    prompt = (work / 'instruction.md').read_text(encoding='utf-8')
    (folder / 'prompt.txt').write_text(prompt, encoding='utf-8')
    settings = {'pair': pair, 'version': version, 'model': protocol['model'], 'effort': protocol['effort'],
                'configured_budget_seconds': protocol['trial_seconds']}
    auth_home = Path(os.environ.get('CODEX_HOME', str(Path.home() / '.codex'))).resolve()
    binary = which('codex')
    if not binary:
        raise FileNotFoundError('Codex CLI unavailable')
    start = now()
    error = None
    returncode = None
    with TemporaryDirectory(prefix='overnight-ab-auth-') as auth:
        copy2(auth_home / 'auth.json', Path(auth) / 'auth.json')
        mounts = native.sandbox_arguments(work, completion, Path(auth), Path(binary).resolve())
        env = native.isolated_env()
        try:
            settings['isolation_check'] = native.isolated_check(mounts, env, case, folder, names)
            command = native.model_command(protocol['model'], protocol['effort'])
            atomic(folder / 'started.json', settings | {'started_utc': start.isoformat()})
            seconds = min(protocol['trial_seconds'], (datetime.fromisoformat(protocol['deadline_utc'])-now()).total_seconds()-15)
            if seconds <= 0:
                raise TimeoutError('Global experiment deadline passed')
            with (folder / 'events.jsonl').open('w', encoding='utf-8') as events, (folder / 'stderr.log').open('w', encoding='utf-8') as stderr:
                returncode = subprocess.run(mounts + command, input=prompt, stdout=events, stderr=stderr,
                                            env=env, text=True, timeout=seconds, check=False).returncode
        except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
            error = {'type': type(exc).__name__, 'message': str(exc) if not isinstance(exc, subprocess.TimeoutExpired) else 'Equal-time trial or overall deadline elapsed'}
    final_path = completion / 'completion.txt'
    final = final_path.read_text(encoding='utf-8', errors='replace') if final_path.is_file() else ''
    trace = native.event_summary(folder / 'events.jsonl') if (folder / 'events.jsonl').is_file() else {}
    end = now()
    after = native.file_hashes(work, tuple(set(before) | set(receipt['editable_files'])))
    modified = sorted(name for name in receipt['editable_files'] if before.get(name) != after.get(name))
    assessable = bool(modified) or bool(trace.get('usage') and final.strip()
                                        and not no_submission_infra(trace, returncode, final))
    if not unchanged(case, receipt):
        raise ValueError(f'Case sources changed during session: {pair}')
    error_text = json.dumps(trace.get('runtime_events', []), ensure_ascii=False).lower() + final.lower()
    if assessable:
        status = 'SUBMITTED'
    elif any(term in error_text for term in LIKE_BILLING):
        status = 'ACCOUNT_UNAVAILABLE'
    elif error is not None or no_submission_infra(trace, returncode, final):
        status = 'INFRASTRUCTURE_NO_SUBMISSION'
    else:
        status = 'UNCONFIRMED_NO_SUBMISSION'
    return settings | {'started_utc': start.isoformat(), 'ended_utc': end.isoformat(),
                        'wall_seconds': round((end-start).total_seconds(), 3), 'returncode': returncode,
                        'run_issue': error, 'trace': trace, 'modified_editable': modified,
                        'submission_sha256': after, 'status': status}


def run_trial(out, pair, version, receipt, protocol):
    target = out / 'runs' / pair / version
    receipt_path = target / 'result.json'
    if receipt_path.exists():
        return read(receipt_path)
    target.mkdir(parents=True, exist_ok=False)
    case = out / 'cases' / pair
    final = None
    for index in range(1 + protocol['first_attempt_retry_limit']):
        if now() >= datetime.fromisoformat(protocol['admit_until_utc']) and index > 0:
            break
        directory = target / f'attempt_{index+1:02d}'
        directory.mkdir()
        try:
            result = attempt_session(out, pair, version, directory, receipt, protocol)
        except (OSError, ValueError) as exc:
            result = {'pair': pair, 'version': version, 'status': 'HARNESS_ERROR',
                      'run_issue': {'type': type(exc).__name__, 'message': str(exc)}}
        result['attempt'] = index + 1
        atomic(directory / 'run.json', result)
        final = result
        if result['status'] != 'INFRASTRUCTURE_NO_SUBMISSION':
            break
    if final is None:
        raise ValueError('Expected a saved attempt record')
    score = None
    status = final['status']
    if status == 'SUBMITTED':
        try:
            scorer = load_kernel(case / 'private/frozen_kernel.py')
            score = scorer.score_submission(case, directory / 'submission')
            if not isinstance(score, dict) or type(score['pass']) is not bool or 'checks' not in score:
                raise ValueError('Frozen scorer returned incomplete evidence')
            if not unchanged(case, receipt):
                raise ValueError('Scoring changed frozen proof')
            atomic(directory / 'original_score.json', score)
            status = 'SCORED'
        except (OSError, ValueError, KeyError, TypeError, ArithmeticError, subprocess.SubprocessError) as exc:
            status = 'SCORING_ERROR'
            final['scoring_error'] = {'type': type(exc).__name__, 'message': str(exc)}
    record = dict(final, status=status, assessment=None if score is None else score['pass'],
                  first_assessable_attempt=final['attempt'] if final['status']=='SUBMITTED' else None,
                  score_location=str((directory/'original_score.json').relative_to(out)) if score is not None else None,
                  finish_utc=now().isoformat())
    atomic(receipt_path, record)
    print('FINISHED', pair, version, status, record['assessment'], flush=True)
    return record


def dispatch(out, workers):
    protocol = configuration(out)
    if not 1 <= workers <= protocol['target_workers']:
        raise ValueError('Concurrency exceeds the preregistered maximum')
    if (out / 'dispatch_complete.json').exists():
        raise ValueError('Cannot overwrite the completed dispatch')
    if protocol['model'] != 'gpt-6.2-sol' or protocol['effort'] != 'medium':
        raise ValueError('Model differs from trial registration')
    seen = set()
    pending = []
    active = {}
    order = []
    admit_until = datetime.fromisoformat(protocol['admit_until_utc'])
    with ThreadPoolExecutor(max_workers=workers) as executor:
        while True:
            ready = sorted((read(path) for path in (out/'ready').glob('*.json')), key=lambda r: r['frozen_utc'])
            for receipt in ready:
                pair = f"{receipt['line']}__{receipt['case']}"
                if pair in seen:
                    continue
                if receipt['protocol_sha256'] != digest(out/'protocol.json'):
                    raise ValueError('A pair used a different preregistration')
                if receipt['runner_sha256'] != digest(Path(__file__)) or receipt['native_runner_sha256'] != digest(Path(native.__file__)):
                    raise ValueError('Model runtime changed after pair freeze')
                seen.add(pair)
                pending.extend((pair, version, receipt) for version in VERSIONS)
            while pending and len(active) < workers and now() < admit_until:
                pair, version, receipt = pending.pop(0)
                existing = out/'runs'/pair/version/'result.json'
                if existing.exists():
                    continue
                if (out/'runs'/pair/version).exists():
                    # This can only occur when resuming after a coordinator exit.
                    # Never reuse or overwrite a prior launched directory.
                    continue
                future = executor.submit(run_trial, out, pair, version, receipt, protocol)
                active[future] = pair, version
                order.append({'pair': pair, 'version': version, 'dispatch_utc': now().isoformat()})
                atomic(out/'dispatch_order.json', order)
                print('DISPATCHED', pair, version, flush=True)
            completed, _ = wait(active, timeout=1, return_when=FIRST_COMPLETED) if active else ((), ())
            for future in completed:
                pair, version = active.pop(future)
                try:
                    future.result()
                except Exception as exc:
                    atomic(out/'dispatch_errors'/pair/f'{version}.json', {'type': type(exc).__name__, 'message': str(exc)})
                    print('DISPATCH_ERROR', pair, version, type(exc).__name__, flush=True)
            if not active and (now() >= admit_until or ((out/'builds_closed.json').exists() and not pending)):
                break
            if not active:
                time.sleep(1)
    atomic(out/'dispatch_complete.json', {'closed_utc': now().isoformat(), 'workers': workers,
                                         'scheduled_this_process': len(order),
                                         'not_started_at_cutoff': [(p, v) for p,v,_ in pending]})
    print('DISPATCH_COMPLETE', len(order), flush=True)


def close(out):
    marker = out / 'builds_closed.json'
    if marker.exists():
        raise FileExistsError('Build queue is already closed')
    atomic(marker, {'closed_utc': now().isoformat()})


def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ('init', 'build', 'run', 'close'):
        step = sub.add_parser(name)
        step.add_argument('--out', type=Path, required=True)
        if name == 'init':
            step.add_argument('--started-utc', required=True)
        elif name == 'build':
            step.add_argument('--line', choices=LINES, required=True)
            step.add_argument('--case', required=True)
        elif name == 'run':
            step.add_argument('--workers', type=int, default=10)
    args = parser.parse_args()
    if args.command == 'init':
        init(args.out.resolve(), args.started_utc)
    elif args.command == 'build':
        frozen_build(args.out.resolve(), args.line, args.case)
    elif args.command == 'run':
        dispatch(args.out.resolve(), args.workers)
    else:
        close(args.out.resolve())


if __name__ == '__main__':
    cli()
