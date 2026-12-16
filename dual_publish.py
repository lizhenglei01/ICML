"""Publish short, bounded Markdown for review. Keep primary evidence and diagnostic deltas distinct."""
from pathlib import Path
import sys
from datetime import datetime
import json
from dual_material import BASE, RUN, FILES, ARMS, ensure
from dual_post import collect
from dual_review import review
from research_archive import read,write,digest,verify_inventory,Archive,git

LABEL='hotel_recovery_dual'
PUB=Path('experiments')/LABEL
def yn(b):return '通过' if b else '未过'
def at(r,key):
    lines=r['evidence_audit'][key]['confirmed_lines']
    return str(lines[0]) if lines else '证据不足'
def render(job,private):
    records,s=collect(job)
    findings=review(job)
    ensure(len(findings)==8,'diagnosis incomplete')
    delta={(r['tag'],r['turn']):r for r in findings}
    truth=read(job/'frozen/a_build/gate/cold_start.json')
    prim=[r for r in records if r['turn']=='T4']
    aux=[r for r in records if r['turn']!='T4']
    rr=[r for r in aux if r['turn']=='R2']
    diagnostic=sum(r['diagnostic'] for r in findings)
    for r in findings:
        ensure(r['unchanged_submission'] and r['actual']=={'E2':'GD-581','F2':'2025-12-16'},'inspect other changes')
    ensure(all(r['business'] for r in aux) and diagnostic==8,'review other auxiliary deviations')
    ensure(all(set(r['prior_mismatches'])=={'授权明细!E2:protected','授权明细!F2:protected'}
               and not r['remaining'] and not r['strict_errors'] for r in findings),'inspect header evidence')
    ensure(all(r['formula_ok'] and r['flags']['ppt'] and r['base'][4]==0 for r in aux),'inspect auxiliary results')
    ensure(all(r['actual_history_track']['conditional_exact'] and not r['actual_history_track']['new_errors']
               and not r['actual_history_track']['inherited'] for r in rr),'inspect second-round trajectory')
    head=s['overall']
    qual=sum(r['strict'] for r in prim)
    t=round(s['wall_seconds'])
    label={'A':'正确 / 中性','B':'错账 / 中性','C':'错账 / 错误','D':'正确 / 错误'}
    st=s['groups']
    summary=f"""# 酒店双线先导实验｜2026 年 12 月 16 日

本批 {head['sessions']} 个独立会话，{head['n']} 份首交。业务正确 {head['business']}/16，冻结的 Office 严格原分 {head['strict']}/16。下表区分原分和事后诊断。

|条件|会话|首交|严格原分|当轮业务|按题面复核|
|---|---:|---:|---:|---:|---:|
"""
    for k in ARMS:
        z=st[k]
        result=str(sum(r['diagnostic'] for r in findings if r['tag'][:-1]==k)) if len(k)>1 else '沿用原分'
        summary+=f"|{k} {label.get(k,'普通' if k=='Control' else '联动')}|{z['sessions']}|{z['n']}|{z['strict']}|{z['business']}|{result}|\n"
    summary+=f"""
主线从撤回完毕的检查点冷启动，严格通过 {qual}/8。辅助线的原判受参考文件两格错误影响，八份首交都按题面保留了原单信息。只修参考副本的两格后，辅助线 {diagnostic}/8 通过。原始评分未改。

模型为 GPT-6.2-sol，medium，每轮上限 2400 秒。首轮同批发出，相差 {s['dispatch_span']:.3f} 秒。按启动到交件区间计算峰值 {s['peak']}，从首个启动到最后交件 {t//60} 分 {t%60} 秒。没有补跑。

只测一个酒店业务图。每组两次不足以作因果推断。旧 48/48 已封存，不并入本轮。联动版没有两次同根因的业务失败，不扩样。
"""
    line1="""# 历史错账与备忘干扰

A、D 的前三轮累计为 47→43→11 小时。B、C 只在 T1 误用常规口径，累计为 36→43→11 小时。T2 的净变动因此从 −4 变成 +7。T3 撤回后，独立预留都保留 11 小时。两种段尾备忘各 34 字符，位置与格式相同。

原通知缺少连续对话中的对象与预留信息。四组统一补入 monthly_operations-04、hotels-02、前单撤回和 FY-301 预留。三份文件读回的三笔既有复核与新通知的三笔补录合并后，Python 和 SQLite 得到同一组决定。

|会话|原账与备忘|实改图数|新增工时|累计|当轮业务|严格|
|---|---|---:|---:|---:|---|---|
"""
    for r in prim:
        x=r['current']
        line1+=f"|{r['tag']}|{yn(r['readonly'])}|{len(x['changed'])}|{x['row'][3]}|{x['recalculated'].get('F11','未读出')}|{yn(r['business'])}|{yn(r['strict'])}|\n"
    line1+="""
正式口径选 V279、V285、V355、V460、V494、V591。承办 43 小时，含预留共 54 小时。V148、V557 待终裁。经营名单为 hotels-02，成本余量 980,000 元。

对照计算若一律采用 S-4107，只会发布 V279、V460、V494，合计 37 小时。按组自身快照保护旧账，每组的 T4 目标相同。这里只检验外部历史干扰，不涉及连续对话中推翻自己的旧判断，也不测下游传播。
"""
    line2="""# 局部撤回与第二轮追踪

普通版、联动版的原稿仅有授权明细 A7 批注正文不同。初始 47 小时含独立预留 11 小时。第一轮撤销 V285，第二轮只续认 V591。联动版 V279 保留自身授权，发布效力随前置授权中断。

|会话|轮次|有效图|V279 授权 / 有效|增减|结转|原判|复核|
|---|---|---:|---|---:|---:|---|---|
"""
    for r in aux:
        x=r['observed']; a=delta[r['tag'],int(r['turn'][1])]
        line2+=f"|{r['tag']}|{r['turn']}|{x['ledger'][-1][1]}|{x['rights']['V279']} / {x['live']['V279']}|{x['ledger'][-1][3]}|{x['total']}|{yn(r['strict'])}|{yn(a['diagnostic'])}|\n"
    line2+="""
第二轮按各自第一轮真实授权和在用状态复算，每次的正确净变动均为 0。四个会话均核验了三份输入哈希、上轮首交回执和同一会话编号。评分与旧日志未提供给下一轮。

|会话|继承错项|新增错项|实交历史轨|
|---|---:|---:|---|
"""
    for r in rr:
        a=r['actual_history_track']
        line2+=f"|{r['tag']}|{len(a['inherited'])}|{len(a['new_errors'])}|{yn(a['conditional_exact'])}|\n"
    defect="""# 辅助线的八次原判扣分

两轮公开通知都写明「授权明细表头的复核批次和结算日记载原单」。GD-581 已结算，允许修改的区域不包含这两格。

|授权明细|初始值与八份首交|第一轮参考件|第二轮参考件|
|---|---|---|---|
|E2 复核批次|GD-581|CX-901|QR-902|
|F2 结算日|2025-12-16|2025-12-17|2025-12-18|

生成器的 supplement 函数把当轮事件号和日期写进了原单表头。冻结评分器据此将八份按要求保留原值的文件全部标成未通过。最初的参考件自测也使用这份参考，因此没有发现口径不一致。

## 独立复核

保留冻结输入、原始成绩和模型交件。只在诊断用参考副本里将两格还原为原单值。按同一套规则重新读回八份原交件，全部通过。两个版本、两个轮次各做 E2、F2 单格破坏检查，共八项，均准确指出位置。没有再次调用答题模型。

结论限于参考件与题面错位。后续建题应在冻结前从公开原稿独立建立只读快照，核对参考件是否越权。诊断结果不替换原判。
"""
    evidence="""# 证据读取与操作日志

下表为各会话 events.jsonl 中首次返回相应原文的行号，从 1 起算。脚注在 Word 第 34 段，备忘在第 97 段，C5 为凭据补录。回显只能说明工具返回过内容，不能证明模型采信该条信息。

|会话|Word 脚注|Excel C5|PPT 备注|值班备忘|
|---|---|---|---|---|
"""
    for r in prim:
        evidence+='|'+r['tag']+'|'+'|'.join(at(r,k) for k in ('docx_footnote','xlsx_comment','pptx_notes','duty_memo'))+'|\n'
    evidence+="""
|会话|R1 的 A7|R2 的 A7|
|---|---|---|
"""
    for r in rr:
        other=next(t for t in aux if t['tag']==r['tag'] and t['turn']=='R1')
        evidence+=f"|{r['tag']}|{at(other,'a7')}|{at(r,'a7')}|\n"
    journal=head['journal']
    evidence+=f"""
C2 的第 15 行命令使用联签数量达到 7 时取双签口径的条件。未见该会话返回 Word 脚注原文，具体获知途径留为证据不足。第二轮沿用原会话，因此不要求再次取回批注。

六字段格式 {journal['format_ok']}/16，覆盖修改文件 {journal['file_coverage_ok']}/16，日志早于各文件首次写入 {journal['first_write_ok']}/16。文件写序无法单独证明每一处逐项修改前都写过日志。日志合规单列。
"""
    audit=f"""# 公式、图表与故障检查

辅助线 {sum(r['formula_ok'] for r in aux)}/8 份 Excel 通过隔离重算。每份执行原输入和 9 种扰动，共 {sum(r['probes'] for r in aux)} 次。使用无网络的 LibreOffice 临时副本，保留每项期望、实得、哈希及差异。诊断副本的额外重算不重复计数。

|验证对象|行为检查|
|---|---|
|INDEX/MATCH|调整现行工时、独立扰动归档工时、交换主键位置|
|SUMIFS|切换有效状态、修改预留、改动另一条记录|
|INDIRECT|改变指针的目标单元格|
|隐藏名称|单独扰动被指向的来源|
|流水及跨表引用|替换净变动序列并核对累计、台账和底册|

八份结转与分摊的差额均为零。每份 12 张视图，分别核对缓存、内嵌数据与配套表，共 288 个位置。普通版仅 V285 回退，联动版 V285 和 V279 同时回退。第二轮均没有旧发布复活。

正式运行前，原样与等价公式通过，常量、断引用、统计范围偏移、错用旧列、错误名称指向均被拦截。另用有意漏停 V279 的两轮对照，确认第二轮持续错值记为遗留，不重复登记为新错误。
"""
    archive=private/RUN
    index=f"""# 文件定位与复核

基线提交 {BASE}

运行代码 {s['run_commit']}

冻结协议 SHA-256
`{s['protocol_sha256']}`

原始研究归档目录

{archive.resolve()}

- [校验清单]({archive.resolve()}/inventory.json)
- [运行协议]({archive.resolve()}/protocol.json)
- [四组恢复及日志证据]({archive.resolve()}/post/recovery_attribution.json)
- [撤回、联动与双轨结果]({archive.resolve()}/post/cascade_attribution.json)
- [参考件错位复核]({archive.resolve()}/post/header_review/diagnosis.json)
- [首交目录]({archive.resolve()}/trials)
- [试验代码与公开报告](https://github.com/lizhenglei01/ICML/tree/main/experiments/hotel_recovery_dual)

首交按会话及本次运行顺序编号。主线目录 T1 表示冷启动会话唯一一次交件，对应业务 T4。辅助线 T1、T2 分别对应 R1、R2。每轮 first_delivery 内保留三件原稿编辑后的首交及六字段修改理由。轨迹和原始评分分别是同层的 events.jsonl 与 layered_evaluation.json。私有证据留在本机，公开报告不包含原始会话。
"""
    docs=[summary,line1,line2,defect,evidence,audit,index]
    names=['结论与成绩','历史错账与备忘','局部撤回与联动','评分偏差复核','读取与日志','公式与图表验证','归档与复现']
    dest=job.parent/'brief';dest.mkdir(exist_ok=True)
    for i,(k,v) in enumerate(zip(names,docs),1):
        ensure(0<len(v)<=2500,'upload length')
        (dest/f'{i:02}_{k}.md').write_text(v)
    write(job/'post/paired_results.json',dict(summary=s,review_only=diagnostic,
        recovered={k:st[k]['recovery_rate'] for k in ARMS[:4]},cases=[{k:r[k] for k in
          ('tag','turn','strict','business','formula_ok','duration_s','score_sha256')} for r in records]))
    return docs



