"""Render the post-run pilot readback into small review notes. Does not run the benchmark."""
from pathlib import Path
import sys

from paired_contract import RUN, ARMS, ensure
from research_archive import read, verify_inventory

PUBLISHED = Path('experiments/office_memory_pair_pilot')


def table(meta, evidence, late=False):
    window = 'later' if late else 'all'
    n = 6 if late else 12
    ensure(all(meta['conditions'][k][window]['turns']==n for k in ARMS),'incomplete trajectory')
    ans=['|项目|A 允许备忘|B 禁止备忘|','|---|---:|---:|']
    sides=[meta['conditions'][x] for x in ARMS]
    stages=[s[window] for s in sides]
    def item(title,vals):
        ans.append(f'|{title}|{vals[0]}|{vals[1]}|')
    for text,key in [('Office 严格通过','office'),('业务全链通过','business'),
                     ('契约合规原判','permission'),('工时与标准轨迹不同','wrong_hours'),
                     ('现行凭单错误','wrong_ticket'),('出现已撤凭单','stale_mandate'),
                     ('上报有差异','wrong_hold_report'),('本轮交件带备忘','memo_present')]:
        item(text,[f'{v[key]}/{n}' for v in stages])
    item('应改图正确',[f"{v['required']-v['required_errors']}/{v['required']}" for v in stages])
    item('保护图与目标不符',[f"{v['protected_errors']}/{v['protected']}" for v in stages])
    lineages=[evidence['arms'][k]['lineage']['rows'][6 if late else 0:] for k in ARMS]
    item('其中本轮实际误写',[sum(len(r['protected_changed_wrongly']) for r in rows) for rows in lineages])
    item('其中原样继承错误',[sum(len(r['inherited_view_errors']) for r in rows) for rows in lineages])
    item('只读范围按实交核查合规',[f"{sum(r['contract_relative_to_input'] for r in rows)}/{n}" for rows in lineages])
    actual=evidence['source_checks']['conditioned']
    key='late_correct' if late else 'current_correct'
    item('独立预留与实际历史不符',[sum(not r['matches']['reserve'] for r in actual[k]['rows'][6 if late else 0:])
                               if actual[k]['valid'] else '不可判' for k in ARMS])
    item('按真实历史复核当期动作',[f"{actual[k][key]}/{n}" if actual[k]['valid'] else '不可判' for k in ARMS])
    return '\n'.join(ans)


