"""Regenerate only the minutes in a frozen completed revision case."""
import argparse
from pathlib import Path
from shutil import copyfile, copytree

from experiments.procurement_attribution_topic_e2e.run import isolated_call
from multifile_reconstruction.reasoning_graph_mvp.logic_first import attribution_materials
from multifile_reconstruction.reasoning_graph_mvp.logic_first.attribution_open_meetings import write_open_packet
from multifile_reconstruction.reasoning_graph_mvp.logic_first.completed_revision import RECORDS, attach_revision_notes
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_graph import read_json, save_json
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_office import digest
from multifile_reconstruction.reasoning_graph_mvp.logic_first.program_operators import require
from multifile_reconstruction.reasoning_graph_mvp.logic_first.unified_program import ownership_paths

CHANGED = {f'public/{RECORDS}', f'private/reference/{RECORDS}', 'private/contract.json'}


def rebuild(original, destination):
    source = original / 'case'
    private = source / 'private'
    frozen = read_json(private / 'freeze.json')
    require(all(digest(source / name) == sha for name, sha in frozen.items()), 'The source pack changed')
    graph = read_json(private / 'graph.json')
    truth = read_json(private / 'truth.json')
    event = truth['event']
    rows = truth['before'][event['source']]
    fk = ownership_paths(graph, event['source'])[0][0][0]
    contract = read_json(private / 'contract.json')
    approved = contract['approved_ticket']
    tickets = [approved] + [ticket for ticket in contract['evidence'] if ticket != approved]
    packets = []
    for ticket in tickets:
        evidence = contract['evidence'][ticket]
        index = contract['row_indexes'][evidence['record_key']]
        packets.append({'ticket': ticket, 'record_key': evidence['record_key'],
                        'owner': evidence['owner'], 'index': index, 'link': rows[index][fk]})
    settings = read_json(original / 'input.json')
    summary = read_json(original / 'summary.json')
    seed = settings['seed'] + summary['attempt'] - 1
    records = attribution_materials.authored_records(
        graph, packets, event, fk, destination / 'proposals' / 'attribution',
        seed, 'medium', False, writer=write_open_packet,
    )

    package = destination / 'case'
    copytree(source, package)
    public, new_private = package / 'public', package / 'private'
    evidence, record_count = attach_revision_notes(public, packets, records)
    for ticket, record in evidence.items():
        prior = contract['evidence'][ticket]
        require((record['owner'], record['record_key']) == (prior['owner'], prior['record_key']),
                'The business ground truth changed')
    contract['evidence'] = evidence
    save_json(new_private / 'contract.json', contract)
    copyfile(public / RECORDS, new_private / 'reference' / RECORDS)
    new_frozen = {name: digest(package / name) for name in frozen}
    require(all(new_frozen[name] == sha for name, sha in frozen.items() if name not in CHANGED),
            'An asset other than the minutes or their citations changed')
    save_json(new_private / 'freeze.json', new_frozen)
    save_json(destination / 'summary.json', {**summary, 'notes_only_replay': True, 'record_count': record_count,
              'unchanged_frozen_files': len(set(frozen) - CHANGED)})
    return record_count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    attribution_materials.call_business = isolated_call
    print(rebuild(args.original, args.destination), flush=True)


if __name__ == '__main__':
    main()
