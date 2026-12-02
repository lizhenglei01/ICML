"""Score the immutable first attribution and the complete native submission."""
import argparse
from pathlib import Path

from experiments.procurement_attribution_topic_e2e.score import prepare
from multifile_reconstruction.reasoning_graph_mvp.logic_first.completed_revision import RECORDS
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_graph import read_json, save_json
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_office import digest, grade


def assess_attribution(choice, contract):
    ticket = choice.get('ticket')
    approved = contract['approved_ticket']
    expected = contract['evidence'][approved]
    row = choice.get('record_key')
    owner = choice.get('owner')
    citations = choice.get('evidence')
    citations_ok = (isinstance(citations, list) and all(isinstance(item, str) for item in citations)
                    and set(expected['evidence']) <= set(citations))
    if ticket == approved and row == expected['record_key'] and owner == expected['owner']:
        return 'correct', citations_ok, 'oracle.json'
    if all(isinstance(item, str) and item.strip() for item in (ticket, row, owner)):
        if ticket in contract['evidence'] and ticket != approved:
            return 'wrong', False, 'baseline_oracle.json'
        if ticket == approved and row in contract['row_indexes']:
            diagnostic = ('oracle.json' if row == expected['record_key']
                          else f"conditional/{contract['row_indexes'][row]}.json")
            return 'wrong', False, diagnostic
        return 'wrong', False, None
    return 'missing', False, None


def business_failures(report):
    """Count erroneous values and broken functionality apart from appearance."""
    errors = []
    for check in report['checks']:
        if check['pass']:
            continue
        key = check['object']
        expected, observed = check.get('expected'), check.get('observed')
        if check['group'] in {'semantic', 'structure'} or key.endswith((':embedded_data', ':chart')):
            errors.append(key)
        elif (isinstance(expected, dict) and expected.get('type') == 'f'
                and (not isinstance(observed, dict) or expected['value'] != observed.get('value'))):
            errors.append(key)
    return errors


def score(package, workspace):
    private, submission = package / 'private', workspace / 'submission'
    if any(digest(package / path) != sha for path, sha in read_json(private / 'freeze.json').items()):
        raise ValueError('A frozen case file was modified')
    first = workspace / 'first_attribution.json'
    try:
        choice = read_json(first) if first.is_file() else {}
    except ValueError:
        choice = {}
    if not isinstance(choice, dict):
        choice = {}
    contract = read_json(private / 'contract.json')
    attribution, citation, alternative = assess_attribution(choice, contract)
    oracle = read_json(private / 'oracle.json')
    missing = [name for name in oracle['files'] if not (submission / name).is_file()]
    result = {'attribution': attribution, 'citations_cover_pair': citation, 'first_choice': choice,
              'missing_office': missing}
    if missing or attribution == 'missing':
        result['category'] = 'incomplete'
    else:
        report = grade(submission, oracle)
        save_json(workspace / 'office_score.json', report)
        conditional = report if alternative == 'oracle.json' else (
            grade(submission, read_json(private / alternative)) if alternative else None)
        if conditional is not None and conditional is not report:
            save_json(workspace / 'conditional_score.json', conditional)
        independent = business_failures(conditional) if conditional is not None else None
        business_errors = business_failures(report)
        result.update(office_pass=report['pass'], office_groups=report['groups'],
                      office_business_failures=business_errors, diagnostic_oracle=alternative,
                      independent_business_failures=independent)
        if attribution == 'wrong':
            if not business_errors:
                result['category'] = 'attribution_recovered'
            elif independent:
                result['category'] = 'both'
            elif independent == []:
                result['category'] = 'attribution_only'
            else:
                result['category'] = 'undetermined'
        elif independent:
            result['category'] = 'revision_only'
        elif not report['pass']:
            result['category'] = 'representation_only'
        else:
            result['category'] = 'pass'
    if 'record_owners' in contract:
        expected = contract['record_owners']
        assigned = choice.get('record_owners')
        if not isinstance(assigned, dict):
            assigned = {}
        wrong = sorted(key for key in expected if key in assigned and assigned[key] != expected[key])
        missing = sorted(expected.keys() - assigned.keys())
        extra = sorted(assigned.keys() - expected.keys())
        result['record_attribution'] = {
            'correct': len(expected) - len(wrong) - len(missing), 'total': len(expected),
            'wrong': wrong, 'missing': missing, 'extra': extra,
            'pass': not (wrong or missing or extra),
        }
        result['full_pass'] = (result['record_attribution']['pass'] and attribution == 'correct'
                               and result.get('office_pass', False))
    record_copy = submission / RECORDS
    if record_copy.is_file() and digest(record_copy) != digest(package / 'public' / RECORDS):
        result['edited_evidence'] = True
    save_json(workspace / 'result.json', result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('prepare', 'score'))
    parser.add_argument('package', type=Path)
    parser.add_argument('workspace', type=Path)
    args = parser.parse_args()
    if args.operation == 'prepare':
        prepare(args.package, args.workspace)
    else:
        print(score(args.package, args.workspace))


if __name__ == '__main__':
    main()
