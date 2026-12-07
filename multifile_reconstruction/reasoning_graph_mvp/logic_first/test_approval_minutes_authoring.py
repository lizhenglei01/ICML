"""Replay domain-specific approval authoring and verify its public clues."""

import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from .approval_minutes_authoring import AUTHOR_SYSTEM, author_request, resolve_authored_minutes, validate_blueprint
from .attribution_office import RECORDS, read_records
from .difficulty_profiles import build_tier
from .hotel_graph import save_json
from .hotel_office import grade
from .test_publication_revision import record_proposals, training_ranked_summary
from .unified_program import compile_objects


TRAINING_MINUTES = {
    'clues': [
        {'label': '实训场地', 'values': ['西楼工坊', '远程教室']},
        {'label': '辅导资料', 'values': ['投影视图', '纸质图册']},
    ],
    'registration': '登记中{first_label}记为{first_value}，同时注明{second_label}为{second_value}。',
    'decision': '送审材料中{second_label}标明{second_value}，{first_label}一栏写作{first_value}。',
}
FREIGHT_MINUTES = {
    'clues': [
        {'label': '装卸区域', 'values': ['东侧月台', '冷链库口']},
        {'label': '货物包装', 'values': ['塑料托盘', '金属周转箱']},
    ],
    'registration': '登记时{second_label}列为{second_value}，{first_label}归在{first_value}。',
    'decision': '来件中{first_label}为{first_value}，另标注{second_label}为{second_value}。',
}


def ranked_freight():
    _, _, level, observed, forward, policy, _ = training_ranked_summary()
    observed['title'] = '加班运输线路复核'
    crews, trips = observed['objects']
    crews['label'] = '承运组'
    crews['fields'][0].update(label='配送线路', values=['东线', '南线', '北线'])
    trips['label'] = '派车记录'
    trips['fields'][0]['label'] = '承运组'
    trips['fields'][1].update(label='计划发车趟数', unit={'trip': 1})
    trips['fields'][2].update(label='取消趟数', unit={'trip': 1})
    forward['definition'] = '实际发车趟数等于计划发车趟数减去取消趟数'
    forward['nodes'][0]['label'] = '实际发车趟数'
    for node, label in zip(policy['nodes'], (
        '关联配送线路的发车记录', '线路发车分组', '线路实发趟数', '线路实发排名', '优先加班线路',
        '优先线路集合', '候选承运组', '承运组名单', '承运组数', '入选线路实发趟数',
    ), strict=True):
        node['label'] = label
    publication = {'action': '安排加班运输', 'prerequisite': '车辆资质复核'}
    return '仓配运输', '复核加班运输线路并发布承运组名单', level, observed, forward, policy, publication


def record_blueprint(root, fixture, blueprint):
    topic, goal, _, observed, *_ = fixture()
    graph, _ = compile_objects(observed)
    request = {'messages': [
        {'role': 'system', 'content': AUTHOR_SYSTEM},
        {'role': 'user', 'content': json.dumps(author_request(topic, goal, graph), ensure_ascii=False)},
    ]}
    save_json(root / 'proposals/approval_minutes/request.json', request)
    save_json(root / 'proposals/approval_minutes/proposal.json', blueprint)


class ApprovalMinutesAuthoringTest(unittest.TestCase):
    def test_replays_authored_minutes_on_training_and_freight(self):
        documents = []
        for fixture, blueprint in ((training_ranked_summary, TRAINING_MINUTES), (ranked_freight, FREIGHT_MINUTES)):
            with self.subTest(topic=fixture()[0]), TemporaryDirectory() as directory:
                root = Path(directory)
                topic, goal, _, publication = record_proposals(root, fixture, review_guidance=True,
                                                             difficulty_tier='hard')
                record_blueprint(root, fixture, blueprint)
                report = build_tier(topic, goal, 'hard', root, reuse=True, attempts=1, approval_minutes=True,
                                    approval_minutes_style='authored')
                self.assertTrue(report['passed'], report)
                self.assertEqual(report['approval_minutes_style'], 'authored')
                case = root / 'case'
                private = case / 'private'
                self.assertEqual(json.loads((private / 'minutes_blueprint.json').read_text()), blueprint)
                rows = read_records(case / 'public' / RECORDS)
                documents.append('\n'.join(row['text'] for row in rows))
                cues = resolve_authored_minutes(rows, blueprint)
                oracle = json.loads((private / 'oracle.json').read_text())
                chosen = oracle['amendment_attribution']
                matched = cues[chosen['ticket']]
                self.assertEqual((matched['link'], matched['owner'], matched['evidence']),
                                 (chosen['record_key'], chosen['owner'], chosen['evidence']))
                for index in range(2):
                    self.assertGreater(sum(row['clue'][index] == matched['clue'][index] for row in cues.values()), 1)
                self.assertIn(publication['prerequisite'], matched['note'])
                self.assertNotIn('受理渠道', documents[-1])
                self.assertTrue(grade(private / 'reference', oracle)['pass'])
                self.assertFalse(grade(private / 'alternate_reference', oracle)['pass'])
                alternate = json.loads((private / 'alternate_oracle.json').read_text())
                self.assertTrue(grade(private / 'alternate_reference', alternate)['pass'])

                changed = deepcopy(rows)
                anchor = next(row for row in changed if row['public_id'] == matched['evidence'][1])
                anchor['text'] = anchor['text'].replace(matched['clue'][0], '未知线索')
                with self.assertRaisesRegex(ValueError, 'Public registration lost a clue'):
                    resolve_authored_minutes(changed, blueprint)
        self.assertNotIn('装卸区域', documents[0])
        self.assertNotIn('实训场地', documents[1])

    def test_rejects_omitted_and_crossed_clues_and_unapproved_facts(self):
        for invalid in (
            '{first_label}为{first_value}。',
            '{first_label}为{second_value}，{second_label}为{first_value}。',
            '批准加班十次。{first_label}为{first_value}，{second_label}为{second_value}。',
            'teams-01来件中{first_label}为{first_value}，{second_label}为{second_value}。',
        ):
            with self.subTest(wording=invalid), self.assertRaises(ValueError):
                validate_blueprint({**TRAINING_MINUTES, 'decision': invalid})
        collisions = deepcopy(TRAINING_MINUTES)
        collisions['clues'][1]['values'][0] = '西楼工坊东室'
        with self.assertRaisesRegex(ValueError, 'distinguishable'):
            validate_blueprint(collisions)
