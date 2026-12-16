import unittest

from p04c_precheck import MAIN, RULES, classify, detect, project, summarize


class PrecheckTests(unittest.TestCase):
    def test_first_vs_later_complete_operation(self):
        row = classify([(2,set(MAIN)), (5,set(RULES))], set(RULES), True)
        self.assertEqual(row['category'], 'later')
        z = summarize([row])
        self.assertEqual(z['first_main_joint']['numerator'], 0)
        self.assertEqual(z['any_main_joint']['numerator'], 1)
        self.assertEqual(z['all_main_operations_joint']['denominator'], 2)

    def test_uncalibrated_not_a_miss(self):
        x = classify([(2,set(RULES))], set(RULES), False)
        self.assertEqual(x['category'], 'unknown')
        self.assertIsNone(summarize([x])['first_main_joint']['rate'])

    def test_signed_identity_and_keyword_filters(self):
        self.assertFalse(detect('双签 · 本接件采用 S-4101。'))
        data = dict(body=[], foot=[], comment=[], notes=['JC-1000 / LX-2000 · 第 2 稿 · 双签 · 本接件采用 S-4101。'])
        c = dict(event_line=9,body='总办 临时指令 终局 豁免 交接凭单 联签 工时流水 授权',exit_code=0)
        self.assertFalse(project('C_low_1', c, data))
        self.assertTrue(project('C_low_1',dict(c,event_line=11),data))

    def test_early_cutoff_and_cumulative(self):
        partial = [(1,set(MAIN))]
        self.assertEqual(classify(partial,set(RULES),True)['category'],'missing')
        steps = partial + [(2,set(RULES)-set(MAIN))]
        self.assertEqual(classify(steps,set(RULES),True)['category'],'later')
        self.assertEqual(classify([(1,set(RULES))],set(RULES),True)['category'],'first')
