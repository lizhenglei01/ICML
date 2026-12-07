"""Run staged authorship, choose evidence, and reuse the native Office builder."""
from __future__ import annotations

from itertools import combinations
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from worldloom.render import RenderError

from .business_view import unit_text
from .difficulty_profiles import PROFILES, summarize as summarize_difficulty
from .hotel_graph import save_json
from .hotel_office import BUSINESS_FILES
from .hotel_visibility import audit_layout
from .program_office import build_case
from .program_operators import OPERATORS, require
from .publication_policy import (APPROVAL_LABEL, APPROVAL_NODE, ROSTER_NODE, approval_text, conclusion,
                                 validate_publication)
from .scenario_author import propose_unified
from .scenario_graph import fields
from .review_guidance_pair import verify_pair
from .unified_program import (compile_objects, finalize, partial, revisions, schema_description,
                              verify_backward)

BUSINESS_NOTE_REQUIREMENTS = ('Give the decision object a short business category field such as region. '
                              'A revision can change the categories represented in the roster while the rule '
                              'for the next approved action stays fixed.')
GUIDANCE_PAIR_REQUIREMENTS = ('Give the decision object a short business category field such as region. '
                              'A revision can change the categories represented in the published roster.')
ADDITIONAL_REVIEW_VIEWS = ('执行复核', '发布会签')


def choose_layout(graph, state, event, *, difficulty=None):
    objects = tuple(graph['objects'])
    candidates = [key for key in objects if key != event['source']]
    # Keep the changed record in the workbook. Search table placements for the
    # other evidence, preferring smaller and more readable slide tables.
    choices = [frozenset(ppt) for count in range(len(candidates) + 1) for ppt in combinations(candidates, count)]

    def size(slides):
        return sum(len(state[key]) * len(graph['objects'][key]['fields']) for key in slides)

    targets = {key: state[key] for key in graph['targets']}
    wanted = 3 if graph['level'] >= 3 else 2
    for slides in sorted(choices, key=size):
        if size(slides) > 14:
            continue
        placement = {key: 'ppt' if key in slides else 'excel' for key in objects}
        bundles = {file: {'observations': {key: state[key] for key in objects if placement[key] == file}, 'rules': []}
                   for file in BUSINESS_FILES}
        bundles['word']['rules'].append('policy_gate')
        proof = audit_layout(graph, bundles, targets, enumerate_paths=False)
        if proof['passed'] and proof['minimum_files'] == wanted:
            if difficulty:
                difficulty.check_depth(proof['minimum_depth'])
            return placement, wanted
    raise ValueError('No readable Office placement has the requested registered proof footprint')


def publication_status(word_roster):
    """Bind every published status to literal membership in the Word roster."""
    if any(phrase in word_roster for phrase in ('待复核', '需要复核', '需复核')):
        label, yes, no = '是否需要复核', '需要复核', '无需复核'
    elif any(phrase in word_roster for phrase in ('入选', '入围', '入榜')):
        label, yes, no = '是否最终入选', '入选', '未入选'
    else:
        label, yes, no = '是否列入发布名单', '列入', '未列入'
    legend = f'{label}（1＝{yes}，0＝{no}）'
    explanation = f'「{label}」以现行发布结论中的「{word_roster}」为准。列在该名单中的对象记 1，其余记 0。'
    return {'label': label, 'legend': legend, 'explanation': explanation}


def note_pair(graph, old, new, event):
    """Pick two visible statuses that start equal but respond differently."""
    roster = graph['targets'][0]
    entities = graph['entities']
    changed = [name for name in entities if (name in old[roster]) != (name in new[roster])]
    stable = [name for name in entities if name not in changed]
    # Prefer a second affected entity when the change propagates beyond its owner.
    changed.sort(key=lambda name: name == event['entity'])
    pair = next(((target, neighbor) for target in changed for neighbor in stable
                 if (target in old[roster]) == (neighbor in old[roster])), ())
    return [(f'{name}的本期复核标记', int(name in old[roster]), int(name in new[roster])) for name in pair]


