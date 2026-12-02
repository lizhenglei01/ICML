"""Combine completed native assets with evidence that identifies a correction."""
from __future__ import annotations

from pathlib import Path
from shutil import copyfile

from ...revision import snapshot
from .attribution_materials import authored_records, select
from .attribution_office import RECORDS, metric_values, projections, read_records, render_records
from .attribution_open_meetings import mentions, write_open_packet
from .hotel_graph import read_json, save_json
from .hotel_office import (BUSINESS_FILES, build_layout, digest, grade, native_controls,
                           patch_reference, serial, structural_key)
from .program_office import check_reference, encode_groups, read_sources
from .program_operators import require
from .program_reference import reference
from .unified_office import surfaces


FULL_ATTRIBUTION_TASK = (
    '在同一个 attribution.json 中另外提交 record_owners。它是一个对象，键为每条纪要的 F 编号，'
    '值为该条纪要的承办对象业务键，证据不足填 UNCERTAIN。每条纪要都要提交归属。'
)


def attach_revision_notes(public, packets, records, *, full_attribution=False):
    """Render the authored evidence without adding a public link between the two IDs."""
    render_records(public / RECORDS, records)
    readback = read_records(public / RECORDS)
    expected_text = {item['public_id']: item['text'] for item in records}
    require({item['public_id']: item['text'] for item in readback} == expected_text,
            'Native minutes differ from the validated authored records')
    evidence = {}
    for packet in packets:
        key, ticket, owner = packet['record_key'], packet['ticket'], packet['owner']
        if full_attribution:
            owner_notes = {rec['public_id'] for rec in records
                           if rec['owner_key'] == owner and rec['kind'] == 'owner'}
            anchors = [item for item in readback if item['public_id'] in owner_notes]
            require(not any(mentions(item['text'], key) for item in readback),
                    'A source note reveals an original row ID')
        else:
            anchors = [item for item in readback if mentions(item['text'], key)]
        decisions = [item for item in readback if mentions(item['text'], ticket)]
        require(len(anchors) == len(decisions) == 1, 'Expected one owner note and one amendment note')
        anchor, = anchors
        decision, = decisions
        require(anchor != decision and mentions(anchor['text'], owner) and not mentions(decision['text'], owner),
                'The original record must be in its own handover note')
        evidence[ticket] = {'record_key': key, 'owner': owner,
                            'evidence': [anchor['public_id'], decision['public_id']]}
    approvals = [packet['ticket'] for packet in packets if any(
        mentions(item['text'], packet['ticket']) and '已批准将' in item['text'] for item in readback)]
    require(approvals == [packets[0]['ticket']], 'Public notes do not uniquely identify the approved correction')
    return evidence, len(readback)


def conditional_oracle(public, expected, bindings, before, after):
    """Use the same before-state and native bindings for diagnostic comparisons."""
    files = tuple(BUSINESS_FILES.values())
    observed = snapshot(expected, files)
    changed = {key for binding in bindings if before[binding['node_id']] != after[binding['node_id']]
               for key in structural_key(public, binding)}
    return {
        'files': list(files), 'bindings': bindings,
        'checks': [{'object': key, 'group': 'required' if key in changed else 'protected', 'expected': value}
                   for key, value in sorted(observed.items())],
        'evidence_checks': [{'node_id': binding['node_id'], 'evidence_id': binding['evidence_id'],
                             'after': serial(after[binding['node_id']])} for binding in bindings],
    }


