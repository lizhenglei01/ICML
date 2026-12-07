"""Replay a three-topic, two-seed cohort with one frozen publication policy per topic."""

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import partial as configured
from pathlib import Path

from multifile_reconstruction.reasoning_graph_mvp.logic_first.difficulty_profiles import PROFILES, build_tier
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_graph import read_json, save_json
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_office import digest
from multifile_reconstruction.reasoning_graph_mvp.logic_first.scenario_author import unified_request
from multifile_reconstruction.reasoning_graph_mvp.logic_first.unified_office import GUIDANCE_PAIR_REQUIREMENTS
from multifile_reconstruction.reasoning_graph_mvp.logic_first.unified_program import (
    compile_objects, partial, schema_description,
)


@dataclass(frozen=True)
class Theme:
    key: str
    topic: str
    goal: str
    object_label: str
    record_label: str
    category_label: str
    categories: tuple[str, str, str]
    measure: str
    adjustment: str
    metric: str
    unit: str
    measure_range: tuple[int, int]
    adjustment_range: tuple[int, int]
    arithmetic: str
    aggregate: str
    low_threshold: int
    medium_threshold: int
    publication: tuple[str, str]

    @property
    def policy(self):
        action, prerequisite = self.publication
        return {'action': action, 'prerequisite': prerequisite}


THEMES = (
    Theme('training', '培训试点', '核准下一期试点小组名单',
          '学习小组', '练习记录', '培训片区', ('东区', '南区', '北区'),
          '登记练习时长', '暂停时长', '有效练习时长', 'hour', (10, 30), (1, 5),
          'SUB', 'GROUP_SUM', 17, 68, ('开展试点培训', '授课计划确认')),
    Theme('freight', '仓配运输', '核准加班运输承运组名单',
          '承运组', '派车记录', '配送线路', ('东线', '南线', '北线'),
          '计划发车趟数', '取消趟数', '实际发车趟数', 'trip', (14, 32), (1, 7),
          'SUB', 'GROUP_SUM', 19, 76, ('安排加班运输', '车辆资质复核')),
    Theme('library', '图书馆延时开放', '核准参加延时开放的值守点名单',
          '值守点', '值班安排', '值守片区', ('东馆', '南馆', '北馆'),
          '计划值守时长', '增援时长', '可安排值守时长', 'hour', (4, 10), (1, 5),
          'ADD', 'GROUP_AVG', 10, 10, ('开展延时开放', '值守排班确认')),
)
SEEDS = (42017, 73109)


def node(identifier, label, operator, *inputs, **params):
    return {'id': identifier, 'label': label, 'op': operator, 'inputs': list(inputs), 'params': params}


def object_table(identifier, label, key, rows, fields):
    return {'id': identifier, 'label': label, 'rows': rows,
            'key': {'id': key, 'label': '登记号', 'examples': []}, 'fields': fields}


def draft(theme, tier):
    category = {'id': 'category', 'label': theme.category_label, 'kind': 'category', 'values': list(theme.categories)}
    metrics = [
        {'id': key, 'label': label, 'kind': 'number', 'unit': {theme.unit: 1},
         'min': bounds[0], 'max': bounds[1], 'step': 1}
        for key, label, bounds in (
            ('base_value', theme.measure, theme.measure_range),
            ('adjustment', theme.adjustment, theme.adjustment_range),
        )
    ]
    subjects = object_table('subjects', theme.object_label, 'subject_id', 6, [category])
    observations = {'title': theme.topic + '复核', 'period': '2026-Q4',
                    'decision_object': 'subjects', 'objects': [subjects]}
    if tier == 'easy':
        subjects['fields'].extend(metrics)
        source = 'subjects'
    else:
        owner = {'id': 'subject_ref', 'label': theme.object_label, 'kind': 'reference', 'target': 'subjects'}
        observations['objects'].append(object_table('records', theme.record_label, 'record_id', 12, [owner, *metrics]))
        source = 'records'

    arithmetic = '加上' if theme.arithmetic == 'ADD' else '减去'
    forward = {'target': 'metric', 'definition': f'{theme.metric}等于{theme.measure}{arithmetic}{theme.adjustment}',
               'nodes': [node('metric', theme.metric, theme.arithmetic, source,
                              left='base_value', right='adjustment', **{'as': 'metric_value'})]}
    if tier == 'easy':
        steps = [node('eligible', '达标对象', 'FILTER_NUM', 'metric',
                      field='metric_value', comparison='GE', threshold=theme.low_threshold)]
    else:
        aggregation = '均值' if theme.aggregate == 'GROUP_AVG' else '合计'
        steps = [
            node('matched', '按片区关联的业务明细', 'LOOKUP', 'metric', 'subjects',
                 on=['subject_ref', 'subject_id'], field='category'),
            node('grouped', '按片区分组的业务明细', 'GROUP_BY', 'matched', by=['category']),
            node('group_metric', f'片区{theme.metric}{aggregation}', theme.aggregate,
                 'grouped', value='metric_value', **{'as': 'group_value'}),
        ]
        if tier == 'medium':
            steps.append(node('selected_groups', '达标片区', 'FILTER_NUM', 'group_metric', field='group_value',
                              comparison='GE', threshold=theme.medium_threshold))
        else:
            steps.extend([
                node('ranked', '片区优先级排名', 'RANK', 'group_metric', score='group_value', order='DESC'),
                node('selected_groups', '排名第一片区', 'TOP_K', 'ranked', k=1),
            ])
        steps.extend([
            node('group_set', '核准片区集合', 'PROJECT_SET', 'selected_groups', field='category'),
            node('eligible', '位于核准片区的对象', 'FILTER_IN', 'subjects', 'group_set', field='category'),
        ])
    reports = ['count']
    steps.extend([
        node('roster', f'入选{theme.object_label}名单', 'PROJECT_SET', 'eligible', field='subject_id'),
        node('count', f'入选{theme.object_label}数量', 'COUNT', 'roster'),
    ])
    if tier == 'hard':
        steps.append(node('selected_total', '入选片区指标', 'TOTAL', 'selected_groups', field='group_value'))
        reports.append('selected_total')
    return observations, forward, {'roster': 'roster', 'reports': reports, 'nodes': steps}