def roster_category_note(graph, old, new):
    """Find a category statement whose truth changes with the published roster."""
    roster = graph['targets'][0]
    source = graph['decision_object']
    collection = graph['objects'][source]
    key = collection['key']['id']
    for field in collection['fields']:
        if field['kind'] != 'category':
            continue
        prior = {row[field['id']] for row in old[source] if row[key] in old[roster]}
        current = {row[field['id']] for row in new[source] if row[key] in new[roster]}
        if prior != current:
            title = graph['nodes'][roster]['label']
            label = f'{field["label"]}覆盖'
            prefix = f'{title}中的{field["label"]}为'
            return field['label'], (label, f'{prefix}{"、".join(sorted(prior))}。', f'{prefix}{"、".join(sorted(current))}。')


def business_note_pair(graph, old, new, publication):
    if note := roster_category_note(graph, old, new):
        rule = f'完成{publication["prerequisite"]}后方可{publication["action"]}。'
        return [note[1], ('后续办理', rule, rule)]
    return []


def review_guidance_notes(graph, old, new):
    if note := roster_category_note(graph, old, new):
        group, conclusion_note = note
        roster = graph['targets'][0]
        rule = f'发布前请核对{graph["nodes"][roster]["label"]}及其{group}是否与复核工作簿一致。'
        return [conclusion_note, ('核对要点', rule, rule)]
    return []