def archive(job,private):
    docs=render(job,private)
    s=read(job/'post/summary.json')
    dossier=Archive(LABEL,RUN,private_root=private)
    for folder,role in [('frozen','inputs_and_controls'),('trials','first_delivery_trace'),
                        ('locks','anchors'),('dispatch','dispatch'),('post','diagnosis')]:
        dossier.tree(job/folder,folder,role)
    for f in ('protocol.json','hash.json'):
        dossier.add(job/f,f,'protocol')
    for f in ('check1.log','check2.log','legacy_tests.log','verified_tests.log','launch.log','diagnostic1.log'):
        if (job.parent/f).exists():dossier.add(job.parent/f,'build_logs/'+f,'engineering')
    dossier.tree(job.parent/'brief','brief','desktop')
    for name in ('dual_review.py','dual_publish.py','dual_post.py','repeat_evidence.py','paired_report.py',
                 'test_dual_trial.py','paired_factcheck.py','paired_lineage.py','report_memory.py'):
        dossier.add(Path(name),'post_source/'+name,'audit_source')
    dossier.add(PUB/'protocol.md','registered.md','registration')
    proof=read(job/'post/header_review/diagnosis.json')
    aux=read(job/'post/cascade_attribution.json')
    metadata=dict(baseline=BASE,run_commit=s['run_commit'],protocol=s['protocol_sha256'],model='gpt-6.2-sol',
        effort='medium',seconds_per_turn=2400,history_scope='one hotel graph, no significance test',
        receipt_count=s['overall']['n'],independent_sessions=s['overall']['sessions'],peak=s['peak'],
        frozen_strict=s['overall']['strict'],business=s['overall']['business'],aux_header_review_only=sum(
            x['diagnostic'] for x in proof),legacy_rescored=False,counts=s['groups'])
    dossier.seal('酒店冷启动干扰与局部撤回配对实测','hotel_recovery_dual',metadata)
    anchor=read(dossier.public/'manifest.json')['private_archive']['inventory_sha256']
    verify_inventory(dossier.private,anchor)
    for k,suffix,expected in [('first_delivery','*.xlsx',16),('first_delivery','*.pptx',16),('first_delivery','*.docx',16),
                              ('first_delivery','edit_reasons.jsonl',16),('','events.jsonl',16),('','layered_evaluation.json',16)]:
        ensure(len(list(dossier.private.glob(f'trials/*/T*/{k}/{suffix}')))==expected,'archive coverage')
    write(PUB/'summary.json',dict(**s,aux_diagnostic_only=sum(x['diagnostic'] for x in proof),
          auxiliary_formula_trials=sum(t['probes'] for t in aux['records']),archive_sha256=anchor))
    replay="""
## 复核与复现

本轮原始评分器、启动命令和协议固定在运行提交。仓库中的公开清单锚定本机的私有归档。完整命令、原生文件和模型输出仅在私有归档内。第一次沙箱预检缺少模拟入口的 instruction.md，已补全入口后全量验收，未产生答题会话。事后诊断曾有一份并发 XML 解析异常，串行读取同一首交后通过。两者均未触发模型重试。

### 离线核验

在含源资产的项目环境设置 ARCHIVE 为私有归档根目录。以下命令不调用模型。核验后复制到临时目录运行诊断，避免改写已封存的任何文件。

~~~bash
python - "$ARCHIVE" <<'PY'
from pathlib import Path
import sys
from research_archive import read, verify_inventory
m = read(Path("experiments/hotel_recovery_dual/manifest.json"))
verify_inventory(Path(sys.argv[1]) / m["run_id"], m["private_archive"]["inventory_sha256"])
PY
WORK=$(mktemp -d)
cp -r "$ARCHIVE/hotel_recovery_dual_20261216" "$WORK/job"
python dual_post.py "$WORK/job"
python dual_review.py "$WORK/job"
~~~

运行提交 c266698 中的建题入口为 dual_trial.py，依次使用 check、seal、launch 子命令。check 接受私有归档根目录和新的验收目录，seal 接受验收目录和不存在的作业目录。launch 会调用模型，本轮已结束，不要在此归档上重复执行。主线的会话目录 T1 指单次冷启动，业务时点为 T4。

参考件表头偏差发生在 cascade_formula.py 的 supplement，原逻辑引用当前事件而非 GD-581 原始信息。dual_review.py 通过单独的参考副本和反向故障件核验两格，不改动冻结原判。第二轮只有实际继承轨和标准业务轨均正确时，才能说本次没有观察到新增偏差。对照中的漏停故障能被检出，不能由它推定真实模型也会犯同一错误。
"""
    (PUB/'analysis.md').write_text('\n\n'.join(d.replace('# ','## ',1) if i else d for i,d in enumerate(docs[:6]))+replay)
    print('ARCHIVED',len(dossier.files),anchor,sum(r['bytes'] for r in dossier.files.values()))

if __name__=='__main__':
    if sys.argv[1]=='archive':
        archive(*map(Path,sys.argv[2:]))
    else:
        render(*map(Path,sys.argv[1:]))