def build_completed_revision(root, graph, target, schema, seed, proposals, effort, reuse):
    old, new, event, search, fk, _, packets, _ = select(
        graph, seed, lambda state: metric_values(state, projections(graph, target, schema)), completed=True,
    )
    check_reference(graph, old, new)
    source = event['source']
    pk = graph['objects'][source]['key']['id']
    for packet in packets:
        packet['record_key'] = old[source][packet['index']][pk]
    require(all(packet['ticket'] not in str(old) for packet in packets), 'Amendment IDs occur in the original data')
    handovers = [{key: value for key, value in packet.items() if key != 'record_key'} for packet in packets]
    records = authored_records(graph, handovers, event, fk, proposals, seed, effort, reuse, writer=write_open_packet)
    placement = dict.fromkeys(graph['objects'], 'excel')
    slots, before, after, instruction, cells, policies, event_key = surfaces(graph, old, new, event, placement)
    heading, actions = instruction.split('\n\n', 2)[0], instruction.split('\n\n', 2)[2]
    task = (heading + '\n\n工作区的 Excel、Word 和 PPT 是更正前已发布的完整成品。'
            '根据 records.docx 查明获批的来件及对应的原记录，再按 policy.docx 更新本期发布结果。'
            '来件号和原记录编号属于不同登记。未获批的来件沿用原值。\n\n'
            '编辑前先保存 attribution.json，包含 ticket（获批来件号）、record_key（原记录编号）、'
            'owner（承办对象）和 evidence（支持判断的纪要编号列表）。'
            + FULL_ATTRIBUTION_TASK + '随后在同一会话中完成修订。\n\n' + actions)
    native = build_layout(root, slots, before, after, task, ppt_size='long', title=graph['title'])
    public, private = root / 'public', root / 'private'
    require(all(any(key.startswith(name + ':') for key in native['required_native_objects'])
                for name in BUSINESS_FILES.values()), 'Revision must change a native object in each deliverable')
    for revised, key in ((False, 'before_observations'), (True, 'after_observations')):
        bundles = read_sources(graph, native[key], cells, policies, event, event_key, revised_source=revised)
        sources = {name: data for bundle in bundles.values() for name, data in bundle['observations'].items()}
        if not revised:
            sources[source][event['record_index']][event['field']] = event['before']
        require(reference(graph, sources) == (new if revised else old), 'Published start or reference disagrees with SQLite')
    evidence, record_count = attach_revision_notes(public, packets, records, full_attribution=True)
    copyfile(public / RECORDS, private / 'reference' / RECORDS)

    bindings = native['oracle']['bindings']
    baseline = conditional_oracle(public, public, bindings, before, before)
    require(grade(public, baseline)['pass'], 'Completed baseline does not pass its own native checks')
    save_json(private / 'baseline_oracle.json', baseline)
    diagnostics = private / 'conditional'
    for packet in packets[1:]:
        index = packet['index']
        row = old[source][index]
        amended = list(old[source])
        amended[index] = {**row, event['field']: event['after']}
        alternative = reference(graph, {**{key: old[key] for key in graph['objects']}, source: tuple(amended)})
        if row[event['field']] == event['after']:
            save_json(diagnostics / f'{index}.json', baseline)
            continue
        _, _, updated, *_ = surfaces(graph, old, alternative, event, placement)
        candidate = diagnostics / f'row_{index}'
        patch_reference(public, candidate, bindings, before, updated, files=BUSINESS_FILES)
        oracle = conditional_oracle(public, candidate, bindings, before, updated)
        require(grade(candidate, oracle)['pass'], 'Conditional expected submission is internally inconsistent')
        save_json(diagnostics / f'{index}.json', oracle)

    controls = native_controls(root, native['oracle'])
    require(len(controls) == 6, 'Missing revision scoring controls')
    save_json(private / 'contract.json', {'approved_ticket': packets[0]['ticket'], 'evidence': evidence,
              'row_indexes': {packet['record_key']: packet['index'] for packet in packets},
              'record_owners': {record['public_id']: record['owner_key'] for record in records}})
    save_json(private / 'graph.json', graph)
    save_json(private / 'truth.json', encode_groups({'before': old, 'after': new, 'event': event, 'search': search}))
    save_json(private / 'source_cell_map.json', cells)
    save_json(private / 'freeze.json', {str(path.relative_to(root)): digest(path)
              for directory in ('public', 'private') for path in sorted((root / directory).rglob('*')) if path.is_file()})
    return {'passed': True, 'material_mode': 'completed_revision', 'level': graph['level'], 'event': event,
            'record_count': record_count, 'required_native_objects': len(native['required_native_objects']),
            'sqlite_nodes_checked': 2 * len(graph['productions']),
            'controls': {key: val['pass'] for key, val in controls.items()}}
