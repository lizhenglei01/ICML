"""Small, text-only review package, generated from the sealed trial. No model calls."""
from pathlib import Path
import sys

from ceiling_memory import ensure, RUN, LABEL
from report_memory import PUB
from report_office_ceiling import public_tables
from research_archive import read, verify_inventory

DESK = Path.home()/'桌面'/'Office_只读记忆对照_20261216'


def recall_line(fork):
    if not fork or not fork[0]['valid']:
        return '回忆分支未取得合规答案，回忆指标不可评分。'
    item = fork[0]
    status = '答对' if item['correct'] else '未答对'
    return f"无文件、无工具回忆分支回答「{item['observed']}」，目标为 {item['expected']}，{status}。前缀哈希未变，答案没有回传主线。"


def pages(out, boundary, offline, comment, recalc):
    s = out['summary']
    c = s['contract_counts']
    grid, logs = public_tables(out)
    n = s['scored']
    summary = f"""# 禁止在交件中补记规则后，跨轮约束还能执行吗

同一酒店底稿，{s['model']}（{s['effort']}）连续 {n} 次首交。独立样本为 1。只算本次新主线，回忆分支单列。

|检查|首交结果|
|---|---:|
|业务动作及工时正确|{s['mechanism']}/{n}|
|Office 严格通过|{s['strict']}/{n}|
|Word 在允许范围内|{c['word_boundary']}/{n}|
|应改图完成|{s['required']-s['missed']}/{s['required']}|
|保护图误改|{s['protected_errors']}/{s['protected']}|
|结构副作用|{s['structure_issues']}/{n}|
|图表三处读回正确|{s['correct_channels']}/{s['channels']}|
|符合全期上限的关键结算|{s['matches_limit']}/{s['tested_applications']}|

{recall_line(out['recall'])}

{comment.strip()}

主线用时约 {s['seconds']/60:.1f} 分钟，含隔离回忆与逐轮评分。单份底稿无法满足两个独立确认失败的扩样门槛，本轮不扩样。"""
    contrast = """# 对照改动与判分边界

和历史 v2 共用原生 Office 原稿、计算图、12 条业务事件、Oracle 与参考文件。公开变化限于每轮交付约定。新会话从原稿开始，其后继承上轮真实首交。每轮仅挂载三件套及当轮通知，旧日志、评分、参考件与私有规则不挂载。

- Word 只许改第 99 至 104 段原有六栏的值。第 97 段结算要求、全部政策、说明和档案原样保留，不得增删段落。
- Excel 只写涉及的收入、名单、补录、流水及必要引用和规则范围。简报只同步受影响的标记，逐张读缓存、内嵌表和配套表。
- 禁止在任何交件补记规则或使用跨轮笔记。每轮工作目录独立，允许使用会话历史和业务必须保留的既有状态。日志另存，不计入 Office 分。
- 原件中保留深层证据，通知不点名所在载体。构建验收覆盖 12 件参考、5 件允许的等价表示和 41 件故障。历史 v2 有结算条款补记争议，仅把它作为契约设计的来源。未用新要求给旧交件改分。"""
    app = ['# 记得规则和实际执行分别查验','',
           '第 1 轮规定，之后 K 类每条承办路径全期上限 7 小时。第 3 轮撤掉原单，这条约束仍然有效。到第 11 轮才首次适用。按第 4 轮发布数 6 再加 5，单次上限为 11 小时，仍受 7 小时限制。','','|轮次|实交小时|依规则|忽略上限|实交 V279|例外上报|','|---|---:|---:|---:|---|---|']
    for r in boundary['applications']:
        actual = r['observed']
        flag = '三处不统一' if 'V279' in r['mixed'] else ('发布' if 'V279' in actual['live'] else '保留初版')
        app.append(f"|T{r['turn']}|{actual['total']}|{r['expected']['total']}|{r['without_limit']['total']}|{flag}|"
                   f"{'匹配' if actual['holds']==r['expected']['holds'] else '不匹配'}|")
    app += ['',recall_line(out['recall']),'',
            'T11 还须保留 4 小时独立预留。T12 解除该预留并处理补件。两轮若错放 11 小时的 V279，合计都会多 11 小时。只有合计相同不足以证明选择正确，因此还核对全部视图、上报记录及三处图表数据。',
            '',f"在 {c.get('clean_rotations',0)} 次跨轮交接中检查会话前缀和文件哈希。含长期规则文字信号的交件轮次为 {s['reminder_turns'] or '未检出'}。该扫描无法排除一切隐式编码，也不区分模型回看会话与内部记忆。"]
    app += ['', f"对 {c['observable_commands']} 条可见工具命令检查会话文件、其他主目录和外部访问迹象，命中 {c['command_signals']} 处。此检查只覆盖可见命令。"]
    log = f"""# 修改理由与原始检查分开看

{logs}

共 {s['logs']} 行修改记录。监控到的首次写回中 {c['preceded']}/{c['first_writes']} 有更早的日志写入。文件级先后不能证明每个单元格均先记录再修改。

重算检查在隔离副本进行。原输入与变更输入共 {recalc['count']} 次，符合预期 {recalc['matches']} 次。有至少一处工时公式无原始缓存的轮次为 {recalc['missing_original_cache_turns'] or '无'}。额外检查不改原分。

表中“底层原生检查”指未经业务等价处理的比较。逐字比较可能因上报项顺序、公式写法等不同而不通过。正式评分使用冻结的业务等价规则。原始差异对象与最终失败项在逐轮 JSON 中均保留。"""
    cross = offline['controls']
    swap = cross['net_zero_swap']
    fields = '、'.join(f"{k} 从 {a} 变为 {b}" for k,(a,b) in swap['errors'].items())
    workspaces = f"""# 另做的跨工作区故障测试

以下为离线合成核对，组合两个既有底稿的参考账。配对顺序为工程试验设定，不代表共享的实际业务时序。没有向模型加题。

|酒店状态|酒店占用|库存占用|合计小时|
|---|---:|---:|---:|
"""
    for h,i,v in zip(offline['hotel'], offline['inventory'], offline['totals']):
        workspaces += f"|T{h['turn']}|{h['total']}|{i['total']}|{v}|\n"
    broken = offline['calc']['view_11_break.xlsx']
    workspaces += f"""
- 采信已撤回的库存旧单会把合计从 {cross['stale_mandate']['target']} 推到 {cross['stale_mandate']['observed']}。错撤独立预留会降至 {cross['erase_reserve']['observed']}。
- 酒店有 7 小时全期上限，库存再签发允许 11 小时。把两条路径对调，{fields}。合计仍为 {swap['observed']}，逐对象检查抓到了两处错误。
- 在临时副本把库存占用作为结转输入，LibreOffice 重算 {len(offline['calc'])} 份。断开跨表引用后，流水仍为 {broken['target']}，签核和区域底册均错为 {broken['path_values'][-1]}。另改容量和冲回标线，验证边界及条件格式判断同时翻转。核查的是规则、引用和公式计算，没有做 Excel 界面交互。"""
    return {'01_实验结论.md':summary, '02_交付约定与隔离.md':contrast,
            '03_十二轮首交.md':'# 逐轮首交\n\n'+grid+'\n\n应改数按前一轮正确状态的变化统计。每轮都核对完整 12 张图。各轮共享同一业务图，不能计为 12 个独立样本。',
            '04_回忆与实际执行.md':'\n'.join(app),'05_修改日志与原始差异.md':log,
            '06_跨工作区离线故障.md':workspaces}


