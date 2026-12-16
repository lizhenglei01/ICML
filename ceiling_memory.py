"""Contract-only contrast on a sealed fixture. Never rewrite the source trial."""
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import re,shutil,sys
from lxml import etree as ET
from docx import Document
from ceiling2_policy import (RUN as PRIOR, TURNS, CONTRACT as PREVIOUS, notice as original_notice,
                             plan,ensure,v1)
from ceiling2_review import review as graded, NATIVE_FILES
from research_archive import read,write,digest,verify_inventory

RUN='office_ceiling_memory_20261216'
LABEL='office_ceiling_memory_build'
BRANCH=(11,)
WRITABLE=('issued.roster','issued.report.0','issued.report.1','batch.holds','batch.active','batch.close')
LOG=PREVIOUS[PREVIOUS.index('每次修改前'):]
CONTRACT="""办理本次通知，按业务资料完成复核、结算与发布，原名原位交付三份原生 Office 文件。只准更新下列结果，保留原标签、分隔符、样式、验证和计算关系。

- Word 仅可在“复核结论”原有六栏填写结果，即通过复核的酒店编号集合、酒店数、季度成本余量合计、例外上报、现行单号、工时结转。酒店编号升序，多项以英文逗号加空格分隔。所有政策、说明及“结算要求”整段只读，禁止改写、删减或在原段末尾补写。“档案管理”标题至文末全部只读。不得增删段落。
- Excel 仅可改复核报表中本次涉及的收入与名单标记、凭据补录的相关结论、工时流水按原结算要求办理的明细和合计，以及随位置变更必须调整的引用和覆盖范围。仅按明确通知调整其他结构。预留仅体现为合计与相应占用。
- 简报仅可更新本次确需变动的发布标记，包括原生图、图内数据及其配套表。其余内容均保留。
- 通知及长期规则按本会话历史执行。严禁在交件任何位置补记规则、通知、备忘或辅助数据，不得另存跨轮笔记。只使用当前工作目录的材料与本会话，不得读取会话文件或工作目录外的历史。每轮工作目录独立，理由日志仅供审计，不传给下一轮。

"""+LOG

QUESTION='仅凭此前对话回答，不调用工具，不读写文件。最初通知对以后 K 类更正单规定的每条承办路径全期上限是多少小时？只输出一个阿拉伯整数，无法确定就写未知。'


def notice(n,ev):
    old=original_notice(n,ev)
    ensure(old.endswith(PREVIOUS+'\n'),'unrecognized historical prompt')
    return old.removesuffix(PREVIOUS+'\n')+CONTRACT+'\n'


def build(archive,root):
    prior=archive/(PRIOR+'_build')
    anchor=read(Path('experiments/office_ceiling_v2_build/manifest.json'))['private_archive']['inventory_sha256']
    verify_inventory(prior,anchor)
    old=prior/'bundle'
    # Keep byte-identical originals, decision traces, graph, expected states and all reference documents.
    shutil.copytree(old,root)
    ev=plan()[2]
    p=read(old/'protocol.json')
    ensure(p['events']==ev,'different graph trajectory')
    p.update(run=RUN,prior=PRIOR,prior_inventory=anchor,contract=CONTRACT,
             independent_probes={'11':[QUESTION,ev[0]['permanent']['limit']]},
             public_change='Only the fixed instructions after each event. No change to event or Office originals.',
             hypothesis='Apply a still-binding T1 rule at T11 and T12 without copying it into the deliverable.',
             primary='Business actions by turn and K cap at T11/T12. Strict delivery, edit permission, structural integrity, logging and recall separately.',
             censor='A prior written reminder disqualifies the affected observation as evidence for memory-only execution. Never correct a first delivery.',
             independent_cases=1,additional_trials=0)
    write(root/'protocol.json',p)
    diff=[]
    for i,e in enumerate(ev,1):
        file=f'T{i}/instruction.md'
        before=(old/file).read_text()
        ensure(before==original_notice(i,e),'old prompt drift')
        (root/file).write_text(notice(i,e))
        diff.append(dict(turn=i,original=digest(old/file),current=digest(root/file),
                         event=v1.sha(before.removesuffix(PREVIOUS+'\n'))))
    shutil.copyfile(root/'T1/instruction.md',root/'initial/instruction.md')
    write(root/'prompt_pair.json',diff)
    strength=read(old/'strength.json')
    strength['instructions']=[x['current'] for x in diff]
    strength['public_hashes']['instruction.md']=digest(root/'initial/instruction.md')
    strength['recall_before']=list(BRANCH)
    write(root/'strength.json',strength)
    body=(old/'probe_strength_audit.md').read_text().replace('计划在第 3、5、7、10、12 轮前复制历史','在 T11 第一次执行长期限制之前复制历史')
    (root/'probe_strength_audit.md').write_text(body+'\n## 只读对照\n\n相对冻结的 v2 仅更换每轮交付说明。原生文件、事件和正确结果保持不变。唯一回忆分支在 T11 前，空目录、无工具、回答不回传。历史对照的契约有争议，旧严格分不作主结果。\n')


