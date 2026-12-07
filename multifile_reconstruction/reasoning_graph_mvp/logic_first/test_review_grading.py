"""Regress the adjudicated differences without weakening business checks."""

from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
import unittest

from docx import Document

from .hotel_graph import read_json
from .hotel_office import digest
from .publication_policy import condition
from .review_grading import grade_review, project_publication_paragraph, same_category_set
from .test_publication_revision import record_proposals, training
from .unified_office import build


class OfficeReviewGradingTest(unittest.TestCase):
    def test_coverage_same_set_but_no_missing_or_extra_values(self):
        expected = '试点小组名单中的培训片区为东区、南区。'
        self.assertTrue(same_category_set('试点小组名单中的培训片区为南区和东区。', expected))
        for note in (
            '试点小组名单中的培训片区为南区。', '试点小组名单中的培训片区为南区、东区、北区。',
            '试点小组名单中的培训片区为南区、东区、东区。', '试点小组名单排除的培训片区为南区、东区。',
        ):
            self.assertFalse(same_category_set(note, expected), note)

    def test_publication_projection_requires_the_correct_section_and_condition(self):
        spec = {'names': ['一组'], 'policy': {'action': '开展试点培训', 'prerequisite': '授课计划确认'}}
        for group, clause in (
            ('档案管理', condition(spec['policy'])),
            ('复核结论', '可先开展试点培训，再完成授课计划确认。'),
        ):
            with self.subTest(group=group, clause=clause):
                doc = Document()
                doc.add_heading('复核结论 / Issued conclusions', level=1)
                doc.add_paragraph('试点小组名单 — 一组')
                if group != '复核结论':
                    doc.add_heading(group, level=1)
                doc.add_paragraph(clause)
                self.assertIsNone(project_publication_paragraph(doc, spec, '试点小组名单'))

    def test_genuine_unrelated_edit_is_rejected_after_a_valid_representation_change(self):
        with TemporaryDirectory() as name:
            root = Path(name)
            topic, goal, level, publication = record_proposals(root, training)
            result = build(topic, goal, level, root, reuse=True, attempts=1, publication_revision=True)
            self.assertTrue(result['passed'], result)
            case = root / 'case/private'
            oracle = read_json(case / 'oracle.json')
            submission = root / 'submission'
            copytree(case / 'reference', submission)
            word = submission / 'policy.docx'
            doc = Document(word)
            roster, = (p for p in doc.paragraphs if p.text.startswith('试点小组名单 — '))
            roster.runs[-1].text = roster.runs[-1].text.split('。', 1)[0]
            retention, = (p for p in doc.paragraphs if p.text.startswith('档案管理 / '))
            retention.insert_paragraph_before('后续办理条件 — ' + condition(publication))
            doc.save(word)
            original_hash = digest(word)
            result = grade_review(submission, oracle)
            self.assertFalse(result['strict']['pass'])
            self.assertTrue(result['review']['pass'])
            self.assertEqual(original_hash, digest(word))
            doc.paragraphs[-1].runs[-1].text = '删除原留存说明。'
            doc.save(word)
            result = grade_review(submission, oracle)
            self.assertIsNotNone(result['publication_projection'])
            self.assertFalse(result['review']['pass'])
