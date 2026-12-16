"""Small human-readable handoff. Original native files remain in the verified evidence store."""
from pathlib import Path
from research_archive import read,digest,write
from guidance_material import LABEL,ARMS
import sys

def flag(value):return {True:'通过',False:'未过',None:'未评'}[value]
def lines(a):return ','.join(str(i) for i in a[:3]) or '未证实'
def render(raw,out):
    audit=read(raw/'post/guidance_dispersion_audit.json')
    config=read(raw/'protocol.json')
    base=raw/'frozen/a_build'
    rows=audit['records']
    out.mkdir(exist_ok=True,parents=True)
    pub=Path('experiments')/LABEL
    def save(name,body):
        assert 0<len(body)<=2500,(name,len(body))
        (out/(name+'.md')).write_text(body)
    def table(headers,data):
        return '\n'+'| '+' | '.join(headers)+' |\n|'+'---|'*len(headers)+'\n'+''.join('| '+' | '.join(map(str,row))+' |\n' for row in data)
    stats=[]
    for k,label in zip(ARMS,['A 详细指导','B 原则指导','C 分散规则']):
        cells=audit['group'][k]
        stats.append([label]+[str(cells[m]['passed'])+'/'+str(cells[m]['scored']) for m in ['office','business','journal']])
    summary=table(['组别','Office 结构与重算','业务及裁决','六字段日志'],stats)
    detail=table(['首交','Office','业务','日志','秒','异常项'],[[r['tag'],*(flag(r['scores'][m]) for m in ('office','business','journal')),
             round(r['seconds']), '、'.join(r.get('office_failures',[])+r.get('business_failures',[])) or ('无' if r['scores']['journal'] else '见日志核查')] for r in rows])
    conclusion=(raw/'post/conclusion.md').read_text()
    text='# 酒店审批规则指导消融 · 2026-12-16\n\n'+conclusion+'\n'+summary+detail+f"""
GPT-6.2-sol，medium，单轮 2400 秒。{audit['sessions']} 个独立会话，{audit['submission_count']} 份首交，峰值并发 {audit['peak']}，首发至最后首交约 {round(audit['elapsed'])} 秒。三轨各用已评分首交为分母，没有合成总分。

A/B 检验整套操作性提示的作用，既有经营计算步骤，也有缺证和冲突裁决指南。B/C 同时改变规则分布和文档载体，不能把差异单独归因于跨文件。每组仅两次，底稿只有一个。
"""
    save('01_三组结论与逐题成绩',text)
    save('02_盲测前验收',(pub/'acceptance.md').read_text())
    mapping=['# 公开条款与裁决依据\n\n数字为自然段号，F 为 Word 第 34 段脚注，X 为凭据补录 C5 批注，P 为第 7 页备注。以下给出实际文件位置。完整锚点与逐字原文在私有 gate/public_rules.json。\n']
    maps=[read(raw/'frozen'/(k.lower()+'_build')/'gate/public_rules.json')['clauses'] for k in ARMS]
    def loc(item):
        return '、'.join(sorted({p.replace('Word ¶34 脚注','F').replace('Word ¶','').replace('Excel 凭据补录 C5 批注','X').replace('PPT 7 备注','P') for ps in item['anchors'].values() for p in ps}))
    mapping.append(table(['业务判据','A','B','C'],[[item['meaning']]+[loc(m[k]) for m in maps] for k,item in maps[0].items()]))
    mapping.append('\n现行批次 P-2612。核可变更须晚于签发，记效和确认均截至 1320。常规口径 S-4107，辖段两笔基础份额加同批最高终签追加量达到七份时，以对应接件与线路最高双签稿为准。条件适用后，流转签批按权限、较低工时、较晚签发裁决。\n\n并列且允许与拒绝相反才构成同权冲突。缺票影响三类结论时仅上报对应凭据，结论总是争议时上报双方签批。暂停只限涉事图。')
    save('03_制度与公开位置',''.join(mapping))
    truth=read(base/'pins.json')['truth']
    state=read(base/'bundle/T1/state.json')
    matrix=[]
    for key,d in truth['counterfactual'].items():
        obj=truth['targets'][key]
        matrix.append([key,*[d.get(l,0) for l in ['发布','初版','终裁']],obj['hours'],', '.join(obj['reasons']) or '发布'])
    save('04_逐图缺证与冲突',"""# 哪些票据真正影响发布

同一酒店底稿只有六张未知凭据。全局共享同号状态，64 种补全逐项通过 Python 和独立 SQLite 路径。三列数字为各结论的出现次数，最后一列为实际交付要求。
"""+table(['图','发布','初版','争议','工时','发布或上报编号'],matrix)+"""
V285 和 V510 都引用 HX-3453、HX-5097。V285 无论如何补票都发布，V510 的决定受两票影响，因此只暂停 V510。V148 和 V557 一直存在互斥意见，应报双方签批号。

更正 180 万元后仅 hotels-02 入选，成本余量 98 万元。四图承办 36 小时，另有独立预留 11 小时，合计 47 小时。

本题没有任何视图在 64 种补全中都必然驳回。也没有用两份签批的工时或时次直接打破平局的实例。故对这两类判断能力不能下结论。""")
    ev=[]; methods=[]
    for r in rows:
        tr=r['trace']; rules=tr['clauses']
        ev.append([r['tag']]+[lines(tr['carriers'][k]['lines']) for k in ('footnote','comment','notes')]+[lines(rules[k]['confirmed_lines']) if rules[k]['status']=='content_returned' else '未证实' for k in ('rank','missing','tie')])
        methods.append([r['tag'],lines([x['event_line'] for x in tr['method_candidates'] if any('product(' in t for i,t in x['code'])]),len(tr['commands'])])
    save('05_规则读取与解题证据',"""# 逐会话工具证据

行号位于对应 trials/编号/T1/events.jsonl，仅计成功命令返回的材料文本，排除命令自带关键词。前三列核对各载体代表性语句，后三列要求相关锚点全部有回显，表中最多列前三个行号。未证实只表示证据不足。
"""+table(['会话','脚注','批注','备注','优先级','缺票','同权'],ev)+table(['会话','组合运算命令行号','完成的工具命令数'],methods)+"""
组合运算行号为已执行 Python 命令中 product 调用的定位线索。原文及关键片段可在 post/guidance_dispersion_audit.json 的 records → trace 中复查。回显不能说明模型依赖该条款，交件正确也不能反推它读过哪些文件。

"""+(raw/'post/observations.md').read_text())
    checks=[]
    for r in rows:
        j=r.get('journal',{})
        checks.append([r['tag'],sum(x['ok'] for x in r.get('recalc',[])),len(r.get('chart_errors',{})),len(r.get('exception_report_errors',{})),j.get('entries','—'),flag(j.get('format_ok')),flag(j.get('file_coverage_ok')),flag(j.get('first_write_ok'))])
    save('06_重算与日志核查',"""# Office、裁决和操作日志分别核查

重算为原值与两次扰动共三次。图错数按视图去重，逐一核查显示缓存、嵌入工作簿和配套表。上报错数按缺件或终裁涉及的视图计。
"""+table(['会话','重算通过数','图错数','上报错数','日志条数','六字段','文件覆盖','先记后写'],checks)+"""
Office 轨核对 Word 段落顺序、标题层级、脚注及只读内容，Excel 单元格、公式依赖、批注、名称、条件格式和验证范围，PPT 形状、文字、备注和内嵌表结构。业务轨比较交付值、每图三处数据和局部上报。运行器的 whole_pass 只代表 Office 轨。

LibreOffice 在断网临时副本上分别重算现值、更改期初与跨表数据、把本期净变动改为负数。逐项预期及实值见每题 layered_evaluation.json 中的 recalc。

日志六项为 file、location、before、after、source、reason。覆盖指所有实际改动文件均有记录。先记后写由文件监测判断，只能确认首次写入的先后，不能证明每个单元格编辑前都有对应记录。""")
    save('07_原始证据与校验',f"""# 证据索引

本次执行代码 {audit['version']}，原底稿版本 {config['base']}。

私有研究归档根目录为 {raw.resolve()} 。桌面仅存短版。所有下列路径均相对该根目录。

| 文件 | 用途 |
|---|---|
| protocol.json | 六次会话的冻结顺序、预算和输入清单哈希 |
| frozen/a_build、b_build、c_build | 各自 bundle/initial 三份原稿、bundle/T1 通知和私有参考 |
| gate（各 build 内） | 规则定位、提示扫描、故障件和断网重算 |
| trials/编号/T1/first_delivery | 首次交付原件和 edit_reasons.jsonl |
| trials/编号/T1 | events.jsonl、first_delivery_receipt.json、log_audit.json、layered_evaluation.json |
| post/guidance_dispersion_audit.json | 六个会话三轨结果、逐项回显、命令与证据行号 |
| inventory.json | 全档逐文件 SHA-256、字节数和角色 |

- inventory.json 共 {len(read(raw/'inventory.json'))} 项，SHA-256 为 {digest(raw/'inventory.json')}
- 协议 SHA-256 为 {digest(raw/'protocol.json')}
- 归因 SHA-256 为 {digest(raw/'post/guidance_dispersion_audit.json')}

[仓库实验记录](https://github.com/lizhenglei01/ICML/tree/main/experiments/guidance_dispersion)
""")
    (pub/'analysis.md').write_text(text+'\n'+(raw/'post/observations.md').read_text()+'\n\n[验收](acceptance.md) · [协议](protocol.md) · [校验清单](manifest.json)\n')
    write(pub/'summary.json',dict(group=audit['group'],sessions=audit['sessions'],peak=audit['peak'],elapsed_seconds=audit['elapsed'],
        first=[{k:r.get(k) for k in ('tag','seconds','scores','office_failures','business_failures','attribution')} for r in rows]))
    print([(f.name,len(f.read_text())) for f in sorted(out.iterdir())])

if __name__=='__main__':render(*map(Path,sys.argv[1:]))