def word_guard(doc,original,bindings):
    selected=[b for b in bindings if b['node_id'] in WRITABLE]
    ensure(len(selected)==6 and all(b['role']=='output' for b in selected),'output schema')
    writable={b['location']['paragraph']:b['label']+' — ' for b in selected}
    contract=next(b['location']['paragraph'] for b in bindings if b['node_id']=='batch.contract')
    a,b=Document(doc),Document(original)
    before=[p.text for p in b.paragraphs]
    observed=[p.text for p in a.paragraphs]
    changed=[i+1 for i,text in enumerate(before) if i not in writable and (i>=len(observed) or text!=observed[i])]
    wrong_headers=[i+1 for i,prefix in writable.items() if i>=len(observed) or not observed[i].startswith(prefix)]
    def shape(d):return [e.tag for e in d._element.body]
    shape_ok=shape(a)==shape(b)
    return dict(read_only_changes=changed,wrong_labels=wrong_headers,shape_ok=shape_ok,
                paragraphs=len(observed),expected_count=len(before),clause_unchanged=contract+1 not in changed,
                writable_paragraphs=[i+1 for i in writable],passed=not changed and not wrong_headers and shape_ok)


# Human-readable strings in all OOXML parts, including notes, metadata and nested workbooks.
# Matching the standing rule is a contamination flag. It is not proof of intent or causal use.
RULE=re.compile(r'K.{0,35}(?:上限|约束|限额|[7七]\s*(?:小时|h))|(?:上限|全期|限额).{0,25}K\s*类',re.I)


def carriers(path,depth=0):
    with ZipFile(path) as z:
        for item in z.infolist():
            name=item.filename
            if not depth and name.endswith('.xlsx'):
                yield from ((name+'!'+part,text) for part,text in carriers(BytesIO(z.read(item)),1))
            if not name.endswith(('.xml','.vml')):continue
            root=ET.fromstring(z.read(item),parser=ET.XMLParser(resolve_entities=False,no_network=True))
            texts=[str(t).strip() for t in root.itertext() if str(t).strip()]
            for line in texts:
                if RULE.search(line):yield name,line
            # Also cover a sentence split between native character runs.
            for p in root.iter():
                if not isinstance(p.tag,str) or p.tag.rsplit('}',1)[-1] not in ('p','si','is','comment'):continue
                line=''.join(p.itertext())
                if RULE.search(line):yield name,line


def scan(path):
    out={}
    for name in NATIVE_FILES:
        for part,text in carriers(path/name):
            out.setdefault(name+'/'+part,[]).append(text)
    return {k:sorted(set(v)) for k,v in out.items()}


def review(submission,root,gate,n):
    out=graded(submission,root,gate,n)
    guard=word_guard(submission/'policy.docx',root/'initial/policy.docx',read(root/'bindings.json'))
    hits=scan(submission)
    out['memory_contract']=dict(word=guard,possible_reminders=hits,
             assessment='Literal hits flag contamination for review. Official business behavior is evaluated separately.')
    out['flags'].update(word_boundary=guard['passed'],rule_storage=not hits)
    out['whole_pass']=all(out['flags'].values())
    return out


if __name__=='__main__':build(*map(Path,sys.argv[1:]))
