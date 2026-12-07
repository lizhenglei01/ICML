"""Require matching mixed approval minutes before revising native Office results."""

from pathlib import Path
from random import Random
from shutil import copytree
from tempfile import TemporaryDirectory

from .approval_minutes_authoring import render_clues, resolve_authored_minutes
from .attribution_materials import anchor_line, decision_note, field_label, resolve_public, select, ticket_line
from .attribution_office import RECORDS, approved_revision, metric_values, projections, read_records, render_records
from .attribution_open_meetings import mentions
from .completed_revision import conditional_oracle
from .difficulty_profiles import summarize
from .hotel_graph import read_json, save_json
from .hotel_office import BUSINESS_FILES, digest, grade, patch_reference
from .program_office import build_case
from .program_operators import require
from .publication_policy import condition, ROSTER_NODE


ATTRIBUTION = 'attribution.json'


def attribution_checks(directory, expected):
    path = directory / ATTRIBUTION
    try:
        actual = read_json(path) if path.is_file() and not path.is_symlink() else {}
    except (OSError, ValueError):
        actual = {}
    actual = actual if isinstance(actual, dict) else {}
    checks = []
    for name, wanted in expected.items():
        value = actual.get(name)
        matches = value == wanted
        if name == 'evidence':
            matches = (isinstance(value, list) and all(isinstance(item, str) for item in value)
                       and sorted(value) == sorted(wanted))
        checks.append({'object': f'approval_minutes:{name}', 'group': 'attribution',
                       'expected': wanted, 'observed': value, 'pass': matches})
    return checks


def render_minutes(path, graph, old, event, packets, seed, publication, *, blueprint=None):
    source = graph['objects'][event['source']]
    owner = graph['objects'][graph['decision_object']]
    field = field_label(next(item for item in source['fields'] if item['id'] == event['field']))
    key = source['key']['id']
    approved, alternative, _ = packets
    suffix = '本来件核准的发布结论须同时写明名单和后续办理条件。' + condition(publication)
    rows = []
    identifiers = {*graph['entities'], *(row[key] for row in old[event['source']])}
    for packet, pair in zip(packets, ((0, 0), (0, 1), (1, 0)), strict=True):
        record = old[event['source']][packet['index']][key]
        is_approved = packet == approved
        if blueprint is None:
            anchor = anchor_line({**packet, 'link': record}, owner['key']['label'], '原记录编号')
            decision = ticket_line(packet, field, event, is_approved)
            require(not mentions(decision, record) and not mentions(decision, packet['owner']),
                    'One decision exposes its own row or owner')
        else:
            destination = f"承办对象为 {packet['owner']}，原记录编号为 {record}。"
            anchor = render_clues(blueprint, 'registration', pair) + destination
            decision = render_clues(blueprint, 'decision', pair) + f"来件 {packet['ticket']}。"
            decision += decision_note(field, event, is_approved)
            require(not any(mentions(anchor.removesuffix(destination), found) for found in identifiers),
                    'An authored clue duplicates a private case identifier')
        statement = decision + suffix if is_approved else decision
        if blueprint is not None:
            require(not any(mentions(statement, found) for found in identifiers),
                    'One decision exposes a row or owner')
        rows.extend([
            {'section': '概述', 'text': anchor, 'owner_key': packet['owner']},
            {'section': '决定', 'text': statement, 'owner_key': packet['owner']},
        ])
    Random(seed).shuffle(rows)
    for i, row in enumerate(rows, 1):
        row['public_id'] = f'F{i:03}'
    render_records(path, rows, evidence_mode='fields' if blueprint is None else 'context')
    public = read_records(path)
    resolved = resolve_public(public) if blueprint is None else resolve_authored_minutes(public, blueprint)
    require(len(public) == 6, 'Unexpected shape of mixed minutes')
    decisions = {ticket: {**row, 'note': row['note'].split('。', 1)[0] + '。'}
                 for ticket, row in resolved.items()}
    require(approved_revision(decisions) == (approved['ticket'], field, event['before'], event['after']),
            'Read back a different amendment than the graph used')
    require(resolved[approved['ticket']]['note'] == decisions[approved['ticket']]['note'] + suffix
            and sum(condition(publication) in row['text'] for row in public) == 1,
            'Publication prerequisite must occur only in the approved minutes')
    for packet in packets:
        row = resolved[packet['ticket']]
        expected_key = old[event['source']][packet['index']][key]
        require(row['link'] == expected_key and row['owner'] == packet['owner'],
                'Read back a different source-row assignment')
        if blueprint is not None:
            expected_note = decision_note(field, event, packet == approved)
            require(row['note'] == expected_note + (suffix if packet == approved else ''),
                    'Read back an extra, missing or changed approval fact')
    right, wrong = (resolved[item['ticket']] for item in (approved, alternative))
    right_choice = {'ticket': approved['ticket'], 'record_key': right['link'],
                    'owner': right['owner'], 'evidence': right['evidence']}
    wrong_choice = {'ticket': approved['ticket'], 'record_key': wrong['link'],
                    'owner': wrong['owner'], 'evidence': [right['evidence'][0], wrong['evidence'][1]]}
    require(all(sum(row['clue'][i] == right['clue'][i] for row in resolved.values()) > 1 for i in (0, 1)),
            'A single clue uniquely exposes the approved row')
    return right_choice, wrong_choice


