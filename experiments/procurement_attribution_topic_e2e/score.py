"""Prepare isolated Office tasks and score both evidence attribution and submission."""
import argparse
from collections import defaultdict
from itertools import combinations
import re
from pathlib import Path
from shutil import copytree

from multifile_reconstruction.reasoning_graph_mvp.logic_first.attribution_office import grade_submission
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_graph import read_json, save_json
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_office import read_observations
from multifile_reconstruction.reasoning_graph_mvp.logic_first.program_office import encode_groups
from multifile_reconstruction.reasoning_graph_mvp.logic_first.program_reference import reference


def prepare(package, destination):
    copytree(package / 'public', destination / 'public')
    bindings = read_json(package / 'private/evidence_map.json')
    # All of these fields describe native locations or publicly displayed labels.
    fields = ('node_id', 'label', 'file', 'category', 'chart', 'series', 'value_type',
              'location', 'evidence_id', 'boolean_encoding')
    save_json(destination / 'binding_locations.json',
              [{key: item[key] for key in fields if key in item} for item in bindings])


def score(package, destination):
    contract = read_json(package / 'private/attribution_contract.json')
    oracle = read_json(package / 'private/oracle.json')
    submission = destination / 'submission'
    evidence = contract['evidence_text']
    expected = {key: item['owner_key'] for key, item in evidence.items()}
    first = read_json(destination / 'first_attribution.json')
    office = grade_submission(submission, oracle, contract)
    fields = {row['object']: row for row in office['objects']}
    checks = office['checks']
    mistakes = [{'record': key, 'expected': answer, 'observed': first.get(key), 'text': evidence[key]['text']}
                for key, answer in expected.items() if first.get(key) != answer]
    wrong_fields = [
        {**item, 'source_object': fields[item['object']]['misattribution_matching_business_fields']}
        for item in checks if item['group'] == 'business_by_object' and not item['pass']
    ]
    citations = {item['object']: item['observed'] for item in checks if item['group'] == 'evidence_by_object'}
    # Diagnose alternative identifiers without altering the original score.
    # Interpret ticket labels only through the submitted reconciliation citations.
    alias_owners = defaultdict(set)
    attributed_ticket_sources = defaultdict(set)
    for owner, records in citations.items():
        for record in records:
            for ticket in re.findall(r'(?<![A-Za-z0-9_-])Q[0-9]{5}(?![A-Za-z0-9_-])', evidence.get(record, {}).get('text', '')):
                alias_owners[ticket].add(owner)
                if first.get(record) == owner and expected[record] != owner:
                    attributed_ticket_sources[owner].add(expected[record])
    aliases = {ticket: next(iter(owners)) for ticket, owners in alias_owners.items() if len(owners) == 1}
    cluster_checks = [
        ((first.get(left) == first.get(right)) == (expected[left] == expected[right]))
        for left, right in combinations(expected, 2)
        if first.get(left) not in (None, 'UNCERTAIN') and first.get(right) not in (None, 'UNCERTAIN')
    ]
    for item in wrong_fields:
        item['assigned_citations'] = {record: first.get(record) for record in citations[item['object']]}
        possible_sources = attributed_ticket_sources[item['object']]
        if len(possible_sources) == 1:
            item['source_object'] = next(iter(possible_sources))
            item['stage'] = 'row_uses_wrong_frozen_ticket'
        else:
            item['stage'] = 'unresolved' if mistakes else 'after_assignment'
    summary = {'attribution_correct': len(expected) - len(mistakes), 'attribution_total': len(expected),
               'unregistered_ids': sorted(first.keys() - expected.keys()), 'attribution_errors': mistakes,
               'grouping_pairs_correct': sum(cluster_checks), 'grouping_pairs_checked': len(cluster_checks),
               'ticket_labels_in_first_file': sum(bool(re.fullmatch(r'Q\d{5}', str(key))) for key in first.values()),
               'diagnostic_attribution_using_submitted_excel': sum(
                   aliases.get(first.get(key), first.get(key)) == answer for key, answer in expected.items()),
               'office_correct': sum(item['pass'] for item in checks), 'office_total': len(checks),
               'office_pass': office['pass'], 'business_rows_pass': office['business_by_object_pass'],
               'wrong_fields': wrong_fields}
    save_json(destination / 'office_score.json', office)
    save_json(destination / 'result.json', summary)
    return summary


def recalculate(package, destination):
    """Execute the graph on the source values actually saved in the first workbook."""
    private = package.parent / 'private'
    graph = read_json(private / 'graph.json')
    truth = read_json(private / 'truth.json')
    surfaces = read_json(private / 'attribution_proof.json')['surfaces']
    bindings = read_json(package / 'private/evidence_map.json')
    source_bindings = [binding for binding in bindings if binding['node_id'] in surfaces]
    actual = read_observations(destination / 'submission', source_bindings)
    sources = {key: truth['old'][key] for key in graph['objects']}
    differing_inputs = []
    for item in actual:
        _, source, index, _, key, field = surfaces[item['node_id']]
        sources[source][index][field] = item['value']
        expected = truth['new'][source][index][field]
        if item['value'] != expected:
            differing_inputs.append({'source': source, 'record': key, 'field': field,
                                     'expected': expected, 'observed': item['value']})
    actual_state = reference(graph, {key: tuple(value) for key, value in sources.items()})
    target = read_json(package.parents[1] / 'proposals/forward/proposal.json')['target']
    outputs = {'differing_source_values': differing_inputs,
               'targets': {key: actual_state[key] for key in graph['targets']},
               'per_object': actual_state[target]}
    save_json(destination / 'independent_recalc.json', encode_groups(outputs))
    return outputs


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
        recalculate(args.package, args.workspace)


if __name__ == '__main__':
    main()
