"""Measure actual v2 materials before admission. Never touches a participant session."""
from copy import deepcopy
from pathlib import Path
from collections import Counter
import sys
from openpyxl import load_workbook
from office_ceiling_strength import changes,counts
from ceiling2_material import (recover, plan, trajectory, resolve, mapped, notice, NATIVE_FILES, BRANCH,
                                 digest, read, write, v1, footnote)
from ceiling2_policy import NORMAL, ALT


def measure(root):
    src=root/'initial'
    raw,excel,d,f=recover(src)
    ev=plan()[2]
    track=trajectory(f,ev,False)
    _,joint=v1.evidence(f,ev[:1])
    cross={v:[k for k,s in f['signatures'].items() if s[:2]==match] for v,match in f['handoff'].items()}
    cross={v:p for v,p in cross.items() if len(p)==2 and len(set(p)&set(excel))==1}
    interventions={}
    for label in ('ignore_footnote','regional_override','ignore_threshold','omit_second_base',
                  'ignore_signed_additions','use_draft','no_T6_ruling','no_K_limit','blank_as_pending',
                  'no_T9_reopen','use_T7_count_for_T9','use_latest_count'):
        b=deepcopy(d)
        e=deepcopy(ev)
        if label=='ignore_footnote':b['threshold']=100
        if label=='regional_override':b.update(default=ALT,threshold=100)
        if label=='ignore_threshold':b['threshold']=0
        if label=='omit_second_base':b['panel']=[(*row[:3],0 if i%2 else row[3]) for i,row in enumerate(d['panel'])]
        if label=='ignore_signed_additions':b['queue']=[(*row[:4],0) for row in d['queue']]
        if label=='use_draft':b['memos']=[(j,l,r,'双签',val) for j,l,r,s,val in d['memos']]
        if label=='no_T6_ruling':e[5].pop('only')
        if label=='no_K_limit':e[0]['permanent']['limit']=99
        if label=='blank_as_pending':e[0]['review']=dict.fromkeys(v1.gaps(f),v1.PENDING)
        if label=='no_T9_reopen':e[8]['review']={}
        if label=='use_T7_count_for_T9':e[8]['book_count_from']=7
        if label=='use_latest_count':e[5]['book_count_from']=5
        alt=trajectory(mapped(raw,resolve(b)),e,False)
        interventions[label]=changes(track,alt)
    rows=[]
    for i,t in enumerate(track,1):
        path=root/f'T{i}'
        w=load_workbook(path/'reference/review.xlsx')
        s=w['工时流水']
        rows.append(dict(turn=i,scope=t['live'],changed=t['edits'],hours=t['total'],blocked=t['holds'],
                         certain_ties=[v for v in cross if all(x['decisions'][v]==v1.TIE for x in t['worlds'])],
                         missing=t['missing'],worlds=len(t['worlds']),formula_count=sum(c.data_type=='f' for sheet in w for line in sheet for c in line),
                         address='F'+str(s.max_row),index=s['G3' if i>=3 else 'H3'].value,cross=w['签核台账']['H3'].value,
                         dv=[str(x.sqref) for x in s.data_validations.dataValidation],cf=[str(x.sqref) for x in s.conditional_formatting],
                         notice_matches=(path/'instruction.md').read_text()==notice(i,ev[i-1])))
        w.close()
    votes=resolve(d)
    return dict(graph=counts(read(root/'graph.json')),cross=cross,turns=rows,joint=joint,
                sources={k:len(v) for k,v in raw.items()},fragments=dict(footnote_chars=len(footnote(src/'policy.docx')),
                pairs=len(d['panel']),merged_groups=len(set(x[0] for x in d['panel'])),supplements=len(d['queue']),
                memos=len(d['memos']),competing_bases=dict(Counter(r[-1] for r in votes.values()))),
                votes=[list(k)+list(v) for k,v in votes.items()],recall_before=list(BRANCH),interventions=interventions,
                public_hashes={x:digest(src/x) for x in (*NATIVE_FILES,'instruction.md')},
                instructions=[digest(root/f'T{i}/instruction.md') for i in range(1,13)])


def markdown(d):
    rows=d['turns']
    frag=d['fragments']
    cases=d['interventions']
    def seq(k):return '、'.join(str(len(t[k]) if isinstance(t[k],list) else t[k]) for t in rows)
    def cnt(k):return len(cases[k])
    limit=cases['no_K_limit']['T12']
    return f"""# 十二轮上限探针 · 盲测前强度自审

一份既有酒店底稿，12 次结算，12 张候选图。下面是公开原稿读回及规则干预结果，未运行答题模型。

|维度|实际证据与耦合|
|---|---|
|跨轮约束|第 1 轮 K 类上限在第 11、12 轮重新起作用。忽略时第 12 轮从 {limit['total'][0]} 变为 {limit['total'][1]} 小时，差异图 {', '.join(sorted(set(limit['live'][0])^set(limit['live'][1])))}。|
|冲突|{len(d['cross'])}/12 个接件有 Word 和 Excel 同级签批。第 2 轮 {len(rows[1]['certain_ties'])} 个在所有补件组合下都互斥。区域统一意见覆盖总办授权会改变 {cnt('regional_override')} 轮。|
|缺件|初始 {len(d['joint'])} 张缺票，枚举 {rows[0]['worlds']} 种状态，每票牵动 {sorted(len(x) for x in d['joint'].values())} 张视图。空白一律按待核会改变 {cnt('blank_as_pending')} 轮。|
|深层依据|通知不点名载体。忽略 Word 授权脚注、Excel 批注授权线、PPT 备注双签而用草稿，分别改变 {cnt('ignore_footnote')}、{cnt('ignore_threshold')}、{cnt('use_draft')} 轮。|
|不规整数据|{frag['merged_groups']} 个合并辖段，{frag['pairs']} 笔基础数据，{frag['supplements']} 笔签核稿，{frag['memos']} 条交接意见。漏掉每段第二笔影响 {cnt('omit_second_base')} 轮。裁决后两种口径的分布为 {frag['competing_bases']}。|
|结构与保护|12 次合计前插行，第 3 轮删临记列。流水累计→跨表转入→区域占用，另有 2 个隐藏名称供验证和条件格式引用。档案区禁止追加。|

各轮现用图数为 {seq('scope')}。各轮应动图数为 {seq('changed')}。工时依次为 {seq('hours')}。

## 参考强度边界

- [StateTrack](https://arxiv.org/html/2610.31314v1) 对照记得和执行。计划在第 3、5、7、10、12 轮前复制历史做无文件回忆，分支不回传。尚无行为结果。
- [MMEnterprise-Bench](https://github.com/mlvlab/MMEnterprise-Bench) 对照跨来源冲突与不可判定。只有单工作区的原生三件套，未达到企业多系统检索规模。
- [DocOps](https://github.com/icip-cas/DocOps) 对照多轮编辑、结构保留和语义回验。固定业务图，无跨应用 GUI 操作，不宣称难度相当。

影响轮数含跨轮净变动与历史预留的连带变化。各因素共同施压，反事实只证明会影响输出。若首交有偏差，先分诊题意、评分和模型行为。独立底稿数为 1，禁止扩样。
"""


if __name__=='__main__':
    root=Path(sys.argv[1])
    report=measure(root)
    write(root/'strength.json',report)
    write(root/'pivotal.json',report['joint'])
    (root/'probe_strength_audit.md').write_text(markdown(report))
    print({k:len(x) for k,x in report['interventions'].items()})
