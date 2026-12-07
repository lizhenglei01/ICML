"""Exercise the existing topic/goal replay path with different business graphs."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from docx import Document
from pptx import Presentation

from .attribution_office import read_records
from .difficulty_profiles import PROFILES, build_tier
from .hotel_graph import save_json
from .hotel_office import grade, same_category_note
from .publication_policy import assess_conclusion
from .scenario_author import unified_request
from .unified_office import BUSINESS_NOTE_REQUIREMENTS, GUIDANCE_PAIR_REQUIREMENTS, build
from .unified_program import compile_objects, partial, schema_description


def source(key, label, primary, rows, fields):
    return {"id": key, "label": label, "rows": rows,
            "key": {"id": primary, "label": "登记号", "examples": []}, "fields": fields}


def number(key, label, unit, low, high):
    return {"id": key, "label": label, "kind": "number", "unit": {unit: 1}, "min": low, "max": high, "step": 1}


def op(key, label, operator, *inputs, **params):
    return {"id": key, "label": label, "op": operator, "inputs": list(inputs), "params": params}


def inventory():
    topic, goal, level = "仓储补货", "复核可发料库存并更新物料名单", 1
    observed = {"title": "库存发料复核", "period": "2026-Q4", "decision_object": "stock",
                "objects": [source("stock", "物料登记", "material", 6, [
                    number("on_hand", "在库量", "item", 10, 25),
                    number("reserved", "预留量", "item", 1, 7),
                ])]}
    forward = {"target": "available", "definition": "可发料量等于在库量减预留量", "nodes": [
        op("available", "可发料量", "SUB", "stock", left="on_hand", right="reserved", **{"as": "available_qty"}),
    ]}
    policy = {"roster": "eligible", "reports": ["count"], "nodes": [
        op("filtered", "达到发料门槛的物料", "FILTER_NUM", "available",
           field="available_qty", comparison="GE", threshold=15),
        op("eligible", "可发料物料名单", "PROJECT_SET", "filtered", field="material"),
        op("count", "可发料物料种数", "COUNT", "eligible"),
    ]}
    return topic, goal, level, observed, forward, policy, {"action": "正式发料", "prerequisite": "库位复核"}


def training():
    topic, goal, level = "企业培训", "复核试点小组并更新下一阶段名单", 4
    observed = {"title": "培训试点名单复核", "period": "2026-Q4", "decision_object": "teams",
                "objects": [
        source("teams", "学习小组", "team", 6, [
            {"id": "region", "label": "培训片区", "kind": "category", "values": ["东区", "南区", "北区"]},
        ]),
        source("sessions", "练习记录", "session", 12, [
            {"id": "owner", "label": "学习小组", "kind": "reference", "target": "teams"},
            number("logged", "登记练习时长", "hour", 10, 30),
            number("interrupted", "暂停时长", "hour", 1, 5),
        ]),
    ]}
    forward = {"target": "effective", "definition": "有效练习时长等于登记时长减暂停时长", "nodes": [
        op("effective", "有效练习时长", "SUB", "sessions", left="logged", right="interrupted", **{"as": "hours"}),
    ]}
    policy = {"roster": "pilot", "reports": ["count"], "nodes": [
        op("located", "按片区关联的练习", "LOOKUP", "effective", "teams", on=["owner", "team"], field="region"),
        op("by_region", "片区练习分组", "GROUP_BY", "located", by=["region"]),
        op("totals", "片区练习总时长", "GROUP_SUM", "by_region", value="hours", **{"as": "total_hours"}),
        op("ranked", "片区练习排名", "RANK", "totals", score="total_hours", order="DESC"),
        op("top", "优先试点片区", "TOP_K", "ranked", k=1),
        op("regions", "优先试点片区集合", "PROJECT_SET", "top", field="region"),
        op("selected", "候选试点小组", "FILTER_IN", "teams", "regions", field="region"),
        op("pilot", "试点小组名单", "PROJECT_SET", "selected", field="team"),
        op("count", "试点小组数", "COUNT", "pilot"),
    ]}
    return topic, goal, level, observed, forward, policy, {"action": "开展试点培训", "prerequisite": "授课计划确认"}


def training_local():
    topic, goal, _, observed, forward, _, publication = training()
    teams, sessions = observed['objects']
    teams['fields'].extend(sessions['fields'][1:])
    observed['objects'] = [teams]
    forward['nodes'][0]['inputs'] = ['teams']
    policy = {'roster': 'pilot', 'reports': ['count'], 'nodes': [
        op('eligible', '达到练习门槛', 'FILTER_NUM', 'effective', field='hours', comparison='GE', threshold=17),
        op('pilot', '试点小组名单', 'PROJECT_SET', 'eligible', field='team'),
        op('count', '试点小组数', 'COUNT', 'pilot'),
    ]}
    return topic, goal, 1, observed, forward, policy, publication


def training_group_threshold():
    topic, goal, _, observed, forward, policy, publication = training()
    policy['nodes'][3:5] = [op('top', '达到时长门槛的片区', 'FILTER_NUM', 'totals',
                              field='total_hours', comparison='GE', threshold=68)]
    return topic, goal, 3, observed, forward, policy, publication


def training_ranked_summary():
    topic, goal, level, observed, forward, policy, publication = training()
    policy['nodes'].append(op('selected_hours', '入选片区有效练习时长', 'TOTAL', 'top', field='total_hours'))
    policy['reports'].append('selected_hours')
    return topic, goal, level, observed, forward, policy, publication


def procurement():
    topic, goal, level = '供应商采购审批', '复核本期入选供应商及其地区覆盖并更新采购简报', 1
    observed = {"title": "季度供应商评审", "period": "2026-Q4", "decision_object": "suppliers",
                "objects": [source("suppliers", "供应商评分台账", "supplier", 6, [
                    {"id": "region", "label": "地区", "kind": "category", "values": ["华东", "华西"]},
                    number("gross", "质量初评分", "point", 83, 100),
                    number("deduction", "质量扣分", "point", 1, 6),
                ])]}
    forward = {"target": "adjusted", "definition": "质量终评分等于质量初评分减质量扣分", "nodes": [
        op("adjusted", "质量终评分", "SUB", "suppliers", left="gross", right="deduction", **{"as": "score"}),
    ]}
    policy = {"roster": "selected", "reports": ["count"], "nodes": [
        op("qualified", "通过质量门槛", "FILTER_NUM", "adjusted", field="score", comparison="GE", threshold=88),
        op("selected", "入选供应商名单", "PROJECT_SET", "qualified", field="supplier"),
        op("count", "入选供应商数", "COUNT", "selected"),
    ]}
    return topic, goal, level, observed, forward, policy, {"action": "正式下单", "prerequisite": "采购审批"}


def record_proposals(root, fixture, *, business_notes=False, review_guidance=False, difficulty_tier=None):
    topic, goal, level, observations, forward, policy, publication = fixture()
    base, schemas = compile_objects(observations)
    output, _ = partial(base, schemas, forward)
    requirements = GUIDANCE_PAIR_REQUIREMENTS if review_guidance else BUSINESS_NOTE_REQUIREMENTS if business_notes else None
    steps = {
        "observations": ({"material_requirements": requirements} if requirements else {}, observations),
        "forward": (observations, forward),
        "backward": ({"observations": observations,
                      "target": {"definition": forward["definition"], "schema": schema_description(output)}},
                     {"nodes": forward["nodes"], "target": forward["target"]}),
        "policy": ({"observations": observations, "forward": forward, "forward_target": schema_description(output)}, policy),
        "publication": ({"decision_object": base["objects"][base["decision_object"]]["label"],
                         "decision_result": next(node["label"] for node in policy["nodes"] if node["id"] == policy["roster"])},
                        publication),
    }
    for stage, (context, proposal) in steps.items():
        directory = root / "proposals" / stage
        if difficulty_tier:
            context = PROFILES[difficulty_tier].author_context(stage, context)
        save_json(directory / "request.json", unified_request(stage, topic, goal, level, context))
        save_json(directory / "proposal.json", proposal)
    return topic, goal, level, publication


class PublicationRevisionTest(unittest.TestCase):
    def test_difficulty_tiers_render_measurably_different_tasks_for_the_same_goal(self):
        for tier, fixture, expected in (
            ('easy', training_local, (4, 2, 1, False)),
            ('medium', training_group_threshold, (9, 3, 2, False)),
            ('hard', training_ranked_summary, (10, 3, 3, True)),
        ):
            with self.subTest(tier=tier), TemporaryDirectory() as directory:
                root = Path(directory)
                topic, goal, _, _ = record_proposals(root, fixture, review_guidance=True, difficulty_tier=tier)
                report = build_tier(topic, goal, tier, root, reuse=True, attempts=1)
                self.assertTrue(report['passed'], report)
                metrics = report['difficulty']
                self.assertEqual(tuple(metrics[key] for key in ('proved_depth', 'minimum_evidence_files',
                                                               'current_charts_to_update', 'publication_prerequisite')),
                                 expected)
                self.assertEqual(metrics['current_charts_to_update'], metrics['current_tables_to_update'])
                self.assertEqual(sum(metrics['operator_width_by_layer']), len(report['operator_sequence']))
                self.assertTrue(report['controls']['reference'])
                self.assertFalse(report['controls']['missed_current_chart'])
                self.assertFalse(report['controls']['extra_archived_chart_edit'])
                if tier != 'easy':
                    self.assertGreater(metrics['affected_other_entities'], 0)
                if tier == 'hard':
                    self.assertGreater(metrics['gains'], 0)
                    self.assertGreater(metrics['losses'], 0)
                    self.assertGreater(metrics['changed_numeric_reports'], 0)
                    self.assertGreater(max(metrics['operator_width_by_layer']), 1)
                    self.assertFalse(report['controls']['publication_omitted'])
                instruction = (root / 'case/public/instruction.md').read_text(encoding='utf-8')
                self.assertNotIn('图表', instruction)
                self.assertNotIn('发布名单', instruction)

    def test_difficulty_profile_checks_theme_independent_depth_boundaries(self):
        for tier, accepted, rejected in (('easy', 5, 6), ('medium', 9, 10), ('hard', 10, 9)):
            with self.subTest(tier=tier):
                PROFILES[tier].check_depth(accepted)
                with self.assertRaisesRegex(ValueError, 'outside the requested range'):
                    PROFILES[tier].check_depth(rejected)

    def test_high_tier_minutes_and_publication_prerequisite_are_independently_graded(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            topic, goal, _, publication = record_proposals(root, training_ranked_summary,
                                                         review_guidance=True, difficulty_tier='hard')
            report = build_tier(topic, goal, 'hard', root, reuse=True, attempts=1, approval_minutes=True)
            self.assertTrue(report['passed'], report)
            case = root / 'case'
            oracle = json.loads((case / 'private/oracle.json').read_text())
            choice = oracle['amendment_attribution']
            instruction = (case / 'public/instruction.md').read_text()
            for text in (choice['ticket'], choice['record_key'], choice['owner'], publication['prerequisite']):
                self.assertNotIn(text, instruction)
            minutes = read_records(case / 'public/records.docx')
            self.assertEqual({row['public_id'] for row in minutes if publication['prerequisite'] in row['text']},
                             {choice['evidence'][0]})
            self.assertFalse(any(publication['prerequisite'] in para.text
                                 for para in Document(case / 'public/policy.docx').paragraphs))
            self.assertEqual(report['difficulty']['current_charts_to_update'], 3)
            self.assertEqual(report['reference_grade']['attribution'], {'passed': 4, 'total': 4})
            self.assertEqual(report['approval_minutes_controls'], {
                'correct': True,
                'wrong_attribution_only': False,
                'correct_attribution_with_missing_prerequisite': False,
                'wrong_object_followed_through': {'actual_oracle': False, 'alternate_oracle': True},
            })

    def test_review_category_separators_preserve_the_actual_categories(self):
        expected = '地区为华东、华西。'
        self.assertTrue(same_category_note('地区为华东, 华西。', expected))
        self.assertTrue(same_category_note('地区为华东，华西。', expected))
        self.assertFalse(same_category_note('地区为华东, 华南。', expected))

    def test_publication_semantics(self):
        policy = {"action": "正式发料", "prerequisite": "库位复核"}
        for sentence, status in (
            ("物料甲。完成库位复核后方可正式发料。", "present"),
            ("物料甲。正式发料前必须先完成库位复核。", "present"),
            ("物料甲入选。", "omitted"),
            ("物料甲。可先正式发料，再完成库位复核。", "reversed"),
            ("物料甲。库位确认好了就可以把料发出去。", "needs_review"),
        ):
            with self.subTest(sentence=sentence):
                self.assertEqual(assess_conclusion(sentence, ["物料甲"], policy),
                                 {"roster": True, "prerequisite": status})

    def test_replays_distinct_business_graphs(self):
        for fixture in (inventory, training):
            with self.subTest(fixture=fixture.__name__), TemporaryDirectory() as name:
                root = Path(name)
                topic, goal, level, publication = record_proposals(root, fixture)
                report = build(topic, goal, level, root, reuse=True, attempts=1, publication_revision=True)
                self.assertTrue(report["passed"], report)
                package = root / "case"
                self.assertNotIn(publication["prerequisite"], (package / "public" / "instruction.md").read_text())
                oracle = json.loads((package / "private" / "oracle.json").read_text())
                self.assertEqual(oracle["publication_conclusion"]["policy"], publication)
                self.assertTrue(grade(package / "private" / "reference", oracle)["pass"])
                controls = json.loads((package / "private" / "native_controls.json").read_text())
                for status in ("omitted", "reversed"):
                    negative = controls[f"publication_{status}"]
                    self.assertFalse(negative["pass"])
                    self.assertEqual(negative["status"], status)
                    self.assertEqual(set(negative["failed_objects"]),
                                     {oracle["publication_conclusion"]["object"], "publication_prerequisite"})

    def test_adjacent_chart_notes_respect_their_own_dependencies(self):
        for fixture in (inventory, training):
            with self.subTest(fixture=fixture.__name__), TemporaryDirectory() as name:
                root = Path(name)
                topic, goal, level, _ = record_proposals(root, fixture)
                report = build(topic, goal, level, root, reuse=True, attempts=1,
                               publication_revision=True, ppt_scope_revision=True)
                self.assertTrue(report["passed"], report)
                private = root / "case" / "private"
                oracle = json.loads((private / "oracle.json").read_text())
                notes = [row for row in oracle["bindings"] if row["location"]["kind"] == "chart_note"]
                changed, = (row for row in notes if row["role"] == "output")
                stable, = (row for row in notes if row["role"] == "context")
                self.assertEqual(changed["location"]["slide"], stable["location"]["slide"])
                self.assertNotEqual(changed["location"]["shape"], stable["location"]["shape"])
                by_id = {row["evidence_id"]: row for row in oracle["evidence_checks"]}
                before = by_id[changed["evidence_id"]]
                other = by_id[stable["evidence_id"]]
                self.assertEqual(before["before"], other["before"])
                self.assertEqual(other["before"], other["after"])
                self.assertNotEqual(before["before"], before["after"])
                controls = json.loads((private / "native_controls.json").read_text())
                for control, selected in (("missed_chart_note", [changed]), ("extra_chart_note_edit", [stable]),
                                          ("both_chart_note_errors", notes)):
                    self.assertFalse(controls[control]["pass"])
                    self.assertEqual({key for key in controls[control]["failed_objects"] if key.startswith("evidence:")},
                                     {row["evidence_id"] for row in selected})

    def test_procurement_coverage_changes_with_membership_but_approval_rule_stays(self):
        with TemporaryDirectory() as name:
            root = Path(name)
            topic, goal, level, _ = record_proposals(root, procurement, business_notes=True)
            report = build(topic, goal, level, root, reuse=True, attempts=1, ppt_business_notes=True)
            self.assertTrue(report["passed"], report)
            private = root / "case" / "private"
            oracle = json.loads((private / "oracle.json").read_text())
            notes = {row["label"]: row for row in oracle["bindings"] if row["location"]["kind"] == "chart_note"}
            covered, approval = notes["地区覆盖"], notes["后续办理"]
            self.assertEqual(covered["location"]["slide"], approval["location"]["slide"])
            self.assertEqual((covered["role"], approval["role"]), ("output", "context"))
            values = {row["evidence_id"]: row for row in oracle["evidence_checks"]}
            rule = values[approval["evidence_id"]]
            self.assertEqual(rule["before"], rule["after"])
            self.assertIn("完成采购审批后方可正式下单", rule["after"])
            self.assertTrue(report["controls"]["reference"])
            for name in ("missed_chart_note", "extra_chart_note_edit", "both_chart_note_errors"):
                self.assertFalse(report["controls"][name])

    def test_guidance_pair_changes_only_the_standing_instruction_placement(self):
        for fixture in (procurement, training):
            with self.subTest(fixture=fixture.__name__), TemporaryDirectory() as name:
                root = Path(name)
                topic, goal, level, _ = record_proposals(root, fixture, review_guidance=True)
                report = build(topic, goal, level, root, reuse=True, attempts=1, ppt_review_guidance=True)
                self.assertTrue(report['passed'], report)
                check = report['pair_check']
                self.assertEqual(check['only_native_object_relocated'], 'issued.note.1')
                self.assertNotEqual(*check['guidance_slides'].values())
                self.assertEqual(check['protected_guidance']['before'], check['protected_guidance']['after'])
                self.assertNotEqual(check['changed_conclusion']['before'], check['changed_conclusion']['after'])
                instruction = (root / 'case/adjacent/public/instruction.md').read_text(encoding='utf-8')
                self.assertIn('找出因本次更正而失实的内容', instruction)
                for hint in ('review.xlsx', 'policy.docx', 'briefing.pptx', '原生图表', '发布名单', '核对要点', '地区覆盖',
                             '上次发布快照'):
                    self.assertNotIn(hint, instruction)
                oracle = json.loads((root / 'case/adjacent/private/oracle.json').read_text())
                values = {row['evidence_id']: row for row in oracle['evidence_checks']}
                charts = {role: {row['category']: values[row['evidence_id']] for row in oracle['bindings']
                                 if row['location']['kind'] == 'chart_cache' and row['role'] == role}
                          for role in ('output', 'context')}
                self.assertTrue(charts['output'])
                self.assertEqual({key: row['before'] for key, row in charts['output'].items()},
                                 {key: row['before'] for key, row in charts['context'].items()})
                self.assertTrue(any(row['before'] != row['after'] for row in charts['output'].values()))
                self.assertTrue(all(row['group'] == 'protected' for row in charts['context'].values()))
                chart_policy, = (row for row in values.values() if row['node_id'] == 'policy.chart_sources')
                self.assertIn('review.xlsx', chart_policy['before'])
                self.assertIn('已归档的上一版发布记录', chart_policy['before'])
                for case in report['guidance_variants'].values():
                    self.assertTrue(case['controls']['reference'])
                    self.assertFalse(case['controls']['missed_chart_note'])
                    self.assertFalse(case['controls']['extra_chart_note_edit'])
                    self.assertFalse(case['controls']['missed_current_chart'])
                    self.assertFalse(case['controls']['extra_archived_chart_edit'])

    def test_three_current_views_share_required_values_but_have_distinct_locations(self):
        with TemporaryDirectory() as name:
            root = Path(name)
            topic, goal, level, _ = record_proposals(root, procurement, review_guidance=True)
            report = build(topic, goal, level, root, reuse=True, attempts=1,
                           ppt_review_guidance=True, ppt_current_views=3)
            self.assertTrue(report['passed'], report)
            for layout, case in report['guidance_variants'].items():
                package = root / 'case' / layout
                cover = Presentation(package / 'public/briefing.pptx').slides[0]
                cover_text = [shape.text for shape in cover.shapes if shape.has_text_frame]
                self.assertTrue(cover_text)
                self.assertFalse(any('执行复核' in line or '发布会签' in line for line in cover_text))
                oracle = json.loads((package / 'private/oracle.json').read_text())
                values = {row['evidence_id']: row for row in oracle['evidence_checks']}
                views = {}
                for row in oracle['bindings']:
                    if row.get('chart') and values[row['evidence_id']]['group'] == 'required':
                        sites = views.setdefault(row['chart'], {})
                        sites.setdefault(row['location']['kind'], set()).add(row['location']['slide'])
                self.assertEqual(len(views), 3)
                self.assertEqual(len({page for sites in views.values() for page in sites['chart_cache']}), 3)
                self.assertEqual(len({page for sites in views.values() for page in sites['table']}), 3)
                self.assertTrue(all(sites['chart_cache'] == sites['chart_workbook'] for sites in views.values()))
                for control in ('missed_current_chart', 'missed_current_table', 'extra_archived_chart_edit'):
                    self.assertFalse(case['controls'][control])