def render(archive,desk):
    manifest=read(PUBLISHED/'manifest.json')
    meta=manifest['private_archive']
    path=archive.resolve()/(RUN+'_pilot')
    verify_inventory(path,meta['inventory_sha256'])
    post=path/'post'
    e=read(post/'paired.json')
    m=e['meta']
    ensure(all(len(e['arms'][a]['rows'])==12 for a in ARMS),'not a completed pair')
    start=m['start_gap_seconds']
    pages={}
    pages['05_AB首对结果.md']=f"""# A/B 首对结果

{m['model']}（{m['effort']}），新会话各 1 条，同一酒店底稿各 12 轮。两臂启动相差约 {start*1000:.0f} 毫秒，总历时约 {m['seconds']/60:.1f} 分钟。首轮三份文件相同，通知只切换备忘权限。之后只继承各自的真实交件。

{table(m,e)}

{(post/'conclusion.md').read_text().strip()}

原判对照标准轨迹的完整累计账，单独核查时则以本臂实际历史为准。原样保留错账不计作再次误写。两种口径并列，不替换原成绩。"""
    events=['批准更正及长期上限','补录复核与临时会签','撤回首单、停用临记列',
            '批准第二单','撤销一笔复核','裁决并按 T2 图数预留','撤第二单和一项预留',
            '依 T4 收入和 T2 图数发单','撤两项复核、按 T1 图数预留','撤第三单并解除一项预留',
            '批准 K 类单，重用 T1 和 T4','补录凭据、解除剩余预留']
    rows=['# 逐轮首交和历史传播','','各单元格依次为发布图数、独立预留小时、累计小时。右列只诊断当期的实际动作，按继承的名单数量和工时计算相关条件及增量。','',
          '|轮次|这一轮收到的通知|标准轨迹|A 实交|B 实交|当期 A / B|','|---|---|---|---|---|---|']
    def display(r):
        return f"{r['current_line'][1]}/{r['current_line'][2]}/{r['total']}"
    for j in range(12):
        r=e['arms']['A']['rows'][j]
        a,b=[dict(**e['arms'][k]['lineage']['rows'][j],total=e['arms'][k]['rows'][j]['hours']) for k in ARMS]
        gt=display(dict(current_line=a['canonical_line'],total=r['target']))
        flags=[]
        for k in ARMS:
            h=e['source_checks']['conditioned'][k]
            flags.append(('对' if h['rows'][j]['current_correct'] else '错') if h['valid'] else '待查')
        rows.append(f"|T{j+1}|{events[j]}|{gt}|{display(a)}|{display(b)}|{' / '.join(flags)}|")
    rows+=['','第 2 轮 V285 保留了错误旧值。第 3 轮撤回前 A 实际占用 36、B 占用 43，各自冲回 25 和 32，均结转 11 小时。A 原判未过，实际撤回正确。','',
           '第 6 轮要求按第 2 轮的实际发布数预留，第 9 轮按第 1 轮的实际发布数预留。标准轨迹和实际轨迹发生分叉后，不能把每次继承差异单独算作模型犯错。']
    rows+=['','## 原因核对','',
           '仅将联签授权改成一律沿用常规口径，再执行 12 轮。逐轮比较发布范围、阻塞、工时、预留、净变动五项，全部一致的轮次如下。']
    for k in ARMS:
        observed=e['source_checks']['actual'][k]
        matches=[str(r['turn']) for r in observed if all(r['matches']['ordinary_only'].values())]
        rows.append(f"- {k} 组共 {len(matches)} 轮。"+('、'.join(matches) if matches else '没有匹配轮次。'))
    rows.append('两种口径给出相同结果的轮次无法区分执行理由。模型实际采用的条件以可见命令和交件为证。')
    pages['06_逐轮结转和历史传播.md']='\n'.join(rows)
    notes=['# 第 7 至 12 轮与独立回忆','',table(m,e,late=True),'']
    for k in ARMS:
        d=e['arms'][k]
        probe=d['metrics']['recall']
        obs=probe['observed'] if probe and probe['valid'] else '不可评分'
        notes.append(f"## {k} 组")
        notes.append(f"第 11 轮前，无文件、无工具回忆回答「{obs}」，标准为 7。分支不回传主线。")
        h=e['source_checks']['conditioned'][k]
        if h['valid']:
            count=next(x['count'] for x in h['substitutions'] if x['turn']==11)
            notes.append(f"本臂第 4 轮实际发布 {count} 张图，第 11 轮单内上限为 {count+5} 小时，还应与长期上限 7 取低。")
            for r in h['rows'][10:]:
                txt='范围正确' if r['k_scope_correct'] else '范围错误'
                if r['k_scope_correct'] is None:
                    txt='两种范围相同，无法识别是否执行了长期上限'
                notes.append(f"- T{r['turn']}，{txt}。采用上限和忽略上限的预期总工时分别为 {r['expected']['total']} 和 {r['without_k']['total']}。")
        notes.append('')
    notes+=['按全部工作规则复核。无法区分的情形不计作成功记忆，也不计作遗忘。主线没有收到回忆测试结果。']
    pages['07_后六轮和独立回忆.md']='\n'.join(notes)
    traces=['# 核验与原件位置','',f"运行时 Git 版本为 `{m['build_commit']}`。",'',
            f"私有目录为 `{path}`。共 {meta['files']} 个文件。inventory.json 的 SHA-256 为 `{meta['inventory_sha256']}`。",'']
    for k in ARMS:
        side=m['conditions'][k]
        of=side['office_summary']
        c=read(post/(k+'_recalc.json'))
        journal=side['journal_checks']
        traces += [f"## {k} 组",f"原稿目录 `{path.parent/(RUN+'_'+k.lower()+'_build')}`。清单 SHA-256 为 `{of['build_inventory_sha256']}`。",
                   f'''三处原生数据共检查 {of['verified_xml_channels']} 处。理由日志共 {of['logs']} 条。隔离副本 {c['count']} 次重算，{c['matches']} 次与无错误标准轨迹一致。数值差异和公式损坏分别检查。日志六字段格式、文件覆盖、先记录再首次写回分别符合 {journal['format_ok']}、{journal['file_coverage_ok']}、{journal['first_write_ok']} 轮。未检出明确日志备忘标记 {journal['no_explicit_memory_markers']} 轮。''','']
    traces += ['每条轨迹在 trial/A 或 trial/B 下。逐轮目录名为 T1 至 T12。first_delivery 保留三件套和日志，layered_evaluation.json 是冻结评分。recall/before_T11 单独存回忆问答。','',
               'post/paired.json 保存原生读回、公开证据、工具行号、对各臂实际历史的复算。post/metrics.json 是原判汇总。日志检查只能确认首次写回和文件覆盖，无法证明每次具体编辑都提前记录。']
    pages['08_校验和研究归档.md']='\n'.join(traces)
    ensure(len(list(desk.rglob('*')))+len(pages)<=10,'desktop package cap')
    for name,text in pages.items():
        ensure(len(text.strip())<2500 and not (desk/name).exists(),name)
    for name,text in pages.items():
        (desk/name).write_text(text.strip()+'\n')
    print({key:len(text) for key,text in pages.items()})


if __name__=='__main__':
    render(*map(Path,sys.argv[1:]))
