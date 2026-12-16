import unittest
from copy import deepcopy

from p04c_dual_gate import FULL, LINKS, require_match
from p04c_dual_reads import read_op, scan_ledger
from p04c_dual_dependency import flipped


class DualTests(unittest.TestCase):
    def test_equal_counts_swapped_paths_blocked(self):
        frozen={'trajectories':{}}
        projection={}
        for i in range(12):
            arms={a:{'rules':{}, FULL:dict(category='later' if i<(8 if a=='B' else 7) else 'missing',
                        completed_by_step=2 if i<(8 if a=='B' else 7) else None)} for a in LINKS}
            frozen['trajectories'][i]={'arms':{LINKS[a]:deepcopy(row) for a,row in arms.items()}}
            projection[i]=arms
        require_match(frozen,projection,'positive')
        projection[1]['B'],projection[11]['B']=projection[11]['B'],projection[1]['B']
        with self.assertRaises(ValueError):
            require_match(frozen,projection,'swap')

    def test_counterfactual_not_written(self):
        r={'memos':[('J','L',2,'双签','S-1'),('J','L',1,'双签','S-2')]}
        x=flipped(r,{0})
        self.assertEqual(x['memos'][0][-1],'S-2')
        self.assertEqual(r['memos'][0][-1],'S-1')

    def test_filtered_xml_cannot_see_unmatched_slide_facts(self):
        f='JC-1234 / LX-2345 · 第 3 稿 · 双签 · 本接件采用 S-4101。'
        u=dict(body=[],foot=[],notes=[],comment=[],slide_text=[f],slide_table=[],sheet_values=[])
        c=dict(event_line=9,body='总办 临时指令 终局 豁免 交接凭单 联签 工时流水 授权',
               command_sha256='',output_sha256='',summary='',output='',exit_code=0,step=3)
        self.assertFalse(read_op('C_low_1',c,u)[0])
        u['slide_text']=['授权 '+f]
        self.assertIn(f,read_op('C_low_1',c,u)[0])

    def test_row_value_required(self):
        rows={'q':['QZ-655','P-2612','2','终签','0']}
        self.assertEqual(scan_ledger('7 A:QZ-655 B:P-2612 C:2 D:终签 E:0',rows),{'q'})
        self.assertFalse(scan_ledger('7 A:QZ-655 B:P-2612 C:2 D:终签 E:1',rows))
