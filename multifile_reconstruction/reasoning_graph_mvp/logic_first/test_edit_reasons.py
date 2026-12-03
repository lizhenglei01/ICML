import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from .edit_reasons import LOG_NAME, check_edit_reasons, request_edit_reasons


class EditReasonsTest(unittest.TestCase):
    def test_multiple_locations_are_individually_logged(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / LOG_NAME
            row = {'file': 'briefing.pptx', 'location': '第 13 页说明', 'before': '债务为零',
                   'after': '债务金额未公开', 'source': 'institution_source.xlsx / PublishedValues',
                   'reason': '来源标为 PS，当前说明不符合来源'}
            path.write_text('\n'.join(json.dumps(edit, ensure_ascii=False) for edit in
                                      (row, {**row, 'location': '第 9 页图表', 'before': '0', 'after': '<empty>'})))
            self.assertEqual(check_edit_reasons(path, {'briefing.pptx'}, {'briefing.pptx'}),
                             {'status': 'present', 'entry_count': 2, 'invalid_lines': [], 'unlogged_files': []})
            self.assertIn(str(path), request_edit_reasons(path))

    def test_log_missing_or_without_a_reason_is_flagged(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / LOG_NAME
            files = {'briefing.pptx'}
            self.assertEqual(check_edit_reasons(path, files, files)['status'], 'missing')
            path.write_text('{"file":"briefing.pptx"}\n')
            self.assertEqual(check_edit_reasons(path, files, files),
                             {'status': 'incomplete', 'entry_count': 0, 'invalid_lines': [1],
                              'unlogged_files': ['briefing.pptx']})
            path.write_text('')
            self.assertEqual(check_edit_reasons(path, files, set())['status'], 'present')
