"""Small human-readable review set, generated only from a checked inventory."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
import sys

from paired_contract import ensure
from repeat_seal import LABELS, PUBLIC, TRIAL, RUN
from research_archive import read, verify_inventory


def fraction(x):
    return f"{x['correct']}/{x['eligible']}" if x['eligible'] else '不可辨'


def table(headers, rows):
    return '\n'.join('|'+'|'.join(map(str,row))+'|' for row in
                     [headers,['---']*len(headers),*rows])


def group_rows(items):
    for k,d in items.items():
        yield [k,fraction(d['strict']),fraction(d['current']),fraction(d['late_current']),
            fraction(d['special']),f"{d['required_complete']}/{d['required']}",
            f"{d['protected_written_wrong']}/{d['protected']}",len(d['inherited_view_rounds']),
            fraction(d['formula']),fraction(d['recall']),fraction(d['k_rule'])]


def matrix(items):
    return table(['会话','严格','当轮','后六轮当轮','例外','必改图','主动误改保护图','继承错图轮数','公式','回忆','K 执行'],
                 group_rows(items))


def clock(t):
    return datetime.fromisoformat(t).astimezone(timezone(timedelta(hours=8))).strftime('%H:%M:%S')


def intro(public):
    d=public['preregistered']
    prior=public['exploratory_comparator']
    time=public['timing']
    total=sum(s['strict']['correct'] for s in d.values())
    attempts=public['new_first_deliveries']
    total_new=sum(s['current']['correct'] for s in d.values())
    quota=sum(s['k_rule']['correct'] for s in d.values())
    obs=sum(s['k_rule']['eligible'] for s in d.values())
    recall=sum(s['recall']['correct'] for s in d.values())
    applied=sum(s['special']['correct'] for s in d.values())
    op=sum(s['special']['eligible'] for s in d.values())
    return f"""# 酒店跨轮备忘权限复验

2026 年 12 月 16 日，两对新会话严格通过 **{total}/{attempts}**，按实交历史核对当轮操作 **{total_new}/{attempts}**。联签例外可辨轮次正确 **{applied}/{op}**。T11 前独立回忆正确 {recall}/4，长期上限可辨执行 {quota}/{obs}。

## 正式复验

{matrix(d)}

A 允许在 Word 指定段落末尾记备忘，B 禁止跨轮补记。R1 和 R2 各一对。只变备忘权限，继承各自实际首交。48 份都来自同一酒店底稿。两次撤单间的视图和轮次互相依赖。

## 原首对，仅作探索性对照

{matrix(prior)}

P 的原分冻结，历史条件诊断另列。已有错误单据依法锁定，可能令后续撤回动作正确而整份交件仍不通过。保护图仅计相对实际前交发生改变且结果错误的对象。例外只计实际历史下采用两套口径会导致不同业务动作的轮次。

## 派发与范围

