"""Verify and archive the overnight A/B runs without altering submitted files or original scores."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from overnight_ab import LABEL, VERSIONS, unchanged
from research_archive import Archive, digest, git, read, refresh_docs, verify_inventory, write

TITLES = {'assignment': '记录归属', 'repair': '修表范围'}
OUTCOMES = {'both_pass': '两版都对', 'a_only': '仅 A 对', 'b_only': '仅 B 对',
            'both_fail': '两版都错', 'unscored': '未完成或不可评分'}
CASE_NAMES = {
    'procurement': '供应商采购', 'hotel': '酒店经营', 'inventory': '仓库库存',
    'logistics': '物流运营', 'finance': '财务绩效', 'procurement_quality': '供应商质量',
    'hotel_ledger': '酒店经营台账', 'hr_cost': '人力成本与人数',
    'clinic_schedule': '诊室排班', 'inventory_exposure': '仓库库存敞口',
}


def count_concurrency(out):
    starts, endpoints, threads = [], [], set()
    for path in sorted(out.glob('runs/*/*/attempt_*/started.json')):
        start = read(path)
        run = path.with_name('run.json')
        begins = datetime.fromisoformat(start['started_utc'])
        starts.append(begins)
        endpoints.append((begins, 1))
        if run.is_file():
            result = read(run)
            ends = result.get('ended_utc')
            if ends is not None:
                endpoints.append((datetime.fromisoformat(ends), -1))
            for thread in result.get('trace', {}).get('thread_ids', []):
                if thread in threads:
                    raise ValueError('An Agent thread was shared by separate sessions')
                threads.add(thread)
    current = peak = 0
    for _, action in sorted(endpoints):
        current += action
        peak = max(peak, current)
    return {'model_sessions_started': len(starts), 'unique_thread_ids': len(threads),
            'peak_concurrent_sessions': peak}


def get_trial(out, pair, mode):
    directory = out / 'runs' / pair / mode
    record = directory / 'result.json'
    if not record.is_file():
        return {'status': 'running_or_uncollected' if directory.exists() else 'not_started', 'pass': None}, None
    raw = read(record)
    summary = {'status': raw['status'], 'pass': raw['assessment'], 'attempt': raw.get('first_assessable_attempt'),
               'wall_seconds': raw.get('wall_seconds'), 'finish_utc': raw['finish_utc']}
    if raw['status'] != 'SCORED':
        summary['reason'] = raw.get('scoring_error') or raw.get('run_issue')
        return summary, None
    score_path = out / raw['score_location']
    score = read(score_path)
    if score['pass'] is not raw['assessment']:
        raise ValueError('Final result and preserved original score disagree')
    attempt = directory / f"attempt_{raw['first_assessable_attempt']:02d}"
    for filename, expected in raw['submission_sha256'].items():
        if Path(filename).name != filename or digest(attempt / 'submission' / filename) != expected:
            raise ValueError(f'Submitted original differs from last hash: {pair} {mode} {filename}')
    summary['groups'] = score.get('groups', {})
    summary['original_score_sha256'] = digest(score_path)
    summary['first_submission'] = str((attempt / 'submission').relative_to(out))
    summary['original_score'] = raw['score_location']
    summary['grading_status'] = score.get('status')
    if score.get('status') == 'recalculation_failed':
        # The original scorer output remains intact; an engine failure is
        # excluded from the paired behavioral denominator.
        summary['status'] = 'scoring_engine_failure'
        summary['pass'] = None
    if score.get('diagnostics'):
        summary['mechanism'] = score['diagnostics'][0].get('mechanism')
    return summary, score


def transition(a, b):
    if None in (a, b):
        return 'unscored'
    if a and b:
        return 'both_pass'
    if a:
        return 'a_only'
    if b:
        return 'b_only'
    return 'both_fail'


def collect(out, notes_path):
    protocol = read(out / 'protocol.json')
    notes = read(notes_path) if notes_path else {}
    pairs = {}
    counts = {}
    failure_rows = []
    for line, spec in protocol['lines'].items():
        for item in spec['case_order']:
            identifier = item['id']
            pair = f'{line}__{identifier}'
            ready = out / 'ready' / f'{pair}.json'
            attempts = [read(p) for p in sorted((out/'build_attempts'/pair).glob('*.json'))]
            if item['stage'] == 3 and not ready.exists() and not attempts:
                continue
            if ready.exists():
                registered = read(ready)
                if not unchanged(out/'cases'/pair, registered):
                    raise ValueError(f'Frozen pair sources changed: {pair}')
                seed = registered['seed']
                proof = read(out/'cases'/pair/'private/builder_receipt.json')
            else:
                seed, proof = None, {}
            versions = {}
            for mode in VERSIONS:
                result, score = get_trial(out, pair, mode)
                versions[mode] = result
                if score is not None and not score['pass'] and result['pass'] is False:
                    key = f'{pair}/{mode}'
                    note = notes.get(key)
                    if not note:
                        failed = [r for r in score['checks'] if not r['pass']]
                        note = {'public_evidence': '题面和冻结资产',
                                'observed': '、'.join(str(r['object']) for r in failed[:3]),
                                'correct_behavior': '按冻结业务规则修正；上游原因待核实',
                                'impact': '原始对象级评分未通过', 'mechanism': 'unconfirmed'}
                    failure_rows.append({'line': line, 'case': identifier, 'mode': mode,
                                         'evidence_files': [result['original_score'], result['first_submission']], **note})
            pairs[pair] = {'line': line, 'case': identifier, 'stage': item['stage'], 'seed': seed,
                           'case_origin': proof.get('independent_origin') or proof.get('source_graph_sha256'),
                           'build_attempts': [{'seed': row['seed'], 'status': row['status'],
                                               **({'reason': row['reason']} if 'reason' in row else {})}
                                              for row in attempts],
                           'separate_outcomes': versions, 'transition': transition(*(versions[v]['pass'] for v in VERSIONS))}
        counts[line] = dict.fromkeys(OUTCOMES, 0)
        counts[line].update(Counter(row['transition'] for row in pairs.values() if row['line']==line))
    measured = count_concurrency(out)
    elapsed = (datetime.now(timezone.utc)-datetime.fromisoformat(protocol['started_utc'])).total_seconds()
    repeated = {label: sorted({f"{f['line']}/{f['case']}" for f in failure_rows if f['mechanism'] == label})
                for label in {row['mechanism'] for row in failure_rows} if label != 'unconfirmed'}
    return {'protocol_sha256': digest(out/'protocol.json'), 'model': protocol['model'], 'effort': protocol['effort'],
            'timing': {**measured, 'elapsed_seconds': round(elapsed, 1), 'configured_trial_seconds': protocol['trial_seconds'],
                       'dispatch': read(out/'dispatch_complete.json') if (out/'dispatch_complete.json').is_file() else None},
            'pairs': pairs, 'counts': counts, 'failures': failure_rows,
            'priority_replications': {label: cases for label,cases in repeated.items() if len(cases)>1}}


def trial_cell(r):
    if r['pass'] is None:
        return {'not_started': '未启动', 'running_or_uncollected': '运行或未收集'}.get(r['status'], '未评分')
    return '通过' if r['pass'] else '失败'


def render(summary):
    lines = ['# 夜间双线 A/B 实验', '']
    for line, title in TITLES.items():
        rows = [row for row in summary['pairs'].values() if row['line'] == line]
        counts = summary['counts'][line]
        lines.extend([f'## {title}', '',
                      '，'.join(f'{label} {counts[key]} 对' for key, label in OUTCOMES.items()) + '。', '',
                      '| 独立案例 | 种子 | A | B | 配对结论 |',
                      '|---|---:|---|---|---|'])
        for row in rows:
            a, b = (row['separate_outcomes'][mode] for mode in VERSIONS)
            lines.append(f"| {CASE_NAMES[row['case']]} | {row['seed'] or '—'} | {trial_cell(a)} | {trial_cell(b)} | {OUTCOMES[row['transition']]} |")
        lines.append('')
    lines.extend(['## 可核实的交件偏差', ''])
    failures = summary['failures']
    if failures:
        lines.extend(['| 案例与版次 | 公开依据 | 实际填写或改动 | 正确行为 | 业务影响 |',
                      '|---|---|---|---|---|'])
        for f in failures:
            parts = [CASE_NAMES[f['case']]+' '+f['mode'], f['public_evidence'], f['observed'], f['correct_behavior'], f['impact']]
            lines.append('| ' + ' | '.join(p.replace('|', '\\|').replace('\n',' ') for p in parts) + ' |')
        qualifiers = [f['interpretation_limit'] for f in failures if f.get('interpretation_limit')]
        if qualifiers:
            lines.extend(['', *qualifiers])
    else:
        lines.append('没有观察到可核实的业务失败。归属题覆盖版本、已批状态、有效时间及地点或服务约束，修表题覆盖重复计入、漏扣或错误口径引用，以及隐藏输入下的旧功能保护。')
    lines.extend(['', '## 运行与复现', ''])
    timing = summary['timing']
    lines.append(f"使用 GPT-6.2-sol（medium），每题的配置上限为 {timing['configured_trial_seconds']} 秒。"
                 f"启动 {timing['model_sessions_started']} 个独立会话，实测峰值并发 {timing['peak_concurrent_sessions']}。"
                 f"从任务登记起计约 {timing['elapsed_seconds'] / 60:.1f} 分钟。")
    lines.append('每对 A/B 使用字节相同的输入资产。A 仅增加一段归属提示或单元格位置。修表评分使用同一 LibreOffice 引擎及独立输入探针。历史基准未混入本轮成绩。')
    lines.append('归属案分别覆盖采购、酒店、库存、物流、财务及另一份独立生成的供应商质量图。归属线索包含地点、服务范围、批准状态和生效区间。修表案覆盖酒店经营、HR、诊室排班和库存敞口四类工作簿。')
    lines.append('出现相同错误机制的独立案例数仅用于筛选复验对象。各案只答一次。'
                 + ('符合优先复验的机制见逐案摘要。' if summary['priority_replications'] else '未达到优先复验条件。'))
    lines.extend(['',
        '冻结清单、逐项评分和首次 Office 交件均可从归档清单中的私有路径复核。逐案摘要标明了评分路径和 SHA‑256。'
        '公开仓库发布这份摘要，实际工作簿、GT、隐藏输入和轨迹保存在私有档案。', '',
        '复跑时使用一个新输出目录，并对案例执行已登记种子及相同运行器。为让构建可重放，需要现有私有源图归档及 Worldloom 本地检出。', '',
        '1. `python overnight_ab.py init --out <新运行目录> --started-utc <带时区的开始时间>`',
        '2. `PYTHONPATH="$PWD/三方依赖代码/synthetic-foundry/src" python overnight_ab.py run --out <新运行目录> --workers 10`，另一个终端在运行器达到就绪等待后构建案例。',
        '3. `PYTHONPATH="$PWD/三方依赖代码/synthetic-foundry/src" python overnight_ab.py build --out <新运行目录> --line <assignment或repair> --case <案例ID>`',
        '4. `python overnight_ab.py close --out <新运行目录>`，所有已启动任务结束后运行 `python overnight_ab_report.py --out <新运行目录>`。', '',
        '[逐案评分摘要](test_summary.json) · [归档清单](manifest.json)'])
    return '\n'.join(lines) + '\n'


def archive_report(out, notes):
    summary = collect(out, notes)
    archive = Archive(LABEL, out.name)
    archive.tree(out, 'evidence', 'frozen_inputs_first_submissions_and_run_records')
    if notes:
        archive.add(notes, 'diagnostic_notes.json', 'reviewed_failure_evidence')
    write(archive.public / 'test_summary.json', summary)
    (archive.public/'analysis.md').write_text(render(summary), encoding='utf-8')
    archive.seal('夜间双线 A/B 实验', LABEL, {'protocol_sha256': summary['protocol_sha256'],
                 'report_commit': git('rev-parse', 'HEAD'),
                 'model': summary['model'], 'effort': summary['effort'],
                 'original_scores_preserved': True})
    verify_inventory(archive.private, read(archive.public/'manifest.json')['private_archive']['inventory_sha256'])
    refresh_docs()
    print(summary['counts'], summary['timing'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--notes', type=Path)
    args = parser.parse_args()
    archive_report(args.out.resolve(), args.notes)