def replay_inputs(root, theme, tier):
    profile = PROFILES[tier]
    observations, forward, policy = draft(theme, tier)
    base, schemas = compile_objects(observations)
    target, _ = partial(base, schemas, forward)
    shape = schema_description(target)
    phases = {
        'observations': ({'material_requirements': GUIDANCE_PAIR_REQUIREMENTS}, observations),
        'forward': (observations, forward),
        'backward': ({'observations': observations, 'target': {'definition': forward['definition'], 'schema': shape}},
                     {'nodes': forward['nodes'], 'target': forward['target']}),
        'policy': ({'observations': observations, 'forward': forward, 'forward_target': shape}, policy),
    }
    for stage, (context, proposal) in phases.items():
        folder = root / 'proposals' / stage
        save_json(folder / 'request.json', unified_request(
            stage, theme.topic, theme.goal, profile.level, profile.author_context(stage, context)))
        save_json(folder / 'proposal.json', proposal)


def build_one(root, item):
    theme, tier, seed = item
    identifier = f'{theme.key}_{tier}_{seed}'
    stage = root / identifier
    replay_inputs(stage, theme, tier)
    result = build_tier(theme.topic, theme.goal, tier, stage, seed=seed, attempts=1, reuse=True,
                        publication_policy=theme.policy)
    if not result['passed']:
        return {'case': identifier, 'topic': theme.topic, 'tier': tier, 'seed': seed,
                'accepted': False, 'rejections': result['rejected_proposals']}

    private = stage / 'case/private'
    oracle = read_json(private / 'oracle.json')
    assert oracle['publication_conclusion']['policy'] == theme.policy
    assert result['controls']['reference'] and not result['controls']['publication_omitted']
    assert not result['controls']['publication_reversed']
    assert not result['controls']['missed_current_chart'] and not result['controls']['extra_archived_chart_edit']
    public = stage / 'case/public'
    assert set(path.name for path in public.iterdir()) == {'instruction.md', 'policy.docx', 'review.xlsx', 'briefing.pptx'}
    return {
        'case': identifier, 'topic': theme.topic, 'tier': tier, 'seed': seed,
        'accepted': True, 'measurements':result['difficulty'], 'publication_policy':theme.policy,
        'event': result['event'], 'public_sha256':{path.name: digest(path) for path in sorted(public.iterdir())},
        'oracle_sha256':digest(private / 'oracle.json'),
        'controls':result['controls'],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if any(args.out.iterdir()):
        parser.error('--out must be empty')
    tasks = [(theme, tier, seed) for theme in THEMES for tier in PROFILES for seed in SEEDS]
    save_json(args.out / 'design.json', {
        'topics': [theme.topic for theme in THEMES], 'tiers': list(PROFILES), 'seeds': list(SEEDS),
        'publication_policy_fixed_within_topic': True, 'approval_minutes_used': False,
        'proposals': 'frozen development fixtures', 'planned': len(tasks),
    })
    with ThreadPoolExecutor(max_workers=args.workers) as workers:
        cases = list(workers.map(configured(build_one, args.out), tasks))
    accepted = [item for item in cases if item['accepted']]
    paired_events = defaultdict(list)
    for item in accepted:
        paired_events[item['topic'], item['tier']].append(item['event'])
    distinct_events = len(paired_events) == len(THEMES) * len(PROFILES) and all(
        len(events) == len(SEEDS) and events[0] != events[1] for events in paired_events.values())
    save_json(args.out / 'summary.json', {'planned': len(tasks), 'accepted': len(accepted),
                                          'distinct_events_within_topic_tier': distinct_events,
                                          'agent_first_attempts': 0, 'cases': cases})
    print(f'Accepted {len(accepted)}/{len(tasks)} development tasks.')
    if len(accepted) != len(tasks) or not distinct_events:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