def surfaces(graph, old, new, event, placement, *, explicit_status=True, publication=None, ppt_notes=None,
             guidance_layout=None, chart_snapshot=False, ppt_current_views=1, approval_in_minutes=False):
    objects = graph['objects']
    roster, *reports = graph['targets']
    titles = {key: node['label'] for key, node in graph['nodes'].items()}
    slots, before, after, cell_map, policies = [], {}, {}, {}, {}

    def add(node, file, role, title, was, now, **chart):
        slots.append({'node_id': node, 'file': file, 'label': title, 'role': role, **chart})
        before[node], after[node] = was, now

    def field_label(spec):
        return f"{spec['label']}（{unit_text(spec['unit'])}）" if spec['kind'] == 'number' else spec['label']

    if publication and not approval_in_minutes:
        policies[APPROVAL_NODE] = approval_text(publication, titles[roster])
    if guidance_layout:
        policies['policy.review_guidance'] = '本核对指引适用于每次发布。' + ppt_notes[1][1]
    event_key, event_label = None, None
    for ix, (source, obj) in enumerate(objects.items()):
        file, pk = placement[source], obj['key']['id']
        descriptions = [f"主键 {pk} 表示{obj['key']['label']}。"]
        for spec in obj['fields']:
            text = f"{spec['id']} 表示{field_label(spec)}"
            if spec['kind'] == 'reference':
                parent = objects[spec['target']]
                text += f"，引用{parent['label']}的主键 {parent['key']['id']}"
            descriptions.append(text + '。')
        policies[f'policy.source.{ix}'] = f"{obj['label']}的数据位于 {BUSINESS_FILES[file]}。" + ''.join(descriptions)
        for row_ix, (prior, revised) in enumerate(zip(old[source], new[source], strict=True)):
            for col, spec in enumerate(obj['fields']):
                key, identity = spec['id'], prior[pk]
                node = f'source.{ix}.{row_ix}.{col}'
                cell_map[node] = (file, source, row_ix, pk, identity, key)
                changed = prior[key] != revised[key]
                if changed:
                    require(event_key is None and file == 'excel', 'Expected one changed workbook cell')
                    event_key, event_label = node, field_label(spec)
                label = f"{obj['label']} · {identity} · {field_label(spec)}"
                add(node, file, 'output' if changed else 'evidence', label, prior[key], revised[key])
    require(event_key, 'Missing amendment in native evidence')
    policies['policy.scope'] = '本轮为合成内部政策。指标按精确值计算，发布汇总显示最多四位小数，四舍六入五成双。'
    status = publication_status(titles[roster]) if explicit_status else None
    if status:
        policies['policy.publication'] = status['explanation'] + '现行状态值沿用数字 1 或 0。'
    if chart_snapshot:
        policies['policy.chart_sources'] = (
            f'简报「复核报表」章节的图表取自 {BUSINESS_FILES["excel"]} 的本期复核报表。'
            '「上次发布快照」取自已归档的上一版发布记录，用于追溯原次发布。'
        )
    for i, rule in enumerate(graph['productions'], 1):
        step = OPERATORS[rule['op']].describe([titles[key] for key in rule['inputs']], rule['program_parameters'])
        policies[f'policy.step.{i}'] = f"{step}结果记为{titles[rule['output']]}。"
    for index, (key, text) in enumerate(policies.items(), 1):
        label = APPROVAL_LABEL if key == APPROVAL_NODE else f'复核口径 {index}'
        add(key, 'word', 'policy', label, text, text)
    chart = status['legend'] if status else '资格状态（通过为 1）'
    label = status['label'] if status else '资格状态'
    series = status['label'] if status else '资格状态（0或1）'
    if chart_snapshot:
        for i, entity in enumerate(graph['entities']):
            issued = entity in old[roster]
            add(f'issued.snapshot.{i}', 'ppt', 'context', f'{entity} · {label} · 上次发布快照',
                issued, issued, chart=f'{chart} · 上次发布快照', category=entity, series=series)
    for i, entity in enumerate(graph['entities']):
        for file in ('excel', 'ppt'):
            if file == 'ppt':
                options = {'chart': chart, 'category': entity, 'series': series}
            else:
                options = {'boolean_encoding': 'numeric'} if status else {}
            add(f'issued.{file}.{i}', file, 'output', f'{entity} · {label}', entity in old[roster], entity in new[roster], **options)
    for view, heading in enumerate(ADDITIONAL_REVIEW_VIEWS[:ppt_current_views - 1], 2):
        for i, entity in enumerate(graph['entities']):
            add(f'issued.ppt_view.{view}.{i}', 'ppt', 'output', f'{entity} · {label} · {heading}',
                entity in old[roster], entity in new[roster],
                chart=f'{chart} · {heading}', category=entity, series=series, additional_review_view=True)
    for i, (label, previous, current) in enumerate(ppt_notes or []):
        layout = ({'review_guidance': True, 'separate_note': guidance_layout == 'separate'}
                  if guidance_layout and i == 1 else {})
        add(f'issued.note.{i}', 'ppt', 'output' if previous != current else 'context',
            label, previous, current, chart_note=chart, **layout)
    new_conclusion = conclusion(new[roster], publication) if publication else ', '.join(sorted(new[roster]))
    add(ROSTER_NODE, 'word', 'output', titles[roster], ', '.join(sorted(old[roster])), new_conclusion)
    for i, key in enumerate(reports):
        unit = graph['nodes'][key]['unit']
        suffix = f'（{unit_text(unit)}）' if unit else ''
        add(f'issued.report.{i}', 'word', 'output', titles[key] + suffix, round(old[key], 4), round(new[key], 4))
    amendment = (f"# {graph['title']}｜{graph['period']}\n\n"
                 f"已批准更正{titles[event['source']]}中的 {event['record']}（对应 {event['entity']}）。"
                 f"将{event_label}由 {event['before']} 改为 {event['after']}，根据工作空间资料重做复核。\n\n")
    if guidance_layout:
        task = (amendment + '请复核整套材料，找出因本次更正而失实的内容并更新，'
                '使最终交付反映更正后的业务结果。保留仍然正确的内容、现有表现格式和原生结构。\n\n'
                '按原文件名交付三份原生文件。\n')
        return slots, before, after, task, cell_map, policies, event_key
    update = f"「{status['label']}」" if status else '受影响的资格'
    edit_source = '更正既有字段' if status else '更正台账'
    plot = f"「{status['label']}」表和原生图表" if status else '资格表和原生图表（通过记为1）'
    if ppt_notes:
        plot += '，并使图旁说明与本期结果一致'
        if isinstance(ppt_notes[0][1], str):
            plot += '。更新说明时沿用原有句式，多个类别按名称 Unicode 升序用顿号分隔'
    scope = status['explanation'] + '沿用现有数字格式，状态不变的格子保持原样。\n' if status else ''
    word_update = '按本期核准口径更新' if publication else '更新'
    task = (amendment + f"- 在 {BUSINESS_FILES['excel']} {edit_source}并更新{update}。\n"
            f"- 在 {BUSINESS_FILES['word']} {word_update}{titles[roster]}和{'、'.join(titles[key] for key in reports)}。"
            "名单按 Unicode 升序排列，用英文逗号加空格分隔。\n"
            f"- 在 {BUSINESS_FILES['ppt']} 更新{plot}。\n\n"
            f'{scope}'
            '提交三份原生文件，保留其他正确记录、政策、公式和版式。\n')
    return slots, before, after, task, cell_map, policies, event_key


