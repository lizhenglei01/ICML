"""Archive every fresh case and first submission, including failures and partial runs."""
import argparse
from collections import Counter
from pathlib import Path

from research_archive import Archive, git, read, write


def archive_run(run, submissions, run_id):
    label = 'completed_attribution_revision'
    archive = Archive(label, run_id)
    archive.tree(run, 'generation', 'original_generation_and_validation')
    archive.tree(submissions, 'submissions', 'blind_workspace_and_first_submission')
    cases = {}
    counts = Counter()
    for case, topic, goal, seed in read(run / 'design.json'):
        summary = run / case / 'summary.json'
        result = submissions / case / 'result.json'
        data = read(summary) if summary.is_file() else {}
        trial = read(result) if result.is_file() else {}
        category = trial.get('category', 'not_scored' if data.get('passed') else 'no_accepted_case')
        counts[category] += 1
        cases[case] = {
            'topic': topic, 'goal': goal, 'seed': seed, 'accepted': bool(data.get('passed')),
            'attempt': data.get('attempt'), 'record_count': data.get('record_count'),
            'sqlite_nodes_checked': data.get('sqlite_nodes_checked'), 'controls': data.get('controls'),
            'attribution': trial.get('attribution'), 'citations_cover_pair': trial.get('citations_cover_pair'),
            'strict_pass': trial.get('office_pass'), 'office_groups': trial.get('office_groups'),
            'category': category, 'independent_business_failures': trial.get('independent_business_failures'),
        }
    write(archive.public / 'test_summary.json', {'counts': dict(counts), 'cases': cases})
    archive.seal('完整旧成品上的纪要归属与反事实更新', label, {
        'code_commit': git('rev-parse', 'HEAD'),
        'source': 'Ten fresh topics and goals using the unified builder and native baseline/reference renderer',
        'model_route': 'Independent Work Mode sessions for generation and solving',
        'first_submission_policy': 'Freeze original attribution before the same session edits the artifacts',
        'business_revision_error': 'Evaluate remaining discrepancies against the inferred first-choice conditional reference',
        'model_transport_note': 'This run is distinct from named Codex CLI model runs.',
    })
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    parser.add_argument('submissions', type=Path)
    parser.add_argument('run_id')
    args = parser.parse_args()
    print(dict(archive_run(args.run, args.submissions, args.run_id)))


if __name__ == '__main__':
    main()
