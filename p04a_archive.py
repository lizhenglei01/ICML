"""Seal the P0-4a private archive and build the compact Markdown handoff."""
from pathlib import Path
import sys
from research_archive import Archive,read,write,digest,verify_inventory
from p04a_consistency import checked,require
from p04a_grade import TRACKS,USAGE

def pack(job,private_root,brief):
    data=read(job/'post/p0_4a_effort_ablation.json')
    p=read(job/'protocol.frozen.json')
    require(checked(job,True)['merge_allowed'],'effort alignment')
    require(data['protocol_sha256']==digest(job/'protocol.frozen.json'),'wrong protocol')
    rows=data['sessions']
    require(len(rows)==12 and all(r['business_verdict_confirmed'] for r in rows),'incomplete')
    for r in rows:
        t=job/'trials'/r['id']
        require(all(digest(t/'first_delivery'/f)==h for f,h in r['first_delivery'].items()),'first changed')
        require(r['raw_score_sha256']==digest(t/'layered_evaluation.json'),'grade changed')
    a=Archive('p0_4a_effort',job.name,private_root=private_root.resolve())
    for f in sorted(job.rglob('*')):
        if not f.is_file():continue
        rel=f.relative_to(job)
        if f.name=='auth.json' or f.is_symlink():raise ValueError(rel)
        a.add(f,rel,'submission' if 'first_delivery' in rel.parts else rel.parts[0] if len(rel.parts)>1 else 'protocol')
    for f in sorted(set(p['code_sha256'])|{str(x) for x in Path('.').glob('p04a_*.py')}):
        if f in p['code_sha256']:require(digest(Path(f))==p['code_sha256'][f],f)
        a.add(Path(f),Path('source')/f,'code')
    a.seal('P0-4a 酒店规则分布与客户端推理档位','p0_4a_effort',
           dict(source=p['source'],code=p['code_commit'],protocol=data['protocol_sha256'],summary=digest(job/'post/p0_4a_effort_ablation.json')))
    sha=digest(a.private/'inventory.json')
    verify_inventory(a.private,sha)
    public={k:v for k,v in data.items() if k!='sessions'}
    public['session_summary']=[{**{k:r[k] for k in ('id','batch','tracks','started','ended','chart_locations_correct','verified_client_effort')},
        'usage':r['friction_metrics']['usage'],'program_event':r['friction_metrics']['program_lines']['policy']['event_line'],
        'enumeration':r['friction_metrics']['enumeration'],'intent_comparison':r['intent_execution']['classification'],
        'view_errors':r['observed']['mismatch'],'hours':r['observed']['ledger']} for r in rows]
    write(a.public/'summary.json',public)
    brief.mkdir(parents=True,exist_ok=True)
    def save(name,s):
        require(len(s)<2500,name)
        (brief/(name+'.md')).write_text(s.strip()+'\n')
    def table(header,results):
        return '|'+header+'|\n|'+'---|'*(header.count('|')+1)+'\n'+''.join('|'+'|'.join(map(str,x))+'|\n' for x in results)
    stats=table('组别|业务|同步|结构|日志|四轨 pass³',[[k,*[str(v['passed'][z])+'/3' for z in TRACKS],'/'.join('是' if v['pass_cubed'][z] else '否' for z in TRACKS)] for k,v in data['by_arm'].items()])
    title='# P0-4a 酒店盲测结果 · 2026-12-16\n\n同一酒店题，按客户端请求分组。medium 业务裁决通过 5/6，low 通过 2/6。五次失分都能在交件前的代码或修改记录中找到错误判断。\n\n'
    conclusion=title+stats+"""
B 集中呈现核心裁决制度，C 将同一制度分散到脚注、批注和备注。两版都有跨文件的联签授权例外。med 表示 medium。pass³ 按业务、同步、结构、日志的顺序记录三次是否全过。

业务和同步各 7/12，结构和日志各 12/12。没有合成总分。五次同步失分均与错误裁决对应，未见独立的“判断正确、落盘漏改”。C 通过 5/6，B 通过 2/6，本轮未观察到 C 更差。

只有一个业务图，每格三次。两档差异是探索性线索。材料分布、载体一同变化，不能单独归因。服务端未返回可验证档位，历史运行不计入。未扩样。
"""
    save('01_实验结论',conclusion)
    save('02_十二次首交','# 首交逐次成绩\n\n'+table('批|会话|业务|同步|结构|日志|图表位置|小时|秒',[[r['batch'],r['id'],*['过' if r['tracks'][x] else '未过' for x in TRACKS],str(r['chart_locations_correct'])+'/36',r['observed']['ledger'],r['friction_metrics']['seconds']] for r in rows])+"""
每批四个隔离会话，实际峰值 4。从首个启动到最后交件 535.926 秒。无超时、缺交或补跑。12 份均完成 12 张图的缓存、内嵌工作簿和配套表读回，共 402/432 处正确。同步通过还要求 Word 异常栏正确。
""")
    detail="""# 失败证据与业务复算

## 四次固定采用常规结算口径

B_low 三次和 B_med 第 2 次，只发布 V279、V565。承办 25 小时，加独立预留 11 小时，结转 36 小时。正确结转为 47 小时。V285 和 V591 漏发，V148 漏报同权终裁，V510 和 V855 漏报缺票。

Word 脚注规定联签达到授权线时按同接件、同线路最高双签稿结算。Excel「凭据补录」C5 批注给出七份门槛。V285、V591 分别有 8、7 份，均应切换为 S-4101。四份代码都固定筛选 S-4107。按公开文件重建并用 Python、SQLite 复算，固定常规口径可重现这四份交件的发布集合、五条上报和工时。未见授权线与脚注原句的明确回显，是否未读取仍为证据不足。

## C_low 第 3 次总数相同，发布对象错位

交件发布 4 张，把同权互斥的 V148 当成可发，漏发 V565，将 14 小时替换为 4 小时。结转 37 小时。漏报 V148、V557 双方签批。V460 少 HX-2802，V510 少 HX-3453。

事件 13、15、17 可见双签材料、优先级与缺票条款。事件 22 命令第 35、53、69 行已分别写出错工时、异常与发布名单。修改理由第 30 行将 LR-3610 单方列为可发布。交件与计划相符。没有可观察的枚举程序，不能断言其内部从未推理。
"""
    save('03_两类错误与证据',detail)
    save('04_资源消耗','# 每会话 usage\n\n'+table('会话|推理输出|输出|输入|缓存输入',[[r['id'],*[r['friction_metrics']['usage'][z] for z in USAGE]] for r in rows])+ '\n'+table('请求档位|推理输出|输出|输入|缓存输入',[[k,*[v['usage'][z] for z in USAGE]] for k,v in data['by_verified_client_effort'].items()])+"""
每次平均推理输出为 medium 615.83、low 214.83。缓存输入包含在输入内，推理输出包含在输出内，各列不相加。用量是行为证据，无法证明服务端档位生效。
""")
    body=[]
    for r in rows:
        f=r['friction_metrics'];s=f['program_lines']
        body.append([r['id'],f['tool_calls'],f['nonzero_exit_codes'],s['policy']['event_line'],s['policy']['command_line'],s.get('enumerate',{}).get('command_line','—'),s.get('flip',{}).get('command_line','—')])
    save('05_工具与程序行为','# 程序核查\n\n'+table('会话|工具|非零|事件行|口径或名单行|枚举行|翻转行',body)+"""
事件行指各自 events.jsonl 成功命令的完成事件，后三列按该命令内文本从 1 计行。11 次可见反事实枚举和单票翻转，其中 4 次仍因常规口径固定而失败。C_low_3 直接指定最终名单。

共 98 次工具调用，19 次非零退出，包括查找 rg 不可用。C_low_2 事件 20 对照读回触发 BadZipFile，事件 22 更换复制策略通过。异常出现在正式写盘前，未证实交件被破坏。可确认的中间文件损坏后修复为 0 次。
""")
    limits="""# 门禁与评分边界

GPT-6.2-sol，Codex CLI 0.172.0，单次 2400 秒。种子 202612161911。每批四组随机排序，实际时间见 protocol.json。12 个新会话、12 个不同线程。协议、实际参数与 turn_context 逐一相符，各档 6 次，无回退告警。保留 effort_verified 为 unverifiable。五类人为配置失配均被离线拒绝。

旧 P0-1 的 429 为 credit_balance_exhausted / insufficient_quota，只读复核，未调用独立 API。原探针记录未修改。

B、C 均用参考件、等价重存及六类负例验证。业务逐图核编号、状态、上报、公开费率与实际结转。结构按只读区域语义和依赖核验，36 次断网 LibreOffice 原值与扰动检查通过。日志检查六字段、改动文件覆盖及每个文件首次写入前已有记录，无法证明每个子操作的先后。

## 冻结评分器的逐图明细限制

原评分将未上报视图均推断为发布。错误交件可能保留旧图且未上报，导致该明细高估发布量。四份 B 错件及一份 C 错件均有此情况。另从全部首交的图表三处、异常记录及流水复核，明确标注 unchanged_unreported。逐图事实以补充读回为准，原评分和原始推断均保留。12 份业务通过判定未改变。
"""
    save('06_门禁与评分边界',limits)
    save('07_归档位置与校验',f"""# 研究归档

{a.private}

原始清单 inventory.json 已逐一校验 {len(a.files)} 个文件。SHA-256 为

{sha}

汇总文件 post/p0_4a_effort_ablation.json 的 SHA-256 为

{digest(a.private/'post/p0_4a_effort_ablation.json')}

- gate/effort_check.json 保留初始探针。gate/three_way_check.json 列三方校验。
- protocol.frozen.json 保留顺序，protocol.json 另含实际时间。
- trials/会话名/first_delivery 保存原生 Office 和日志，events.jsonl 在其上级目录。
- 同级 layered_evaluation.json 为冻结原判，post/diagnostic.json 为补充逐图读回，recalculation.json 为重算结果。
- post/route_replay_b.json 与 route_replay_c.json 为正式规则及固定常规口径复算。

题目提交 {p['source']}

运行代码 {p['code_commit']}

冻结协议 SHA-256 为 {data['protocol_sha256']}。原件仅留研究归档，GitHub 仅同步代码和摘要。
""")
    (a.public/'analysis.md').write_text(conclusion+'\n'+detail.replace('# 失败证据','## 失败证据')+'\n'+limits.replace('# 门禁','## 门禁')+'\n[冻结协议](protocol.md) · [逐次数据](summary.json) · [本地清单校验](manifest.json)\n')
    print(a.private,sha,len(a.files),[(q.name,len(q.read_text())) for q in sorted(brief.glob('*.md'))])

if __name__=='__main__':pack(*map(Path,sys.argv[1:]))