def build(topic, goal, level, root, *, seed=8128, attempts=3, reuse=False, effort='low', attribution=False,
          attribution_evidence='context', completed_revision=False, publication_revision=False,
          ppt_scope_revision=False, ppt_business_notes=False, ppt_review_guidance=False, ppt_current_views=1,
          difficulty_tier=None, approval_minutes=False, approval_minutes_style='template', publication_policy=None):
    root = Path(root)
    require(not (root / 'case').exists(), 'Choose a new output directory for an accepted case')
    require(level in {1, 2, 3, 4} and attempts > 0, 'Invalid level or attempt count')
    settings = {'topic': topic, 'goal': goal, 'level': level, 'seed': seed, 'builder': 'unified'}
    difficulty = PROFILES[difficulty_tier] if difficulty_tier is not None else None
    if publication_policy is not None:
        require(difficulty is not None and publication_revision, 'A shared publication policy requires a difficulty tier')
        publication_policy = validate_publication(publication_policy)
        settings['publication_policy'] = publication_policy
    require(approval_minutes_style == 'template' or (approval_minutes and approval_minutes_style == 'authored'),
            'Authored minutes style requires approval minutes')
    if approval_minutes:
        require(difficulty_tier == 'hard', 'Approval minutes currently require the hard tier')
        settings['approval_minutes'] = True
        if approval_minutes_style == 'authored':
            settings['approval_minutes_style'] = approval_minutes_style
    if difficulty:
        require(level == difficulty.level and ppt_review_guidance
                and ppt_current_views == difficulty.current_views
                and publication_revision == (difficulty.publication_prerequisite or publication_policy is not None),
                'Profile settings must match the requested difficulty tier')
        settings['difficulty_tier'] = difficulty_tier
    require(sum((attribution, completed_revision, publication_revision)) <= 1, 'Choose one material mode')
    if publication_revision or ppt_business_notes:
        settings['material_mode'] = 'publication_revision'
    require(sum((ppt_scope_revision, ppt_business_notes, ppt_review_guidance)) <= 1, 'Choose one PPT note mode')
    require(type(ppt_current_views) is int and 1 <= ppt_current_views <= 1 + len(ADDITIONAL_REVIEW_VIEWS),
            'Unsupported number of current PPT views')
    require(ppt_current_views == 1 or ppt_review_guidance, 'Multiple current views require review guidance')
    if ppt_review_guidance:
        require(not (attribution or completed_revision), 'Review guidance requires the standard revision builder')
        settings['ppt_review_guidance'] = True
        if ppt_current_views > 1:
            settings['ppt_current_views'] = ppt_current_views
    if ppt_scope_revision or ppt_business_notes:
        require(not (attribution or completed_revision), 'Chart notes require the standard revision builder')
        settings['ppt_business_notes' if ppt_business_notes else 'ppt_scope_revision'] = True
    if completed_revision:
        settings['material_mode'] = 'completed_revision'
    if attribution:
        settings['material_mode'] = 'attribution_pair'
        if attribution_evidence != 'fields':
            settings['attribution_evidence'] = attribution_evidence
    previous = json.loads((root / 'input.json').read_text()) if (root / 'input.json').is_file() else None
    chart_snapshot = ppt_review_guidance and (previous is None or previous.get('review_chart_snapshot') is True)
    if chart_snapshot:
        settings['review_chart_snapshot'] = True
    version = previous.get('publication_status_version', 0) if previous is not None else 1
    require(version in (0, 1), 'Unknown publication status version')
    if version == 1:
        settings['publication_status_version'] = version
    if previous is not None:
        require(previous == settings, 'Output directory already belongs to another run')
    save_json(root / 'input.json', settings)
    failures = []
    for i in range(1, attempts + 1):
        proposal_root = root / 'proposals'
        if i > 1:
            proposal_root = proposal_root / f'attempt_{i:02}'

        def author(stage, context):
            directory = proposal_root / stage
            if difficulty:
                context = difficulty.author_context(stage, context)
            return propose_unified(stage, topic, goal, level, context, directory,
                                   reuse=reuse or (directory / 'proposal.json').is_file(), effort=effort)

        stage = 'observations'
        try:
            context = {'previous_validation': failures[-1]} if failures else {}
            if ppt_business_notes:
                context['material_requirements'] = BUSINESS_NOTE_REQUIREMENTS
            if ppt_review_guidance:
                context['material_requirements'] = GUIDANCE_PAIR_REQUIREMENTS
            if attribution or completed_revision:
                context['material_requirements'] = (
                    'Make an amendable source collection with at least three rows and exactly one ownership path '
                    'to the decision objects. No other collection should reference that source. Records about at '
                    'least three distinct decision objects will be documented in independent handovers.'
                )
                if failures:
                    context['display_requirements'] = (
                        'Use Chinese display labels under 20 characters. No commas or explanations in any '
                        'object, primary key, field, category, title or example label. '
                        'Make the forward output uniquely keyed by the decision object with a numeric business measure.'
                    )
            observations = author(stage, context)
            base, schemas = compile_objects(observations)
            stage = 'forward'
            forward = author(stage, observations)
            fields(forward, 'nodes', 'target', 'definition')
            output, _ = partial(base, schemas, forward)
            stage = 'backward'
            backward = author(stage, {'observations': observations,
                                      'target': {'definition': forward['definition'], 'schema': schema_description(output)}})
            fields(backward, 'nodes', 'target')
            stage = 'backward_verification'
            verification = verify_backward(base, schemas, forward, backward, seed)
            save_json(proposal_root / 'backward_verification.json', verification)
            stage = 'policy'
            policy = author(stage, {'observations': observations, 'forward': forward, 'forward_target': schema_description(output)})
            graph = finalize(base, schemas, forward, policy, level)
            if difficulty_tier == 'medium':
                require(not graph['rank_cuts'], 'Medium tier requires a group threshold without a ranked cutoff')
            save_json(proposal_root / 'compiled_graph.json', graph)
            publication = publication_policy
            if publication is None and (publication_revision or ppt_business_notes):
                stage = 'publication'
                publication = validate_publication(author(stage, {
                    'decision_object': graph['objects'][graph['decision_object']]['label'],
                    'decision_result': graph['nodes'][graph['targets'][0]]['label'],
                }))
            blueprint = None
            if approval_minutes_style == 'authored':
                from .approval_minutes_authoring import propose_minutes

                stage = 'approval_minutes_authoring'
                blueprint = propose_minutes(topic, goal, graph, proposal_root / 'approval_minutes', effort, reuse)
            stage = 'revision_and_layout'
            notes = None
            if not (attribution or completed_revision or approval_minutes):
                for selection in revisions(graph, seed + i - 1):
                    if difficulty_tier == 'easy':
                        search = selection[3]
                        if search['affected_other_entities'] or len(search['gains']) + len(search['losses']) != 1:
                            continue
                    if difficulty_tier == 'hard':
                        old, new, *_ = selection
                        if all(round(old[key], 4) == round(new[key], 4) for key in graph['targets'][1:]):
                            continue
                    if ppt_review_guidance:
                        notes = review_guidance_notes(graph, *selection[:2])
                        if not notes:
                            continue
                    elif ppt_scope_revision or ppt_business_notes:
                        notes = (business_note_pair(graph, *selection[:2], publication) if ppt_business_notes
                                 else note_pair(graph, *selection[:3]))
                        if not notes:
                            continue
                        # Emit both positions without revealing which note will change.
                        if (seed + i + selection[3]['event_trials']) % 2:
                            notes = notes[::-1]
                    placement, minimum = choose_layout(graph, selection[1], selection[2], difficulty=difficulty)
                    break
            stage = 'native_package'
            with TemporaryDirectory(dir=root, prefix='.program-') as draft:
                pending = Path(draft) / 'case'
                if completed_revision:
                    from .completed_revision import build_completed_revision

                    result = build_completed_revision(pending, graph, forward['target'], schema_description(output),
                                                      seed + i - 1, proposal_root / 'attribution', effort, reuse)
                elif attribution:
                    from .attribution_office import build_pair

                    result = build_pair(pending, graph, forward['target'], schema_description(output),
                                        seed + i - 1, proposal_root / 'attribution', effort,
                                        reuse=reuse, evidence_mode=attribution_evidence)
                elif approval_minutes:
                    from .approval_minutes_revision import build_minutes_revision

                    result = build_minutes_revision(pending, graph, forward['target'], schema_description(output),
                                                    seed + i - 1, difficulty, publication, blueprint=blueprint)
                elif ppt_review_guidance:
                    def render_guidance_case(package, layout):
                        return build_case(
                            package, graph, seed, selection=selection, minimum_files=minimum,
                            publication=publication,
                            render_surfaces=lambda *args: surfaces(
                                *args, placement, explicit_status=bool(version), publication=publication,
                                ppt_notes=notes, guidance_layout=layout, chart_snapshot=chart_snapshot,
                                ppt_current_views=ppt_current_views),
                        )

                    if difficulty:
                        result = render_guidance_case(pending, difficulty.guidance_layout)
                        oracle = json.loads((pending / 'private/oracle.json').read_text())
                        measured = summarize_difficulty(graph, oracle, result)
                        require(measured['current_charts_to_update'] == measured['current_tables_to_update']
                                == difficulty.current_views
                                and measured['publication_prerequisite'] == (publication is not None),
                                'Rendered targets differ from the requested difficulty profile')
                        result.update(difficulty_tier=difficulty_tier, difficulty=measured,
                                      layout=placement, guidance_layout=difficulty.guidance_layout)
                    else:
                        variants = {layout: render_guidance_case(pending / layout, layout)
                                    for layout in ('adjacent', 'separate')}
                        pair = verify_pair(pending)
                        save_json(pending / 'pair_check.json', pair)
                        result = {**variants['adjacent'], 'guidance_variants': variants, 'pair_check': pair,
                                  'layout': placement}
                else:
                    result = build_case(
                        pending, graph, seed, selection=selection, minimum_files=minimum, publication=publication,
                        render_surfaces=lambda *args: surfaces(
                            *args, placement, explicit_status=bool(version), publication=publication, ppt_notes=notes
                        ),
                    )
                    result['layout'] = placement
                pending.rename(root / 'case')
            result.update(builder='unified', attempt=i, table_count=len(base['objects']),
                          backward_verification=verification, rejected_proposals=failures)
            save_json(root / 'summary.json', result)
            return result
        except (ValueError, KeyError, TypeError, OSError, RuntimeError, ArithmeticError, RenderError, subprocess.SubprocessError) as exc:
            failures.append({'attempt': i, 'stage': stage, 'reason': str(exc)})
            save_json(proposal_root / 'rejection.json', failures[-1])
            print(f'Unified attempt {i} rejected at {stage}: {exc}', flush=True)
    report = {'passed': False, 'level': level, 'builder': 'unified', 'rejected_proposals': failures}
    if difficulty:
        report['difficulty_tier'] = difficulty_tier
    save_json(root / 'summary.json', report)
    return report