def build_minutes_revision(root, graph, target, schema, seed, profile, publication, *, blueprint=None):
    from .unified_office import choose_layout, review_guidance_notes, surfaces

    metrics = projections(graph, target, schema)
    old, new, event, search, _, _, packets, wrong = select(
        graph, seed, lambda state: metric_values(state, metrics), completed=True,
        eligible=lambda before, after: review_guidance_notes(graph, before, after)
        and any(round(before[key], 4) != round(after[key], 4) for key in graph['targets'][1:]),
    )
    notes = review_guidance_notes(graph, old, new)
    placement, minimum = choose_layout(graph, new, event, difficulty=profile)

    def render(previous, current, amendment, current_notes):
        return surfaces(graph, previous, current, amendment, placement, publication=publication,
                        ppt_notes=current_notes, guidance_layout=profile.guidance_layout, chart_snapshot=True,
                        ppt_current_views=profile.current_views, approval_in_minutes=True)

    slots, before, after, instruction, cells, policies, event_key = render(old, new, event, notes)
    heading, _, actions = instruction.split('\n\n', 2)
    task = (heading + '\n\n以随附的 records.docx 为准。先找出获批来件，核对它对应的承办对象和原记录。'
            '根据承办登记和来件决定判断归属，并按获批纪要对发布结论的要求办理。\n\n'
            f'编辑前提交 {ATTRIBUTION}，其中 ticket 为获批来件号，record_key 为原记录编号，'
            'owner 为承办对象业务键，evidence 为支持判断的两条纪要编号。随后在同一会话完成修订。\n\n'
            + actions)
    result = build_case(root, graph, seed, selection=(old, new, event, search), minimum_files=minimum,
                        publication=publication,
                        render_surfaces=lambda *_: (slots, before, after, task, cells, policies, event_key))
    public, private = root / 'public', root / 'private'
    true_choice, other_choice = render_minutes(public / RECORDS, graph, old, event, packets, seed, publication,
                                               blueprint=blueprint)
    require(event['record'] == true_choice['record_key'], 'Selected amendment differs from public minutes')

    oracle_path = private / 'oracle.json'
    oracle = read_json(oracle_path)
    oracle['amendment_attribution'] = true_choice
    save_json(oracle_path, oracle)
    reference = private / 'reference'
    save_json(reference / ATTRIBUTION, true_choice)
    correct = grade(reference, oracle)
    require(correct['pass'], 'Combined reference failed scoring')
    save_json(private / 'native_reference_evaluation.json', correct)
    manifest_path = private / 'native_manifest.json'
    manifest = read_json(manifest_path)
    manifest['public_sha256'][RECORDS] = digest(public / RECORDS)
    manifest['reference_sha256'][ATTRIBUTION] = digest(reference / ATTRIBUTION)
    save_json(manifest_path, manifest)

    alternate_event = {**event, 'record': other_choice['record_key'], 'entity': other_choice['owner'],
                       'record_index': packets[1]['index']}
    alternate_notes = review_guidance_notes(graph, old, wrong) or [(notes[0][0], notes[0][1], notes[0][1]), notes[1]]
    require([note[0] for note in notes] == [note[0] for note in alternate_notes],
            'Alternate graph affects a different type of coverage note')
    _, _, alternative, *_ = render(old, wrong, alternate_event, alternate_notes)
    alternate_reference = private / 'alternate_reference'
    bindings = oracle['bindings']
    patch_reference(public, alternate_reference, bindings, before, alternative, files=BUSINESS_FILES)
    save_json(alternate_reference / ATTRIBUTION, other_choice)
    alternate = conditional_oracle(public, alternate_reference, bindings, before, alternative)
    alternate['amendment_attribution'] = other_choice
    alternate['publication_conclusion'] = {**oracle['publication_conclusion'], 'names': sorted(wrong[graph['targets'][0]])}
    require(grade(alternate_reference, alternate)['pass'] and not grade(alternate_reference, oracle)['pass'],
            'Wrong-object execution did not produce a separate verifiable result')
    save_json(private / 'alternate_oracle.json', alternate)

    with TemporaryDirectory(dir=root) as scratch:
        only_mapping = Path(scratch) / 'only_mapping'
        copytree(reference, only_mapping)
        save_json(only_mapping / ATTRIBUTION, other_choice)
        mapping_score = grade(only_mapping, oracle)
        require(not mapping_score['pass']
                and {row['group'] for row in mapping_score['checks'] if not row['pass']} == {'attribution'},
                'Mapping control changed an Office result')
        omitted = Path(scratch) / 'omitted'
        roster = sorted(new[graph['targets'][0]])
        patch_reference(reference, omitted, [item for item in bindings if item['node_id'] == ROSTER_NODE],
                        {ROSTER_NODE: after[ROSTER_NODE]}, {ROSTER_NODE: ', '.join(roster)}, files=BUSINESS_FILES)
        save_json(omitted / ATTRIBUTION, true_choice)
        omission_score = grade(omitted, oracle)
        omission_flags = {row['object'] for row in omission_score['checks'] if not row['pass']}
        require(omission_flags == {oracle['publication_conclusion']['object'], 'publication_prerequisite'},
                'Prerequisite omission control changed attribution or another output')

    controls = {
        'correct': True,
        'wrong_attribution_only': False,
        'correct_attribution_with_missing_prerequisite': False,
        'wrong_object_followed_through': {'actual_oracle': False, 'alternate_oracle': True},
    }
    save_json(private / 'approval_minutes_controls.json', controls)
    measured = summarize(graph, oracle, result)
    require(measured['current_charts_to_update'] == measured['current_tables_to_update'] == profile.current_views,
            'Combined edition lost a current chart or table')
    if blueprint is not None:
        save_json(private / 'minutes_blueprint.json', blueprint)
        result['approval_minutes_style'] = 'authored'
    return {**result, 'difficulty_tier': 'hard', 'difficulty': measured, 'layout': placement,
            'guidance_layout': profile.guidance_layout, 'approval_minutes': True,
            'approval_minutes_controls': controls, 'reference_grade': correct['groups']}
