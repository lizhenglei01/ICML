"""Restore all-record attribution while replaying the same ten revision cases."""
import argparse
from pathlib import Path
from shutil import copyfile, copytree

from multifile_reconstruction.reasoning_graph_mvp.logic_first.completed_revision import (
    FULL_ATTRIBUTION_TASK, RECORDS, attach_revision_notes, read_records,
)
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_graph import read_json, save_json
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_office import digest
from multifile_reconstruction.reasoning_graph_mvp.logic_first.program_operators import require
from multifile_reconstruction.reasoning_graph_mvp.logic_first.unified_program import ownership_paths


def replay_case(original, destination):
    source = original / 'case'
    private = source / 'private'
    frozen = read_json(private / 'freeze.json')
    require(all(digest(source / name) == sha for name, sha in frozen.items()), 'The source pack changed')

    source_records = {}
    for path in sorted(original.glob('proposals/attribution/source_*/validated_minutes.json')):
        for item in read_json(path)['records']:
            require(item['text'] not in source_records, 'The original records are not distinguishable by text')
            source_records[item['text']] = item
    records = read_records(source / 'public' / RECORDS)
    require(len(records) == len(source_records), 'Original source and Word record counts differ')
    for record in records:
        record.update({key: source_records[record['text']][key] for key in ('kind', 'owner_key')})

    contract = read_json(private / 'contract.json')
    by_id = {record['public_id']: record for record in records}
    approved = contract['approved_ticket']
    packets = []
    for ticket, entry in sorted(contract['evidence'].items(), key=lambda item: item[0] != approved):
        key = entry['record_key']
        anchor = by_id[entry['evidence'][0]]
        require(anchor['kind'] == 'owner' and anchor['owner_key'] == entry['owner'],
                'The archived anchor does not match its source')
        anchor['text'] = anchor['text'].replace(f'，原记录编号 {key}', '').replace(key, '')
        anchor['text'] = anchor['text'].replace('  ', ' ').replace(' ，', '，')
        packets.append({'ticket': ticket, 'record_key': key, 'owner': entry['owner']})

    graph = read_json(private / 'graph.json')
    truth = read_json(private / 'truth.json')
    event = truth['event']
    rows = truth['before'][event['source']]
    fk = ownership_paths(graph, event['source'])[0][0][0]
    corrected = rows[event['record_index']]
    possible = [row for row in rows if row[fk] == corrected[fk] and row[event['field']] == event['before']]
    extra_fact = None
    if len(possible) != 1:
        require(original.name == 'm02' and graph['title'] == '工区返工复核'
                and corrected['inspected'] == 22
                and sum(row['inspected'] == corrected['inspected'] for row in possible) == 1,
                'The amended record is ambiguous after removing the row ID')
        extra_fact = '该批共验收22台设备。'
        by_id[contract['evidence'][approved]['evidence'][0]]['text'] += extra_fact

    package = destination / 'case'
    copytree(source, package)
    public, new_private = package / 'public', package / 'private'
    instruction = public / 'instruction.md'
    content = instruction.read_text(encoding='utf-8')
    marker = '随后在同一会话中完成修订。'
    require(content.count(marker) == 1, 'The original instructions cannot be extended in place')
    instruction.write_text(content.replace(marker, FULL_ATTRIBUTION_TASK + marker), encoding='utf-8')

    evidence, count = attach_revision_notes(public, packets, records, full_attribution=True)
    require(evidence == contract['evidence'], 'The replay changed the amendment or attribution anchors')
    contract['record_owners'] = {record['public_id']: record['owner_key'] for record in records}
    save_json(new_private / 'contract.json', contract)
    copyfile(public / RECORDS, new_private / 'reference' / RECORDS)
    allowed = {'public/instruction.md', f'public/{RECORDS}', f'private/reference/{RECORDS}', 'private/contract.json'}
    new_frozen = {name: digest(package / name) for name in frozen}
    require({name for name, sha in frozen.items() if new_frozen[name] != sha} == allowed,
            'The replay changed a freeze file outside instructions and minutes')
    save_json(new_private / 'freeze.json', new_frozen)
    save_json(destination / 'summary.json', {'record_count': count, 'extra_fact': extra_fact,
              'identical_frozen_files': len(frozen) - len(allowed)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    replay_case(args.original, args.destination)


if __name__ == '__main__':
    main()
