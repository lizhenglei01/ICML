"""Hash the frozen packages, original submissions, and stage scores."""
import argparse
from pathlib import Path

from research_archive import Archive, git, read, write


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    parser.add_argument('submissions', type=Path)
    parser.add_argument('run_id')
    parser.add_argument('tests', type=Path)
    args = parser.parse_args()
    label = 'procurement_attribution_topic_e2e'
    archive = Archive(label, args.run_id)
    archive.add(args.tests, 'test_run.txt', 'code_test_log')
    archive.add(args.run / 'design.json', 'design.json', 'planned_cases_and_arms')
    archive.add(args.run / 'cli_replay.json', 'cli_replay.json', 'entry_point_reproduction')
    cases = {}
    trials = {}
    for case in ('loading', 'transfer', 'returns'):
        directory = args.run / case
        summary = read(directory / 'summary.json')
        archive.tree(directory, f'generated/{case}', 'graph_model_requests_and_office_packaging')
        cases[case] = {
            'accepted': summary['passed'],
            'input': read(directory / 'input.json'),
            'record_count': summary.get('record_count'),
            'sqlite_nodes_checked': summary.get('sqlite_nodes_checked'),
            'backward_verification': summary.get('backward_verification'),
            'rejected_proposals': summary['rejected_proposals'],
        }
    for trial in sorted(args.submissions.iterdir()):
        if not trial.is_dir():
            continue
        archive.tree(trial, f'first_submissions/{trial.name}', 'blind_workspace_and_first_submission')
        result = trial / 'result.json'
        public = {'score_available': result.is_file()}
        if result.is_file():
            public.update({key: value for key, value in read(result).items()
                           if key not in {'attribution_errors', 'wrong_fields'}})
            public['wrong_field_stages'] = [item['stage'] for item in read(result)['wrong_fields']]
        trials[trial.name] = public
    write(archive.public / 'test_summary.json', {'cases': cases, 'blind_trials': trials})
    archive.seal('从业务主题生成的交接归属题', label, {
        'base_commit': git('rev-parse', 'HEAD'), 'requested_cases': len(cases),
        'entry': 'unified_office.build with a fresh topic, goal and seed',
        'evidence': 'independent handovers and separately extracted summaries',
        'model_route': 'isolated Work Mode sessions linked through files',
        'first_submission_policy': 'save first attribution before editing Office files',
        'solver_editing': 'use an adapter for native object coordinates with solver-supplied values',
        'scored_trials': sum(trial['score_available'] for trial in trials.values()),
    })


if __name__ == '__main__':
    main()
