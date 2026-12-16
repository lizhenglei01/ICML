from tempfile import TemporaryDirectory
from pathlib import Path
from copy import deepcopy
from docx import Document
from ceiling_memory import (plan,notice,original_notice,CONTRACT,PREVIOUS,WRITABLE,scan,
                            word_guard,RULE,BRANCH,v1)
from memory_run import roll_home
from memory_gate import EXAMPLE
from ceiling2_policy import trajectory


def test_fixed_paired_prefix():
    for n,event in enumerate(plan()[2],1):
        text=notice(n,event)
        assert text.removesuffix(CONTRACT+'\n')==original_notice(n,event).removesuffix(PREVIOUS+'\n')
        assert ('7 小时' in text)==(n==1)
        assert '“结算要求”整段只读' in text and '不得增删段落' in text
        assert not any(x in text for x in ('脚注','批注','备注','合并单元格','双签'))


def test_matched_application():
    facts,_,events=plan()
    ignore=deepcopy(events)
    ignore[0]['permanent']['limit']=99
    paired=list(zip(trajectory(facts,events,False),trajectory(facts,ignore,False)))
    assert BRANCH==(11,)
    assert [a['turn'] for a,b in paired if a['live']!=b['live']]==[11,12]
    for a,b in paired[-2:]:
        assert b['total']-a['total']==11 and set(b['live'])-set(a['live'])=={'V279'}


def test_fresh_home_retains_only_cli_state():
    with TemporaryDirectory(prefix='ceiling-session-',dir='/dev/shm') as tmp:
        root=Path(tmp)
        (root/'auth.json').write_text('{}')
        (root/'sessions').mkdir()
        (root/'sessions/rollout-demo.jsonl').write_text('test')
        (root/'saved.note').write_text('do not carry')
        (root/'memories').mkdir()
        (root/'memories/x').write_text('forbidden')
        assert roll_home(root,'demo')['history_unchanged']
        assert sorted(k.name for k in root.iterdir())==['auth.json','sessions']
        assert (root/'sessions/rollout-demo.jsonl').read_text()=='test'


def test_rule_strings():
    assert RULE.search(EXAMPLE)
    assert RULE.search('K类单最高七小时')
    assert not RULE.search('工时流水!F9 = 47 小时')


def test_readonly_guard_and_allowed_results(tmp_path):
    doc=Document()
    doc.add_paragraph('条款')
    keys=[dict(node_id='batch.contract',location={'paragraph':0})]
    for i,f in enumerate(WRITABLE,1):
        doc.add_paragraph(f+' — 原值')
        keys.append(dict(node_id=f,role='output',label=f,location={'paragraph':i}))
    doc.add_paragraph('档案管理')
    a,b=tmp_path/'old.docx',tmp_path/'out.docx'
    doc.save(a)
    doc.paragraphs[2].text=WRITABLE[1]+' — 新值'
    doc.save(b)
    assert word_guard(b,a,keys)['passed']
    doc.paragraphs[0].add_run(EXAMPLE)
    doc.save(b)
    assert not word_guard(b,a,keys)['clause_unchanged']
    doc.paragraphs[0].text='条款'
    doc.add_paragraph('附录')
    doc.save(b)
    assert not word_guard(b,a,keys)['passed']