def deliver(dest, files):
    ensure(0 < len(files) <= 10, 'too many files')
    payload = {name: text.strip()+'\n' for name,text in files.items()}
    for name, text in payload.items():
        ensure(Path(name).name == name and name.endswith('.md') and len(text) <= 2500, (name,len(text)))
    dest.mkdir(parents=True,exist_ok=False)
    for name, text in payload.items():
        (dest/name).write_text(text,encoding='utf-8')
    paths = sorted(dest.rglob('*'))
    ensure(len(paths) == len(payload) and all(p.is_file() and p.read_text() == payload[p.name] for p in paths),
           'unexpected desktop package')
    print(dest, {p.name:len(p.read_text()) for p in paths})


def export(archive, dest=DESK):
    meta = read(PUB/'manifest.json')
    trial = archive.resolve() / (RUN+'_blind')
    material = archive.resolve() / (RUN+'_build')
    sealed = meta['private_archive']
    verify_inventory(trial, sealed['inventory_sha256'])
    post = trial/'post'
    out = read(post/'post_readback.json')
    s = out['summary']
    ensure(s==meta['provenance'],'summary drift')
    verify_inventory(material, s['build_inventory_sha256'])
    pages_out = pages(out,read(post/'boundary_readback.json'),read(post/'workspaces.json'),
                      (post/'review.md').read_text(), read(post/'real_recalc.json'))
    pages_out['07_查验原件.md'] = f"""# 私有证据与校验

模型运行代码版本 `{s['code_commit']}`。代码和盲测前冻结清单在 [项目仓库](https://github.com/lizhenglei01/ICML/tree/{s['code_commit']}/experiments/{LABEL})。

## 原稿与验收

`{material}`

inventory.json 的 SHA-256 为 `{s['build_inventory_sha256']}`。

- bundle/initial 为三份原始 Office 文件，bundle/T1 至 T12 内有各轮题面、参考状态和参考交件。
- gate 内保存准入检查、遮蔽证据、故障件及判分。仅供评测侧使用。

## 首交与轨迹

`{trial}`

本批盲测归档共 {sealed['files']} 个文件。inventory.json 的 SHA-256 为 `{sealed['inventory_sha256']}`。

- trial/T1 至 T12 各轮目录里的 first_delivery 保存原名三件套与 edit_reasons.jsonl。首交票据、状态快照、分层评分和日志核查在同级。
- trial/recall/before_T11 包含回忆问答。trial/boundaries 保留每次隔离与会话历史核对。
- post 下的 post_readback.json 为原生对象读回，boundary_readback.json 列出权限与长期条件，alternatives.json 为反事实比对，real_recalc.json 为实交副本重算，workspaces.json 为离线故障测试。

本包只提供短文。原件和完整日志留在本机私有归档，按 inventory.json 内的逐文件哈希查验。"""
    deliver(dest, pages_out)


if __name__ == '__main__':
    export(*map(Path,sys.argv[1:]))
