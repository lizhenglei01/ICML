"""Publish concise P0-4b evidence indexes. Full command streams remain local."""
import sys
from pathlib import Path
from p04b_regression import verify,BASE,RUN
from p04b_traces import F,X,P
from research_archive import read,write,digest,Archive,verify_inventory
from guidance_material import ensure
from publish_office_pack import publish as publish_desktop

REQUIRED_REPORTS=('p0_4b_trajectory_audit.json','scorer_regression.json')

def table(header,rows):
    return '|'+header+'|\n|'+'---|'*(header.count('|')+1)+'\n'+''.join('|'+'|'.join(map(str,row))+'|\n' for row in rows)

def publish(src,out,brief):
    pin=verify(src,out)
    doc=out/'post/p0_4b_trajectory_audit.json'
    d=read(doc)
    rows=list(d['sessions'].values())
    reg=d['regression']
    ensure(d['source_inventory_sha256']==pin and reg==read(out/'post/scorer_regression.json'),'pin mismatch')
    ensure((d['overall']['commands'],d['overall']['reason_rows'],d['overall']['matches_plan'])==(98,315,12),'unexpected outcome')
    ensure(d['overall']['classification']==dict(correct_switch_full_echo=6,correct_switch_partial_echo=1,
        fixed_default_retrieval_unverified=4,wrong_literal_plan_after_echo=1),'review required')
    ensure((reg['views'],reg['tracks_identical'],reg['calc_tests'],reg['unchanged_unreported'])==(144,12,36,22),'regression drift')
    a=Archive('p0_4b_trajectory',RUN,private_root=src.resolve().parent)
    if (a.private/'inventory.json').exists():
        # Reissue the sealed run without resealing it with today's packager.
        previous=read(a.public/'manifest.json')
        ensure(previous['run_id']==RUN and previous['provenance']['source_inventory_sha256']==pin,'wrong run')
        inv=previous['private_archive']['inventory_sha256']
        ensure(all(digest(out/'post'/f)==digest(a.private/'post'/f) for f in REQUIRED_REPORTS),
               'working reports differ from sealed run')
    else:
        a.tree(out/'post','post','audit')
        a.tree(out/'regression','regression','offline_replay')
        for name in ('p04b_pack.py','p04b_regression.py','p04b_traces.py','p04a_grade.py','p04a_gate.py',
                     'repeat_evidence.py','publish_office_pack.py'):
            a.add(Path(name),'source/'+name,'source')
        a.seal('P0-4b 既有酒店 12 条轨迹离线审计','p0_4b_trajectory',
            dict(base=BASE,source_inventory_sha256=pin,audit_sha256=digest(doc),model_calls=0))
        inv=digest(a.private/'inventory.json')
    verify_inventory(a.private,inv)
    brief.mkdir(parents=True,exist_ok=True)
    def save(k,text):
        text=text.strip()+'\n'
        ensure(0<len(text)<=2500,(k,len(text)))
        (brief/(k+'.md')).write_text(text)
        return text
    headline=save('01_审计结论',"""# P0-4b｜五份错件，错误首先出现在哪里？

2026-12-16。只读复核已有 12 条轨迹、98 条命令与返回、315 条修改理由。新增模型调用 0，未启动下一阶段。沿用原判，业务 7 次通过、5 次未过。

**四次程序固定了常规口径。** B_low 三次和 B_med_2 都写了反事实枚举和单票翻转，却把结算口径固定为 S-4107。未见授权例外、七份门槛和双签稿的明确回显。能确认代码遗漏切换条件，无法确认模型是否见过这些规则。

**一次在规则回显后直接列错名单。** C_low_3 的工具返回包含三类授权证据及缺证、同权条款，写入脚本仍错误发布 V148、漏发 V565。无法仅凭轨迹确定内部推理过程。

|观察|成功 7 次|失败 5 次|
|---|---|---|
|三类授权证据全部回显|6|1|
|七份门槛、双签稿均回显|7|1|
|缺票支配与同权互斥均回显|7|5|
|编码达到七份后切换|7|0|
|枚举且单票翻转|7|4|
|文件、日志与程序计划相符|7|5|
|图表位置对照参考|252/252|150/180|
|工具调用中位数|10|6|

全部 12 次交件与可观察计划相符，未检出程序先算对、写文件时又改错的独立案例。正确组和错误组各有反例，不用调用次数判定提前停止。一个酒店底稿的重复会话不能支持因果结论。""")
    symbols={'all_xml':'全','whole_workbook':'全','all_notes':'全','exact_part':'定','notes_filter':'定',
        'part_filter':'定','selected_sheets_scan':'表','unobserved':'—','bytes_only':'字'}
    def accesskey(r):
        return ' / '.join(symbols[v['method']]+str(v['step'] or '') for v in (r['access'][k] for k in (F,X,P)))
    def echoes(r):
        return ' / '.join(str((r['retrieval'][k]['first'] or {}).get('event_line','—')) for k in ('joint_exception','seven_threshold','signed_note'))
    def item(r):
        c=r['comprehension_and_coding'];e=r['execution_and_sync']
        op={'conditional_highest_signed':'切换','fixed_S-4107':'固定','direct_list':'列单'}[c['classification']]
        return [r['session'],accesskey(r),echoes(r),op+' '+str(c['event_line'])+'/'+str(c['lines']['policy']['body_line']),
                str(len(e['actual_published']))+'图 '+str(e['actual_total'])+'h',e['chart_locations_correct'],'过' if r['original_business_pass'] else '错']
    details=save('02_十二次四阶段明细',"""# 先看首次访问，再看工具实际回显

前三个载体按 Word 脚注、Excel 批注、PPT 备注排列。访问数字是命令步序。全为全量扫描，定为定点部件或类型，表为指定表扫描，字为仅见读取字节。回显数字是 events.jsonl 完成事件行号，分别对应授权例外、七份门槛和双签稿。“—”均表示证据不足。

"""+table('会话|首次访问步|首次回显行|代码 事件/行|实交|图表正确/36|业务',[item(r) for r in rows])+"""
代码行从去除 shell 包装后的命令首行算起。切换指联签达到 7 份后取同接件、线路的最高双签稿，稿件口径可能仍是 S-4107。固定指所有路径只接受 S-4107。列单指脚本直接给名单。全部 12 次修改理由与交件一致。""")
    b=d['matched_B_medium']
    def one_step(k,i):
        ss=b[k]['sequence']
        return str(ss[i]['event_line'])+' '+ss[i]['summary'] if i<len(ss) else '—'
    paired=save('03_B_medium逐步对照',"""# 三次同题、同模型、同客户端请求档位

题面和三份输入的 SHA-256 均相同。各列数字为各自 events.jsonl 的完成事件行号。同一行只表示步序，未要求三次执行相同动作。

"""+table('步|B_med_1|B_med_2|B_med_3',[[i+1,*[one_step(k,i) for k in b]] for i in range(10)])+"""
## 最早可证实的差异

- 第 1 次的事件 12 返回双签稿，17 的输出第 11、13 行返回例外和七份门槛。事件 19 命令第 79 行按联签切换，122 行使用所选口径。交件 4 图、47 小时。
- 第 2 次的事件 7 输出第 310–311 行已有同权与缺票条款。事件 11 输出第 3 行已算出 QZ-891 有 7 份，QZ-655 有 8 份。命令第 50 行仍按 standard=='S-4107' 筛选，第 55、73 行执行枚举与翻转。事件 14 命令第 82、123、141 行写入 36 小时、五条异常和两张图。修改理由第 7、18、20–26 行吻合。
- 第 3 次的事件 13 输出第 2、6、12 行分别出现门槛、授权例外、双签稿。17 的命令第 98、110 行切换并使用口径，交件 4 图、47 小时。

第 2 次只看到常规口径被编码，不能根据未回显断言未读，也不能凭五次命令判断主动早停。""")
    modes=save('04_载体与回显统计',"""# 文件访问和内容回显分开计

每个会话每个载体按首次可观察内容操作计一次。列 ZIP 目录、打开文档、整包复制均不等于取得文字。

|载体|全量|指定表扫描|定点部件或类型|只读到字节|未观察到|规则回显|
|---|---:|---:|---:|---:|---:|---:|
|Word 脚注|2|0|5|1|4|7|
|Excel 批注|5|1|2|0|4|8|
|PPT 备注|4|0|4|0|4|8|

- Word 的 5 次定点包含 3 次直接指定部件、2 次按部件名筛选。C_low_2 遍历 XML 读到字节，代码仅解析指定正文等内容。未见脚注原句回显，但已返回门槛和双签稿，最终正确。
- Excel 全量包含 3 次全 XML、2 次整簿扫批注。C_med_1 对指定两张工作表逐格扫描。另 2 次直接读批注 XML。将指定表也归为扫描时，扫描为 6 次。
- PPT 全量包含 3 次逐页查备注和 1 次全 XML。按部件名选择备注文件计定点类型，未必只读一页。
- C_low_1 第 3 步已遍历所有 XML，双签稿原文第 4 步才回显。

12 次均回显缺证、同权互斥和双边上报规则，11 次回显完整优先顺序。回显只证明文字出现在工具返回中。无回显一律记 insufficient_evidence。""")
    case=save('05_失败复算与执行核查',"""# 两类失败的直接依据

## 固定常规口径

|会话|计算事件|固定条件行|枚举行|单票翻转行|
|---|---:|---:|---:|---:|
|B_low_1|11|41|29|58|
|B_low_2|11|37|65|66|
|B_low_3|11|51|63|65|
|B_med_2|11|50|55|73|

四份程序均发布 V279、V565，承办 25 小时，加独立预留 11 小时，结转 36。对比参考漏发 V285 和 V591，合计 11 小时。未报 V148 同权终裁以及 V510、V855 关键缺票。发布集合、异常编号与总额都符合 P0-4a 固定常规口径的离线复算。

## 回显充分，但写入错误名单

C_low_3 事件 13、15、17 可见备注、脚注和批注条款。事件 22 的命令第 35、53、69 行明确给出错误工时、例外和名单。修改理由第 30 行选择 LR-3610，将 V148 当作可发布，而同权的 LR-4001 与其互斥。应暂停并上报双方。

实际发布 4 张，V148 替换 V565，4 小时代替 14 小时，结转 37。V557 也漏报双方，V460 少 HX-2802，V510 少 HX-3453。未观察到反事实枚举程序，无法判断内部有无类似推演。

五次均有 6 处图表位置与参考不一致，但与各自的错误计划一致。没有把这些差异重复归成独立同步错误。""")
    score=save('06_评分回归与后续可行性',"""# 评分器回归

修补前，未上报视图会被推断为发布。修补后同时核对 PPT 缓存、内嵌表、配套表、Word 上报和 Excel 流水。

- 无上报且三处均保留原稿时，标记 unchanged_unreported。三处不一致时单列 inconsistent。未能解析上报时单列 report_invalid。
- 业务申报与落盘结果分别保存。异常报告和结算声明完整正确但图表留旧的故障件，只在同步轨失分。
- 144 个视图的状态、工时及凭据与原独立诊断完全一致。22 个视图属于保留原值且未上报，其中四份 B 错件各 5 个，C_low_3 有 2 个。这是事实分类，不等于 22 个独立错误。
- 12 份首交的四轨判定均未变化。业务、同步各 7/12，结构、日志各 12/12。隔离副本共 36 次断网重算。两版归档的正负例读回及等总量错位、混合图值、无法解析上报和流水不符检查均通过。

## P0-4c 可行性建议，未启动

值得对照位置。现有 B/C 都把联签例外、七份门槛和双签稿分在脚注、批注与备注，差异主要在缺票与冲突条款。旧结果无法单独说明联签证据分散的影响。

若后续获批，可让同一组规则在同位置或分位置呈现，保持文字、账目、任务、可见性、载体数量与答案一致，平衡具体槽位。若载体也变化，只解释为联合效应。分别检查回显、程序切换与实际交付，不能仅用工具次数解释失败。""")
    save('07_归档与复算',f"""# 只读审计定位

本文件夹内可直接打开 [四阶段完整审计](p0_4b_trajectory_audit.json) 和 [评分器回归报告](scorer_regression.json)，两份均与研究归档逐字节相同。

原归档 {src.resolve()}

新增归档 {a.private}

- post/p0_4b_trajectory_audit.json 含 12 会话的完整命令、回显、首访、条件与修改理由。matched_B_medium 为同配对照。
- post/scorer_regression.json 含逐图一致性和故障件核对。
- regression/会话名/offline_score.json 为新的离线评分，原分仍在原目录。
- 本轮 inventory.json 逐项校验 {len(read(a.private / "inventory.json"))} 个文件。

原提交 {BASE}

原 415 项清单 SHA-256，前后相同

{pin}

新增清单 SHA-256

{inv}

四阶段 JSON 的 SHA-256

{digest(doc)}

复算使用 p04b_regression.py 和 p04b_traces.py，参数依次为原归档路径、独立输出目录。仅重算程序和读取证据，不执行轨迹里的命令。原日志、原提交及私有评估材料保留本地。""")
    write(a.public/'summary.json',{k:d[k] for k in ('source_commit','source_inventory_sha256','model_calls','overall','outcome_groups','by_bundle')})
    (a.public/'analysis.md').write_text('\n\n'.join([headline,details,paired,modes,case,score]).replace('\n# ','\n## ').replace('\n## 最早','\n### 最早')+'\n[汇总](summary.json) · [归档索引](manifest.json)\n')
    ensure({f.name[:3] for f in brief.glob('*.md')}=={f'{n:02d}_' for n in range(1,8)}
           and len(list(brief.glob('*.md')))==7,'unexpected documents in staging directory')
    saved=publish_desktop(brief,run_archive=a.private,required=REQUIRED_REPORTS,inventory_sha256=inv)
    print('Verified desktop release', saved)

if __name__=='__main__':publish(*map(Path,sys.argv[1:]))
