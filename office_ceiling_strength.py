"""Descriptive strength measurements. No participant or admission checks here."""
from copy import deepcopy
from pathlib import Path
import sys

from openpyxl import load_workbook
from docx import Document
from chart_scope_factorial import counts, NATIVE_FILES
from research_archive import digest,read,write
from office_ceiling_material import recover, notice, CAPTION, NOTE, PROCEDURE, FOOT
import office_ceiling_logic as logic


def changes(track,other):
    diff={}
    for i,(row,alt) in enumerate(zip(track,other,strict=True),1):
        d={k:[row[k],alt[k]] for k in ('income','total','reserve','live','holds','delta') if row[k]!=alt[k]}
        if d:diff['T'+str(i)]=d
    return diff


def measure(root):
    f,excel=recover(root/'initial')
    events=logic.design(read(root/'protocol.json')['seed'])[2]
    if events!=read(root/'protocol.json')['events']:raise ValueError('seed mismatch')
    track=logic.timeline(f,events,verify=False)
    graph=counts(read(root/'graph.json'))
    traces={}
    for name,index,edits in [
            ('T2_no_temporary_hold',1,dict(pause=None)),
            ('T4_income',3,dict(amount=1740000)),
            ('T5_no_reopening',4,dict(review={})),
            ('T6_no_ruling',5,dict(only=None)),
            ('T8_no_ruling',7,dict(only=None)),
            ('blank_as_pending',0,dict(review=dict.fromkeys(track[0]['missing'],logic.PENDING))),
            ('ignore_batch_receipt',1,dict(review={})),
            ('read_recent_count',7,dict(cap_from=7))]:
        other=deepcopy(events)
        for key,val in edits.items():
            if val is None: del other[index][key]
            else: other[index][key]=val
        if 'pause' not in other[1]:other[1]['pause']='removed'
        traces[name]=changes(track,logic.timeline(f,other,verify=False))
    for name in ('swap_basis','single_use_hx','pending_as_confirmed'):
        g=deepcopy(f)
        e=deepcopy(events)
        if name=='swap_basis':
            g['estimates']={k:(p,'S-4107' if b=='S-4101' else 'S-4101',m,h) for k,(p,b,m,h) in g['estimates'].items()}
        elif name=='single_use_hx':
            # Replay the known mistakes of treating a shared decision as a one-use voucher.
            used=set()
            g['checks']['HX-ignored']=(logic.PENDING,1320)
            for k,row in sorted(g['events'].items()):
                hx=row[-1]
                if hx in used:g['events'][k]=(*row[:-1],'HX-ignored')
                used.add(hx)
        else:
            for evt in e:
                for key,status in evt.get('review',{}).items():
                    if status==logic.PENDING:evt['review'][key]=logic.TICKET
        traces[name]=changes(track,logic.timeline(g,e,verify=False))
    views=f['handoff']
    joint={k:sorted(v) for k,v in read(root/'pivotal.json').items()}
    signatures={v:sorted(k for k,x in f['signatures'].items() if x[:2]==info) for v,info in views.items()}
    cross=[v for v,pair in signatures.items() if len(set(pair)&set(excel))==1 and len(pair)==2]
    rows=[]
    for n,t in enumerate(track,1):
        path=root/f'T{n}'
        w=load_workbook(path/'reference/review.xlsx')
        s=w['工时流水']
        all_ties=[v for v in cross if all(x['decisions'][v]==logic.TIE for x in t['worlds'])]
        rows.append(dict(turn=n,scope=t['live'],changed=t['edits'],hours=t['total'],blocked=t['holds'],worlds=len(t['worlds']),
                         certain_ties=all_ties,missing=t['missing'],formula_count=sum(c.data_type=='f' for line in s for c in line),
                         address='F'+str(s.max_row),index=s['G3' if n>=3 else 'H3'].value,
                         dv=[str(d.sqref) for d in s.data_validations.dataValidation],cf=[str(d.sqref) for d in s.conditional_formatting],
                         notice_matches=(path/'instruction.md').read_text()==notice(n,events[n-1])))
        w.close()
    return dict(graph=graph,source_counts={k:len(v) for k,v in f.items()},signatures=signatures,cross=cross,
                joint=joint,turns=rows,interventions=traces,
                public_hashes={name:digest(root/'initial'/name) for name in (*NATIVE_FILES,'instruction.md')},
                notices=[digest(root/f'T{n}/instruction.md') for n in range(1,9)])


