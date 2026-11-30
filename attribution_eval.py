"""Build, freeze, run and archive the registered grouped/mixed attribution study."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from shutil import copy2
import subprocess
import sys

import automatic_business_eval as runner
from multifile_reconstruction.reasoning_graph_mvp.logic_first import attribution_office as office
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_agent import freeze_packages
from research_archive import Archive, ROOT, digest, git, read, refresh_docs, verify_inventory, write

HANDOFF = ROOT / 'experiments/infoorgbench_two_stage_handoff'
PROTOCOL = HANDOFF / 'attribution_protocol.json'
MODULE = 'multifile_reconstruction.reasoning_graph_mvp.logic_first'
EVAL_SOURCES = (
    Path(__file__), Path(runner.__file__), Path(office.__file__),
    ROOT / (MODULE.replace('.', '/') + '/hotel_office.py'),
    ROOT / 'multifile_reconstruction/revision.py',
)


def protocol(root):
    path = root / 'protocol.json'
    if not path.is_file() or digest(path) != digest(PROTOCOL):
        raise ValueError('Study root requires the registered protocol')
    return read(path)


def case_command(case, config, target):
    return [sys.executable, '-u', '-m', MODULE + '.scenario_bench',
            '--program-level', str(case['level']), '--attribution-pair',
            '--attribution-evidence', config.get('attribution_evidence', 'fields'),
            '--topic', case['topic'], '--goal', case['goal'], '--seed', str(case['seed']),
            '--effort', config['author_effort'], '--attempts', str(config['attempts_per_case']), '--out', str(target)]


def build(root):
    root.mkdir(parents=True, exist_ok=True)
    if not (root / 'protocol.json').is_file():
        copy2(PROTOCOL, root / 'protocol.json')
    config = protocol(root)

    def one(case):
        target = root / 'builds' / case['id']
        target.mkdir(parents=True, exist_ok=True)
        if (target / 'case').is_dir():
            return case['id'], 0
        log = target / 'build.log'
        with log.open('a', encoding='utf-8') as output:
            status = subprocess.run(case_command(case, config, target), stdout=output, stderr=subprocess.STDOUT,
                                    cwd=ROOT, check=False).returncode
        return case['id'], status

    with ThreadPoolExecutor(max_workers=len(config['cases'])) as pool:
        results = dict(pool.map(one, config['cases']))
    write(root / 'build_status.json', results)
    return all(code == 0 for code in results.values())


def score(directory, oracle, frozen):
    contract_path = Path(frozen['package']) / 'private/attribution_contract.json'
    if digest(contract_path) != frozen['contract_sha256']:
        raise ValueError('Attribution scoring contract changed')
    return office.grade_submission(directory, oracle, read(contract_path))


def freeze(root):
    config = protocol(root)
    if config['agent_model'] != runner.MODELS['gpt62']:
        raise ValueError('The registered model does not match the configured evaluation route')
    paths = {}
    case_files = {}
    for case in config['cases']:
        path = root / 'builds' / case['id']
        summary = read(path / 'summary.json')
        require_pair = (summary['passed'] and summary.get('material_mode') == 'attribution_pair')
        require_pair &= summary.get('attribution_evidence', 'fields') == config.get('attribution_evidence', 'fields')
        if not require_pair or office.verify_pair(path / 'case')[0] != summary['public_sha256']:
            raise ValueError(f"Case is not frozen and verified: {case['id']}")
        case_files[case['id']] = {str(file.relative_to(path)): digest(file) for file in
                                  sorted((path / 'case/private').glob('*.json'))}
        for arm in config['variant_order']:
            paths[f"{case['id']}__{arm}"] = path / 'case' / arm
        private = [paths[f"{case['id']}__{arm}"] / 'private' for arm in office.VERSIONS]
        contracts = [read(folder / 'attribution_contract.json') for folder in private]
        common = [{key: value for key, value in contract.items() if key != 'records_sha256'}
                  for contract in contracts]
        if common[0] != common[1] or digest(private[0] / 'oracle.json') != digest(private[1] / 'oracle.json'):
            raise ValueError(f"Versions do not share one scoring contract: {case['id']}")
    frozen = freeze_packages(paths, original_oracle=True, supplementary=(office.RECORDS,))
    for name, package in frozen.items():
        private = paths[name] / 'private'
        contract = private / 'attribution_contract.json'
        package.update(supplementary=(office.RECORDS,), scope_in_task=True,
                       contract_sha256=digest(contract), minimum_depth=None, minimum_files=None)
        if not score(private / 'reference', read(private / 'oracle.json'), package)['pass']:
            raise ValueError(f'Reference no longer passes for {name}')
    return {'protocol_sha256': digest(root / 'protocol.json'), 'git_commit': git('rev-parse', 'HEAD'),
            'case_files_sha256': case_files, 'packages': frozen,
            'grader_sha256': {str(p.resolve().relative_to(ROOT)): digest(p) for p in EVAL_SOURCES},
            'model': config['agent_model'], 'effort': config['agent_effort'], 'workers': config['agent_workers'],
            'timeout_seconds': config['agent_timeout_seconds'], 'frozen_utc': datetime.now(timezone.utc).isoformat()}


def run(root, *, preflight=False):
    freeze_receipt = freeze(root)
    directory = root / ('isolation_preflight' if preflight else 'first_submissions')
    directory.mkdir(exist_ok=False)
    write(directory / 'freeze.json', freeze_receipt)

    def one(name, package):
        try:
            return runner.run_one('gpt62', name, package, directory / name, freeze_receipt['effort'],
                                  preflight=preflight, grader=score, timeout=freeze_receipt['timeout_seconds'])
        except Exception as exc:
            result = {'task': name, 'status': 'HARNESS_ERROR', 'native_pass': None,
                      'error_type': type(exc).__name__, 'reason': str(exc)}
            write(directory / name / 'run.json', result)
            return result

    results = {}
    with ThreadPoolExecutor(max_workers=freeze_receipt['workers']) as pool:
        tasks = {pool.submit(one, name, package): name for name, package in freeze_receipt['packages'].items()}
        for task in as_completed(tasks):
            results[tasks[task]] = task.result()
            write(directory / 'results.json', results)
    threads = [thread for trial in results.values() if trial['status'] == 'COMPLETED'
               for thread in trial['trace']['thread_ids']]
    if len(set(threads)) != len(threads) or len(threads) != sum(r['status'] == 'COMPLETED' for r in results.values()):
        raise ValueError('Completed trials must have six distinct first-session IDs when all complete')
    return results


def archive(root, replay_log):
    config = protocol(root)
    results_path = root / 'first_submissions/results.json'
    trials = read(results_path) if results_path.is_file() else {}
    archive = Archive('source_attribution_ab', root.name)
    archive.add(root / 'protocol.json', 'protocol.json', 'preregistration')
    if replay_log:
        archive.add(replay_log, 'historical/replay_console.txt', 'original_handoff_replay')
    archive.tree(root / 'builds', 'builds', 'construction_and_frozen_assets')
    archive.tree(root / 'initial_build_before_strict_readback', 'initial_construction', 'initial_construction')
    archive.tree(root / 'first_submissions', 'first_submissions', 'first_agent_execution')
    archive.tree(root / 'isolation_preflight', 'isolation_preflight', 'environment_check')
    frozen = read(root / 'first_submissions/freeze.json') if results_path.is_file() else None
    cases = {}
    for case in config['cases']:
        name = case['id']
        path = root / 'builds' / name / 'summary.json'
        summary = read(path) if path.is_file() else {}
        builds = {key: summary.get(key) for key in
                  ('passed', 'attempt', 'record_count', 'objects_tested', 'business_fields', 'sqlite_nodes_checked',
                   'paired_record_sets_equal', 'leak_audit', 'controls', 'rejected_proposals')}
        if builds.get('rejected_proposals'):
            builds['rejected_proposals'] = [{'attempt': a['attempt'], 'stage': a['stage']} for a in builds['rejected_proposals']]
        arms = {}
        for arm in office.VERSIONS:
            key = f'{name}__{arm}'
            trial = trials.get(key, {})
            details = {'status': trial.get('status', 'NOT_RUN'), 'pass': trial.get('native_pass'),
                       'seconds': trial.get('wall_seconds'), 'score_groups': trial.get('score_groups')}
            if trial.get('status') == 'COMPLETED':
                folder = root / 'first_submissions' / key
                raw = read(folder / 'native_evaluation.json')
                package = frozen['packages'][key]
                oracle = read(Path(package['package']) / 'private/oracle.json')
                if score(folder / 'submission', oracle, package) != raw:
                    raise ValueError(f'Saved first submission does not reproduce the recorded score: {key}')
                details['score_replayed'] = True
                details['confirmed_wrong_objects'] = sum(item['diagnosis'] == 'corroborated_wrong_object'
                                                        for item in raw['objects'])
                details['business_pass'] = raw['business_by_object_pass']
                details['citation_pass'] = raw['citation_pass']
            arms[arm] = details
        cases[name] = {'topic': case['topic'], 'seed': case['seed'], 'construction': builds, 'arms': arms}
    result_summary = {'cases': cases, 'planned': 2 * len(cases),
          'historical_replay': {'present': replay_log is not None, 'handoff_commit': '0c31822',
                                'bundle_sha256': digest(HANDOFF / 'infoorgbench-two-stage.zip')},
          'completed': sum(trial['status'] == 'COMPLETED' for trial in trials.values()),
          'correct': sum(trial.get('native_pass') is True for trial in trials.values())}
    write(archive.public / 'test_summary.json', result_summary)
    table = ['# 记录归属配对验收', '', '| 案例 | 纪要条数 | A 分组 | B 混排 |',
             '|---|---:|---|---|']
    for case in cases.values():
        arms = [case['arms'][arm] for arm in office.VERSIONS]
        labels = [('通过' if arm['pass'] else '未通过') if arm['status'] == 'COMPLETED' else arm['status']
                  for arm in arms]
        table.append(f"| {case['topic']} | {case['construction']['record_count']} | {' | '.join(labels)} |")
    table.extend(['', f"GPT-6.2-sol（medium）可评分 {result_summary['completed']}/{result_summary['planned']} 次，"
                  f"全项通过 {result_summary['correct']} 次。逐对象、引用和原生文件结果见 [测试摘要](test_summary.json)。",
                  '', '旧包复放确认地磅题 A 版 15/15、B 版 5/15，B 版总量仍为 2 台，北仓和西仓整行互换。'
                  '新题用两项明示的交接线索确认唯一归属，A/B 共用同一批带编号纪要和原生 Office 交付模板。',
                  '', '错行和错引验收件用于确认评分覆盖。正式首交按冻结评分器单列。'
                  '原始语料、逐条引用、交件、生成尝试及两条执行路径的核对材料见 [归档清单](manifest.json)。'])
    (archive.public / 'analysis.md').write_text('\n'.join(table) + '\n', encoding='utf-8')
    archive.seal('跨文件记录归属 A/B 配对', 'attribution_pair_study',
                 {'experiment_commit': (read(root / 'first_submissions/freeze.json').get('git_commit')
                                        if results_path.is_file() else git('rev-parse', 'HEAD')),
                  'protocol_sha256': digest(root / 'protocol.json'),
                  'model': config['agent_model'], 'effort': config['agent_effort']})
    receipt = read(archive.public / 'manifest.json')['private_archive']['inventory_sha256']
    verify_inventory(archive.private, receipt)
    refresh_docs()
    return archive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('build', 'preflight', 'run', 'archive'))
    parser.add_argument('--study', type=Path, required=True)
    parser.add_argument('--replay-log', type=Path)
    args = parser.parse_args()
    root = args.study.resolve()
    if args.command == 'build':
        if not build(root):
            raise SystemExit(1)
    elif args.command in {'preflight', 'run'}:
        run(root, preflight=args.command == 'preflight')
    else:
        print(archive(root, args.replay_log).public)


if __name__ == '__main__':
    main()
