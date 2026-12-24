"""Read historical evidence only. Never dereference relationship targets."""
from collections import Counter
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET
import json
import openpyxl

def normalization(B):
    log = (B / 'private_enron_raw/run.log').read_text().splitlines()
    manifest = json.loads((B / 'private_enron_raw/input.json').read_bytes())
    rows = {}
    for tag in ['enron_06', 'enron_07', 'enron_10']:
        assert tag + ' ValueError' in log and manifest[tag]['canonical_sha256'] is None
        rows[tag] = dict(exception='ValueError', branch='run_enron.py:24-25 sanitize → except → h=None',
                         internal_branch=None, conclusion='规范化失败，原因未核实')
    return dict(source='run.log + input.json + run_enron.py', traceback_retained=False,
                historical_scores_changed=False, rows=rows)


def inventory(A, tag):
    counts = dict(http_display=0, relative_file=0, external_workbook=0,
                  connection=0, embedding=0, macro=0, other_external=0)
    with ZipFile(A / 'private_isolated_inputs' / (tag + '.xlsx')) as z:
        for name in z.namelist():
            if not name.endswith('.rels'):
                continue
            for rel in ET.fromstring(z.read(name)):
                kind = rel.get('Type').split('/')[-1].lower()
                target = rel.get('Target').lower()
                if kind == 'hyperlink' and target.startswith(('https://', 'http://')):
                    key = 'http_display'
                elif kind == 'hyperlink' and ':' not in target and not target.startswith(('/', chr(92), '#')):
                    key = 'relative_file'
                elif kind in ('externallink', 'externallinkpath'):
                    key = 'external_workbook'
                elif kind in ('connections', 'connection', 'querytable'):
                    key = 'connection'
                elif kind in ('oleobject', 'package', 'control'):
                    key = 'embedding'
                elif kind in ('vbaproject', 'macrosheet', 'intlmacrosheet', 'xlmacrosheet'):
                    key = 'macro'
                elif rel.get('TargetMode') == 'External':
                    key = 'other_external'
                else:
                    continue
                counts[key] += 1
    return counts


def evidence(A):
    runs = A / 'private_runs'
    w = openpyxl.load_workbook(runs / 'C018.xlsx', keep_links=False)
    sheet = w.worksheets[2]
    import re
    refs = []
    for col in 'CDE':
        formula = sheet[col+'33'].value
        assert formula.startswith('=SUMPRODUCT(')
        refs.append(re.findall(r'\$?[A-Z]+\$?\d+', formula))
    left, center, right = refs
    assert len(left) == len(center) == len(right) == 4
    assert left[-2:] == right[-2:] and all(x.count('$') == 2 for x in left[-2:])
    assert [x.replace('$', '') for x in left[-2:]] == center[-2:]
    attempts = []
    for step in ('step1', 'step2'):
        p, = (runs / step).glob('external_*/C018.json')
        r = json.loads(p.read_bytes())
        assert r['H_alarms'] == 1
        seq = []
        for x in r['attempts']:
            seq.append(x['reject'])
            if x['reject'] == 'joint or exact parity failed':
                assert x['detail']['preexisting'] == [sheet.title+'!D33']
                assert x['failed_checks'] == ['valid','unique','matched']
        attempts.append(seq)
    assert attempts[0] == attempts[1]
    return dict(unit='每条 .rels 关系计一次，仅按类型和目标形式分类，未访问目标',
                relationships={i: inventory(A, i) for i in ('C059','C030','C040')},
                C018=dict(H_alarms=1, sheet_index_1based=3, cell='D33',
                          cause='相邻两列权重区间均为绝对引用，D33 为相对引用，横向平移不一致。仅标记模式异常。',
                          steps='step1 与 step2 顺序相同，按单轮报告',
                          attempts=attempts[0], counts=dict(Counter(attempts[0])),
                          joint_failed_checks=['valid','unique','matched']))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description="Compare authorized private evidence to public summaries")
    parser.add_argument("history_root", type=Path)
    root = parser.parse_args().history_root
    if not __debug__:
        raise RuntimeError("Assertions required")
    assert normalization(root / 'taskB_enron_corpus_v326_blind') == json.loads(
        Path(__file__).with_name('enron_norm_audit.json').read_bytes())
    assert evidence(root / 'taskA_github6_v326_blind') == json.loads(
        Path(__file__).with_name('ooxml_rels_inventory_and_c018.json').read_bytes())