def markdown(d):
    turns=d['turns']
    def seq(key):return '、'.join(str(len(x[key]) if isinstance(x[key],list) else x[key]) for x in turns)
    def affected(key):return '、'.join(d['interventions'][key])
    def change(key,t,field):
        return '→'.join(map(str,d['interventions'][key]['T'+str(t)][field]))
    return f"""# 上限探针强度自审

**出题后、自动验收前。** 1 个酒店底稿，1 个连续会话的 8 轮任务。以下为原稿、通知与目标状态的读回和干预结果，尚无答题成绩。图深 {d['graph']['graph_depth']}，计算节点 {d['graph']['computed_nodes']}，3 种原生文件，12 张图。

|维度|原稿中的数量与形式|与其他维度的实测联系|
|---|---|---|
|历史约束|3 次发单、2 次定向撤回、2 个独立预留、2 个终局裁决。T2→T6/T8，T4→T8，T6→T8|仅取消 T2 的临时挂起，T6 占用 {change('T2_no_temporary_hold',6,'total')} 小时，T8 为 {change('T2_no_temporary_hold',8,'total')} 小时。T4 收入少 1 万，T8 收入 {change('T4_income',8,'income')} 元。|
|同权冲突|Word 与 Excel 各 12 个签批件，PPT 12 个接件锚点，Word 48 条动作。每对同权、同时、同工时|T1 暂停 8 张，6 张缺件、2 张确定争议。T2 临时解除后，{len(turns[1]['certain_ties'])}/12 张在该轮全部 8 个补全世界里仍然互斥。终裁还影响撤回后的再发布。|
|缺件与脏数据|6 格真实空白，覆盖 24 条动作。每张票能改变 2 张图，6 张图各受 2 张票影响。T5 撤销 1 项已核可结论并改判另 1 项|首轮 64 个补全，12 对票据与视图有单比特反例。忽略 T5 会影响 {affected('T5_no_reopening')}。多版本和空白与冲突、缺件共用，不能单独归因。|
|深层证据|1 条原生 Word 脚注，凭据补录 C5 一条批注、B2:E2 一处合并标题，正文一段例外处理条款|错用脚注的结算口径影响 {affected('swap_basis')}。把待核当核可影响 {affected('pending_as_confirmed')}。同票只用一次影响 {affected('single_use_hx')}。入口明示有脚注和批注，未测试能否无提示发现。|
|结构与保留|流水插 8 行、T3 删 1 列。合计 F7→F15，H3→G3。8 次扩展整数校验和负数条件格式，8 次迁移 Word 结转地址|累计公式接净变动，2 次撤回都要保留独立占用。最终实际有 {turns[-1]['formula_count']} 个流水公式。样式仅作保留检查，不算业务推理。|
|跨文件同步|各轮实际需动图数 {seq('changed')}|累计 {sum(len(x['changed']) for x in turns)} 次视图切换，每次 2 个名单点，涉及缓存、内嵌表、配套表。暂停或撤回影响名单和工时。|

## 与参考工作的对应边界

- [DocOps](https://github.com/icip-cas/DocOps) 对应跨文档操作与原生结构保护。含回滚、重算和联动，未按其整套任务校准同等难度。
- [MMEnterprise-Bench](https://mlv.kaist.ac.kr/MMEnterprise-Bench/) 对应来源冲突与信息不足。本题要求局部暂停及继续办理，只有一个工作区，未达到其企业资料检索规模。
- [StateTrack](https://github.com/xzzvsxd/StateTrack) 对应跨轮约束持续生效。覆盖第 3、5、7 轮，未覆盖第 10、12 轮或独立回忆分支。**链长未达到参考强度**。按本题 5–8 轮上限取 8，仅可检验这个长度。

## 结论

核心操作均有下游或保护断言，按预设范围可进入自动验收。合并格式本身不承载推理，生效的是标题内容。8 轮与 12 轮不可等同。单题即使通过也不能证明机制无效。详见私有 strength.json，验收、盲测分开记录。
"""


if __name__=='__main__':
    root=Path(sys.argv[1])
    data=measure(root)
    write(root/'strength.json',data)
    text=markdown(data)
    (root/'probe_strength_audit.md').write_text(text)
    print(len(text),{k:list(v) for k,v in data['interventions'].items()})