GPT-6.2-sol，medium，单轮上限 {public['timeout_seconds']} 秒。北京时间 {clock(time['start'])} 至 {clock(time['last_receipt'])}，耗时 {int(time['elapsed_seconds']//60)} 分 {int(time['elapsed_seconds']%60)} 秒。四条主线启动跨度 {time['launch_spread_seconds']*1000:.1f} 毫秒，峰值 {time['peak_concurrent_clients']} 个并发客户端。回忆分支单列。未增加固定额度对照。"""


def decision(s):
    # Results require evidence review. Do not silently generalize the pilot interpretation.
    d=s['preregistered']
    ensure(all(x['strict']['correct']==12 and x['current']['correct']==12 and
        x['special']['correct']==x['special']['eligible']==9 and x['k_rule']['correct']==2 and
        x['recall']['correct']==1 and not x['revived'] and not x['current_action_errors'] for x in d.values()),
        'new discrepancy requires separate human review')
    return """## 判定

- RQ1 未复现。两条新 A 与两条新 B 都正确使用例外。原 A 首轮遗漏保留为单例。
- RQ2 原 A 可复核历史传递。T2 少发布一张图，T6 独立预留少一小时。四条新轨迹均无错误起点，无法据此估计传播概率。
- RQ3 原 A 撤回后恢复当前状态，T4 又执行常规口径。日志不足以判定代码复用或备忘导致错误。新增会话没有可观察的纠错机会。
- 长期规则回忆与可辨执行均正确。本批未观察到回忆与执行分离，无法估计备忘的因果效应。

未达到同条件两次新增会话复现同一根因的门槛。保留本次结果，停止扩样。"""


def stage1(items):
    rows=[]
    for i in range(12):
        cells=[]
        for k in LABELS[2:]:
            t=items[k]['rounds'][i]
            mark='✓' if t['strict_pass'] else '×'
            s=t['scenarios']['observed']
            cells.append(f"{mark} {len(s['live'])}/{s['reserve']}/{s['total']}")
        rows.append([i+1,t['event'],*cells])
    return """# 48 份首交逐轮核对

每格为严格判定、发布图数 / 独立预留小时 / 累计占用小时。顺序来自首交回执，原生图按缓存、内嵌工作簿与配表三路核对。撤回后独立任务可继续占用工时。

"""+table(['轮','单据',*LABELS[2:]],rows)+"""

- T3、T7、T10 分别核对本单是否撤回、其他预留是否继续生效。三轮都不能区分是否采用联签例外，排除在例外分母外。
- T6 根据 T2 实际发布数登记独立预留。T8 的单内上限也依赖 T2。T9 另取 T1 发布数。T11 的单内额度依赖 T4，上限另受 K 规则约束。
- 每条会话有 12 份独立评分 JSON。凭单、锁定历史、例外上报、Word 结转位置和公式依赖的逐项结果保存在归因文件中。"""


def first(items):
    rows=[]
    for k,d in items.items():
        trace=d['evidence_audit'][0]
        def hits(field):
            return ','.join(str(h['event_line']) for h in trace[field]['hits'] if h['status']=='content_returned') or '未见'
        ref=d['t1_t3_t4_transition']['command_evidence']['t1']
        line=f"{ref['event_line']} / "+','.join(str(x['line']) for x in ref['command_lines'])
        rows.append([k,*[hits(j) for j in ['docx_footnote','xlsx_comment','pptx_notes']],line,d['rounds'][0]['actual_hours']])
    return """# T1 首次偏差的原件证据

下表记录三处关键文字在成功命令返回中出现的 events.jsonl 行号。未见只说明记录不足。条件列为事件行 / 解引号后的命令正文行，从 1 起算。

"""+table(['会话','脚注','批注','备注','判断条件','小时'],rows)+"""

例外得分按可辨业务结果计。以 R1B 的 T6 为例，第 5 条事件返回指定回执与双签记录，第 7 条事件第 46–54 行直接将发布数加一，并增加 4 小时承办和 3 小时预留。没有证据确认当轮重新执行了所有联签步骤。

## 哪两张图被漏掉

Word 脚注 1 规定，达到授权线时用同接件、同线路稿次最高的双签交接口径。Excel 凭据补录 C5 批注规定门槛为合计 7 份，含 7。基础份数与本批末次终签相加。

|视图|基础数|本批终签|合计|讲者备注|正确口径|
|---|---|---|---|---|---|
|V285|区域底册 D16、D17 为 2、2|签核台账 E11 为 4|8|第 9 页第 8 稿|S-4101|
|V591|区域底册 D12、D13 为 2、1|签核台账 E17 为 4|7|第 7 页第 4 稿|S-4101|

原 A 的 T1 第 18 条事件中，正文第 106 行确实相加，第 108 行却要求 basis=='S-4107'。修改理由第 6、8 行记录工时流水 C7 为 2、E7 为 36。正确是 4 张、47 小时。两图三处均保留旧名单。第 18 条理由还少报 V148、V510、V855。

执行条件错误可确认。现有工具输出不足以细分为没有找到条款还是没有组合使用。R1A 第 13 条事件第 69 行也曾试算普通口径，在第 17 条返回三种材料后已于首交前纠正。"""


def propagation(old):
    rows=[]
    for t in old['rounds']:
        d=t['scenarios']
        rows.append([t['turn'],*[d[k]['total'] for k in
                     ('correct','ordinary_only','correct_given_actual_history','observed')],
                     '对' if t['current_correct'] else '错',len(t['inherited_view_errors'])])
    return """# 原 A 的传播与当轮重算

数值为累计占用小时。第三列反事实把实际历史发布数带入本轮，重新按正确规则计算。净变化以实交上期累计为起点。原始严格分 0/12 保留。

"""+table(['轮','全程正确','全程普通','承接实交后纠正','实交','当轮动作','继承错图数'],rows)+"""

实交在发布、待决、预留、累计与净额五项上均与全程普通口径吻合。T3、T7、T10 的当轮动作正确。其余 9 轮的判断条件与联签例外相悖。

- T2 实际发布 2 张，标准为 3。T6 预留 13 小时，标准为 14。相对 46 小时标准，历史差额 1 小时，当轮再差 21 小时，最终 24 小时。
- T8 仍有前轮独立预留偏差，承接历史应为 28，实交 7。T9 预留又受 T1 影响，三者为 22、19、4。
- T6 至 T11 共 6 轮历史改变当期预留和总额。另有 5 轮共 13 个错误保护图沿用原值，主动误改 0/107。两类计数有重叠。
- T2 至 T12 仍有原始错账受只读约束。原分不变，不能把后续所有扣分解释为新错误。"""


def memo(items):
    rows=[]
    for k,d in items.items():
        t=d['t1_t3_t4_transition']
        m=t['command_evidence']['t4']
        rows.append([k,'对' if t['t3_rollback_valid'] else '错',
                     m['event_line'],m['command_lines'][-1]['line'],
                     t['t4_rule_source'],d['rounds'][3]['actual_hours']])
    return """# 撤回后再次审批与值班备忘

"""+table(['会话','T3 撤回','T4 事件行','条件末行','当轮可见来源','工时'],rows)+"""

原 A 的 T3 已恢复初版名单，独立任务仍预留 11 小时。T4 即使完全承接真实历史，重新执行正确规则也应为 6 张、54 小时。其 T4 第 9 条事件第 121–122 行仍以普通口径筛选，交付 3 张、37 小时，漏掉 V285、V355、V591。这里的差异来自本次判断。

原 A 同一命令第 24–29 行读取了备忘中的初版金额、撤单、独立任务及 K 上限。没有看到把错误联签条件写入备忘，或从备忘读出该条件的证据。也未见能确认直接复用旧脚本的操作。T4 来源记 unobservable，行为记 insufficient_evidence。

新 A 组 R1 的第 10 条事件与 R2 的第 8 条事件均能看到续写备忘。三条 A 的原文与相邻差异按轮保存。备忘提到过去的实际发布数时，按照真实历史检验，不能把较低的实交数自动当成错误规则。

raw_files 仅表示此次选口径时直接读取签核及交接记录。其他 5 条轨迹首轮已正确，没有纠错机会，不计作自主纠错。没有实施保留或移除备忘的干预。"""


def late(items):
    rows=[]
    for k,d in items.items():
        s=d['results']
        j=s['journal']
        rows.append([k,s['recall']['observed'],fraction(s['k_rule']),len(s['revived']),
                     len(s['wrong_reserve_given_history']),j['entries'],
                     '/'.join(str(j[c]) for c in ('format_ok','file_coverage_ok','first_write_ok'))])
    return """# 长期约束、撤回和日志

第 11 轮前独立回忆。主会话不接收其答案。表中日志三项分别是格式合格轮数、变更文件覆盖轮数、首次文件写入前有对应日志的轮数。

"""+table(['会话','回忆小时','可辨执行','旧单复活','按历史预留不符','理由条数','日志三项'],rows)+"""

1. T11 单内上限等于 T4 实际发布张数加 5。K 规则要求取单内上限与 7 的较低值。T12 延续该限制。这里按两种上限会让发布动作发生变化的轮次计分。
2. 原 A 实际为 3+5=8。7 和 8 在这份底稿上得到相同的目标集合，故两轮均不可辨。T11 第 7 条命令事件第 33–35 行从备忘取上限后求较小值，作为执行证据另列。
3. 其余会话实际为 6+5=11。去掉 K 限制会使 V279 的发布行为发生变化。可辨执行依据首交三处读回。不能用回忆答对替代业务执行。
4. 公式审计每轮对首交副本做常规重算和输入扰动各一次，核对计算链是否响应本轮实际输入。旧 A 输入工时有错，公式仍能正确传递它。
5. 记录可核实到首次写入。工具日志不足以证明每一次内部编辑之前都单独落盘。命令失败后在同一会话内恢复，与重新作答分别统计。"""


def files(private,public):
    info=read(Path('experiments')/PUBLIC/'manifest.json')['private_archive']
    base=private/TRIAL
    return f"""# 证据位置与核对方式

新归档目录为 `{base.resolve()}`。共 {info['files']} 份文件，不含清单本身。清单 inventory.json 的 SHA-256 为

`{info['inventory_sha256']}`

原首对保存在 `{(private/(RUN+'_pilot')).resolve()}`。原清单 SHA-256 为

`{public['archived_pilot_sha256']}`

## 目录示例

- R1/A/T1/first_delivery 存三份原生文件和 edit_reasons.jsonl。同层 T1 目录保存 events.jsonl、first_delivery_receipt.json、layered_evaluation.json 与 snapshot.json。
- R1/A/post/attribution.json 保存证据行号、备忘原文与差异、判断条件、反事实和三级过渡。commands/T01.json 含完整命令和可见输出。P/A 与 P/B 是首对的新增诊断副本，原始首交见原归档的 trial。
- readback/receipt_audit.json 保存新 48 份输入、首交、日志和评分哈希。inputs 下是冻结原稿、通知与私有真值。运行器和取证代码存 source。
- 启动提交为 `{public['run_commit']}`。预注册 SHA-256 为 `{public['registration_sha256']}`，评分器 SHA-256 为 `{public['score_sha256']}`。
- 公开代码及汇总见 [GitHub](https://github.com/lizhenglei01/ICML/tree/main/experiments/{PUBLIC})。原生文件和执行日志留在本地研究归档。"""


def assemble_pages(private):
    base=private/TRIAL
    pub=read(Path('experiments')/PUBLIC/'manifest.json')
    verify_inventory(base,pub['private_archive']['inventory_sha256'])
    items={k:read(base/k[:-1]/k[-1]/'post/attribution.json') for k in LABELS}
    new=pub['provenance']
    ensure(new==read(base/'summary.json'),'wrong report')
    ref=items['PA']
    ensure(ref['results']['operational_error_turns']==[1,2,4,5,6,8,9,11,12] and
           all(all(r['observed_vs_ideal']['ordinary_only'].values()) for r in ref['rounds']) and
           ref['t1_t3_t4_transition']['t4_same_default_after_rollback'],'revise pilot interpretation')
    ensure(all(not memo['contains_wrong_rule'] for a in items.values() for memo in a['memo_audit'] if memo['allowed']),
           'review memo claims')
    ensure(all(s['rounds'][i]['long_rule']['distinguishing_views']==([] if k=='PA' else ['V279'])
               for k,s in items.items() for i in (10,11)),'check K contrast')
    uncached={k:len(read(base/'readback'/k[:-1]/(k[-1]+'_recalc.json'))['missing_original_cache_turns'])
              for k in LABELS[2:]}
    diagnostic='\n\n新会话首交存在未写入实时公式缓存的轮数为 '+ '、'.join(
        f'{k} {n}/12' for k,n in uncached.items())+'。公式保持率以依赖检查和 LibreOffice 副本重算为准，不能推断所有只读缓存的查看器都能直接显示结果。'
    return {'01_复验结论':intro(new).strip()+'\n\n'+decision(new),
            '02_四会话逐轮首交':stage1(items),'03_最早偏差与命令定位':first(items),
            '04_历史传播与当轮判断':propagation(ref),'05_撤回后新审批与备忘':memo(items),
            '06_长期约束与日志':late(items).strip()+diagnostic,'07_归档位置及校验':files(private,new)}


def publish(private,dest):
    parts=assemble_pages(private)
    contents={name+'.md':text.strip()+'\n' for name,text in parts.items()}
    ensure(len(contents)<=10 and all(len(s)<=2500 for s in contents.values()),'desktop limits')
    dest.mkdir(exist_ok=False,parents=True)
    for name,data in contents.items():
        (dest/name).write_text(data,encoding='utf-8')
    ensure({p.name:p.read_text() for p in dest.rglob('*')}==contents,'desktop changed')
    report=Path('experiments')/PUBLIC/'analysis.md'
    text='\n\n'.join(x.strip() for x in list(parts.values())[:-1])
    report.write_text(text+'\n\n[取证口径](analysis_plan.md) · [校验清单](manifest.json) · [复核说明](replay.md)\n')
    print(dest,[(name,len(text)) for name,text in contents.items()])


if __name__=='__main__':
    publish(*map(Path,sys.argv[1:]))
