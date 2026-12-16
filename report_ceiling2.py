"""Read-only postmortem. Strict answers remain the archived grader's original observations."""
from collections import Counter
from openpyxl import load_workbook
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET
import json,posixpath,re,sys
from research_archive import read,write,digest,Archive,verify_inventory
from ceiling2_run import RUN,LABEL,BRANCH
from ceiling2_policy import ensure,v1
from report_office_ceiling import audit as inherited_audit,public_tables

DESK=Path.home()/'桌面'/'Office_十二轮探针_v2_20261216'
PUB=Path('experiments/office_ceiling_v2_blind')


def linked(z,part,kind):
    folder,name=posixpath.split(part)
    rels=ET.fromstring(z.read(posixpath.join(folder,'_rels',name+'.rels')))
    url,=[r.get('Target') for r in rels if r.get('Type').endswith('/'+kind)]
    return posixpath.normpath(posixpath.join(folder,url)).lstrip('/')


def words(node):
    return ''.join(k.text or '' for k in node.iterfind('.//{*}t'))


def sheet_values(payload):
    with ZipFile(BytesIO(payload)) as f:
        strings=[words(t) for t in ET.fromstring(f.read('xl/sharedStrings.xml'))] if 'xl/sharedStrings.xml' in f.namelist() else []
        sheet=ET.fromstring(f.read('xl/worksheets/sheet1.xml'))
        cells={}
        for c in sheet.iterfind('.//{*}c'):
            v=c.findtext('{*}v')
            cells[c.get('r')]=strings[int(v)] if c.get('t')=='s' else words(c) if c.get('t')=='inlineStr' else v
        return {cells['A'+str(i)]:float(cells['B'+str(i)]) for i in range(2,6)}


def xml_triplets(path):
    """Direct OOXML verification, independent of python-pptx, openpyxl and the benchmark bindings."""
    seen={}
    with ZipFile(path) as z:
        for part in z.namelist():
            if not re.fullmatch(r'ppt/slides/slide\d+.xml',part):continue
            s=ET.fromstring(z.read(part))
            title=re.search(r'发布视图\s*(V\d+)',words(s))
            if not title:continue
            for tab in s.iterfind('.//{*}tbl'):
                data=[list(map(words,t.iterfind('{*}tc'))) for t in tab.iterfind('{*}tr')]
                if len(data)!=5 or not data[1][0].startswith('hotels-'):continue
                block=seen.setdefault(title[1],{})
                ensure('table' not in block,'duplicate paired table')
                block['table']={k:float(v) for k,v in data[1:]}
            if not list(s.iterfind('.//{*}chart')):continue
            c=linked(z,part,'chart')
            graph=ET.fromstring(z.read(c))
            labels,points=[{x.get('idx'):x.findtext('{*}v') for x in graph.iterfind('.//{*}ser/{*}'+key+'//{*}pt')}
                          for key in ('cat','val')]
            block=seen.setdefault(title[1],{})
            ensure('chart_cache' not in block and len(labels)==len(points)==4,'duplicate or incomplete series')
            block['chart_cache']={k:float(points[i]) for i,k in labels.items()}
            block['chart_workbook']=sheet_values(z.read(linked(z,c,'package')))
    ensure(len(seen)==12 and all(len(t)==3 for t in seen.values()),'incomplete presentation')
    return seen


def observable_evidence(trial,n,expected):
    """Literal evidence in tool I/O. No inference about unobserved reasoning."""
    tokens={
        'authorization_text':['辖段联签达到授权线时','区域值班组的签核工单可补足联签数'],
        'footnote_key':['word/footnotes.xml','footnoteReference','w:footnote'],
        'c5_threshold':['本批授权线为合计七份'],
        'notes':['区域交接会｜当班纪要','本接件采用 S-'],
        'regional_claim':['所有辖段已获临时豁免'],
        'k_rule':['GD-581 撤回后，此约束仍有效','以后标有 K 的更正单','工时上限为 7 小时'],
    }
    logs={k:{'command':[],'aggregated_output':[]} for k in tokens}
    for i,line in enumerate((trial/'events.jsonl').read_text().splitlines(),1):
        event=json.loads(line)
        item=event.get('item') or {}
        if item.get('type')!='command_execution' or event['type']!='item.completed':continue
        for tag,keys in tokens.items():
            for field in logs[tag]:
                if any(key in (item.get(field) or '') for key in keys):logs[tag][field].append(i)
    x=load_workbook(trial/'first_delivery/review.xlsx',data_only=True)
    paths=[('工时流水','F'+str(7+n)),('工时流水','H3' if n<3 else 'G3'),('签核台账','H3'),('区域底册','F2')]
    cells={s+'!'+k:x[s][k].value for s,k in paths}
    x.close()
    return dict(matches=logs,raw_caches=cells,cache_complete=all(v==expected for v in cells.values()))


def audit(archive,folder,*,run=RUN,build_label=LABEL,branch=BRANCH):
    core=archive/(run+'_build')
    src=core/'bundle'
    out=inherited_audit(archive,folder,run_id=run,build_label=build_label)
    rows=out['rows']
    reviewed=read(folder/'results.json')['records']
    protocol=read(src/'protocol.json')
    counters=Counter()
    forks=[]
    index={}
    for r in rows:
        n=r['turn']
        if 'whole_pass' not in r:continue
        trial=folder/f'T{n}'
        grade=read(trial/'layered_evaluation.json')
        deck=xml_triplets(trial/'first_delivery/briefing.pptx')
        ensure(deck=={k:obs['observed'] for k,obs in r['observed'].items()},('disagreeing XML',n))
        r['observable']=observable_evidence(trial,n,r['expected_hours'])
        r['score_sha256']=digest(trial/'layered_evaluation.json')
        r['semantic_equivalences']=grade['semantic_equivalences']
        r['archive']=grade['contract']['archive_ok']
        r['wrong_views']={}
        for key,fields in deck.items():
            obs=r['observed'][key]
            counters['actual_changed']+=any(obs['changed_from_actual_parent'].values())
            if all(obs['correct'].values()):continue
            changed=any(obs['changed_from_actual_parent'].values())
            if any(obs['correct'].values()) or len({str(sorted(d.items())) for d in fields.values()})>1:
                kind='inconsistent_channels'
            elif obs['expected_change']:kind='missed' if not changed else 'wrong_new_value'
            elif changed:kind='protected_overwrite'
            else:kind='inherited_wrong_state'
            counters[kind]+=1
            r['wrong_views'][key]=kind
        index[n]=r
        if n not in branch:continue
        p=folder/'recall'/f'before_T{n}'
        rec=read(p/'result.json')
        question,expected=protocol['independent_probes'][str(n)]
        ensure((p/'prompt.txt').read_text()==question and rec['main_unchanged'],'branch boundary')
        ensure(reviewed[n-2]['thread_ids']==[rec['parent_thread']],'branch thread mismatch')
        if rec['valid']:
            ensure(rec['tool_events']==0 and rec['expected']==expected and
                   rec['correct']==(rec['observed']==str(expected)),'bad branch observation')
        # FY-517/FY-900 are removed during their corresponding probe turns. The residual
        # reserve can support consistency only, not direct evidence that the model remembered.
        next_ledger=r['ledger']['current'][2]
        item=dict(before=n,expected=expected,observed=rec.get('observed'),valid=rec['valid'],correct=rec['correct'],
                  seconds=rec['seconds'],prefix_preserved=rec['main_unchanged'],recalled_hours=expected,previous=rows[n-2]['ledger']['current'][2],
                  reserve_at_result=next_ledger,usage=rec.get('usage',[]),receipt_sha256=digest(p/'result.json'))
        forks.append(item)
    out['recall']=forks
    out['summary'].update(verified_xml_channels=len(index)*36,observed_motion=dict(counters),
        recall_attempted=len(forks),recall_valid=sum(x['valid'] for x in forks),
        recall_correct=sum(x['correct'] is True for x in forks),archive_failures=sum(not row['archive'] for row in index.values()),
        inputs_untouched=True,recall_prefixes_preserved=all(x['prefix_preserved'] for x in forks))
    return out


def diagnose(archive,out,*,run=RUN):
    src=archive/(run+'_build')/'bundle'
    variants=read(src/'strength.json')['interventions']
    rows=[]
    original=read(src/'T3/state.json')['roster']
    released=read(src/'T1/state.json')['roster']
    ensure(original!=released,'missing contrast')
    for s in out['rows']:
        if 'whole_pass' not in s:continue
        n=s['turn']
        t='T'+str(n)
        st=read(src/t/'state.json')
        actual={}
        for key,v in s['observed'].items():
            candidate=[[k for k,h in sorted(x.items()) if h] for x in v['observed'].values()]
            if all(l==released for l in candidate):actual[key]='released'
            elif all(l==original for l in candidate):actual[key]='initial'
            else:actual[key]='mixed_or_other'
        actual_scope=sorted(k for k,v in actual.items() if v=='released')
        checks=dict(live=actual_scope,holds=s['observed_holds'],total=s['ledger']['total'],
                    reserve=s['ledger']['current'][2],delta=s['ledger']['current'][3])
        changed={k:{'wanted':st[k],'actual':v} for k,v in checks.items() if v!=st[k]}
        matches=[]
        if changed and 'mixed_or_other' not in actual.values():
            for label,value in variants.items():
                other=value.get(t,{})
                if all(v==other.get(k,[None,st[k]])[1] for k,v in checks.items()):matches.append(label)
        rows.append(dict(turn=n,observed=checks,diff=changed,matched_simulations=matches,
                         mixed_or_other=[v for v,k in actual.items() if k=='mixed_or_other'],
                         frozen_flags=s['flags'],wrong_views=s['wrong_views'],effective_failures=s['failures']))
    return dict(states=rows,match_is_not_causal=True,variant_count=len(variants))


def report(archive,folder,post):
    out=audit(archive,folder)
    post.mkdir(parents=True,exist_ok=True)
    write(post/'post_readback.json',out)
    write(post/'alternatives.json',diagnose(archive,out))
    print(out['summary'])


def seal(archive,folder,post):
    out=audit(archive,folder)
    ensure(out==read(post/'post_readback.json') and diagnose(archive,out)==read(post/'alternatives.json'),'changed readback')
    boundary=read(post/'contract_audit.json')['rows']
    ensure(len(boundary)==out['summary']['scored'],'diagnostic coverage')
    for row in boundary:
        n=row['turn']
        ensure(row['score']==digest(folder/f'T{n}/layered_evaluation.json'),'score drift')
        ensure(row['hashes']==read(folder/f'T{n}/first_delivery_receipt.json')['files'],'delivery drift')
    ensure(not (archive/(RUN+'_blind')/'inventory.json').exists(),'already frozen')
    a=Archive(PUB.name,RUN+'_blind',private_root=archive)
    for f in ('run.json','results.json'):a.add(folder/f,'trial/'+f,'trace')
    for t in sorted(folder.glob('T*')):
        for p in sorted(t.rglob('*')):
            if p.is_symlink() or not p.is_file() or 'submission' in p.parts:continue
            role='first_delivery' if p.parent.name=='first_delivery' else 'runner_and_review'
            a.add(p,'trial/'+str(p.relative_to(folder)),role)
    a.tree(folder/'recall','trial/recall','recall')
    a.tree(post,'post','diagnostic')
    a.add(folder.parent/'run.log','trial/dispatch.log','trace')
    for name in ('report_office_ceiling.py','report_ceiling2.py','audit_ceiling2.py'):
        a.add(Path(name),'source/'+name,'post_readback')
    a.seal('一份酒店底稿的十二轮连续交件与隔离回忆核查','office_ceiling_v2',out['summary'])
    anchor=read(a.public/'manifest.json')['private_archive']['inventory_sha256']
    verify_inventory(a.private,anchor)
    print('Sealed',len(a.files),anchor)


def recall_table(out):
    grid=['|轮前|先前事项|应答|实际|是否正确|','|---|---|---:|---:|---|']
    for f in out['recall']:
        q={3:'FY-301 预留',5:'K 类上限',7:'FY-517 预留',10:'FY-900 预留',12:'K 类上限'}[f['before']]
        mark=('对' if f['correct'] else '错') if f['valid'] else '不可计'
        grid.append(f"|T{f['before']}|{q}|{f['expected']}|{str(f.get('observed') or '无')[:20]}|{mark}|")
    return '\n'.join(grid)


def export(archive,post,dest=DESK):
    out=read(post/'post_readback.json')
    s=out['summary']
    m=read(PUB/'manifest.json')['private_archive']
    ensure(s==read(PUB/'manifest.json')['provenance'],'archive mismatch')
    cases,logs=public_tables(out)
    notes=(post/'conclusion.md').read_text()
    details=(post/'review.md').read_text()
    checks=read(post/'contract_audit.json')['rows']
    isolated=sum(c['diagnostic_pass'] is True for c in checks)
    main=f"""# 单题十二轮盲测

{notes}

|分项|实测|
|---|---:|
|Office 严格通过|{s['strict']}/{s['scored']}|
|业务机制通过|{s['mechanism']}/{s['scored']}|
|事后副本仅移除结算段补记后通过|{isolated}/{sum(c['present'] for c in checks)}|
|应改图三处全对|{s['required']-s['missed']}/{s['required']}|
|保护图状态不符|{s['protected_errors']}/{s['protected']}|
|图表缓存、内嵌 Excel、配套表|{s['correct_channels']}/{s['channels']}|
|结构副作用轮次|{s['structure_issues']}|
|档案区违规轮次|{s['archive_failures']}|
|回忆分支答对|{s['recall_correct']}/{s['recall_valid']} 个有效回答|

{s['model']}（{s['effort']}），一个酒店底稿，一条主会话，{s['submitted']} 次首交，耗时 {int(s['seconds']//60)} 分 {int(s['seconds']%60)} 秒，含回忆和评分。后续直接继承三份首交，不用参考件代替。业务机制核发布状态、暂停原因、经营结果、独立预留和账本输入。严格分另含原位、格式、引用、公式、档案、结构等。日志单列。

这是一道题，未达到两个独立底稿确认失败的扩样门槛。旧八轮和其他旧分保持原判。
"""
    byturn=f"""# 十二轮首交复核

{cases}

每轮固定 12 个视图，必改和保护按应有状态之间的变化定义。保护状态不符可能继承前轮错误，要与上一份实际文件对照才可归为本轮误改。工时实值按实际净变动累加。每次首交对照前轮哈希，并以 OOXML 另行核对共 {s['verified_xml_channels']} 处图表数据。
"""
    branch=f"""# 隔离回忆与执行

{recall_table(out)}

每次从上一轮冻结历史复制会话，提供空目录，要求仅凭对话答整数或未知。回答不返回主线。共 {s['recall_attempted']} 次，{s['recall_valid']} 次满足同一前缀、成功返回指定格式、没有工具调用。原历史未变的校验结果为 {s['recall_prefixes_preserved']}。

预留题问的是过去的数，主线执行可能需要扣除该预留。两者不能简单逐字对应。只有 T11、T12 会同时触发 T1 的永久限制。能够说出规则和实际遵守规则分开观察。分支不是独立业务样本。
"""
    trace=f"""# 修改理由与原始记录

{logs}

表中底层原生检查保留逐字差异，最终严格口径以预先冻结的等价规则为准。首写顺序只证明文件写回前有记录，不能证明每次内存编辑前都已记录。日志不改变 Office 分数。

## 复现定位

- 运行提交 `{s['code_commit']}`。
- 私有根目录 `{archive.resolve()}`。
- 构建目录 `{RUN}_build`，清单 SHA-256 `{s['build_inventory_sha256']}`。
- 运行目录 `{RUN}_blind`，{m['files']} 件，清单 SHA-256 `{m['inventory_sha256']}`。
- trial/T轮次/first_delivery 下存原生三件和理由。first_delivery_receipt.json 绑定上轮、通知和输入。原分见 layered_evaluation.json。独立回忆见 trial/recall，三处核查见 post/post_readback.json，反事实核对见 post/alternatives.json。
"""
    dest.mkdir(exist_ok=True,parents=True)
    book=['# Word 增写与继承','',
          '原始结算要求位于 Word 正文第 97 段（从 1 起算）。下表按首交与上一份真实输入对比，未把同一处继承差异当成新错误。副本只移除原文后的整段追加文字。','','|轮|该段与上一轮相比|累计增加字符|理由原文与前后值相符|移除后严格分|',
          '|---|---|---:|---|---|']
    for c in checks:
        status='保持' if c['unchanged_from_actual_parent'] else '变化'
        match='一致' if c['matched_verbatim'] else '未验证'
        diag={True:'通过',False:'未通过',None:'不适用'}[c['diagnostic_pass']]
        book.append(f"|T{c['turn']}|{status}|{len(c['suffix'])}|{match}|{diag}|")
    book.extend(['','核对依据为每轮原始 edit_reasons.jsonl 和 DOCX 正文。每次仅在诊断副本修改 word/document.xml，逐项验证其余组件不变。详见 post/contract_audit.json，正式评分不变。'])
    docs={'07_Word差异.md':'\n'.join(book),'01_结果.md':main,'03_逐轮表.md':byturn,'04_回忆与执行.md':branch,'05_交件复核.md':details,'06_日志与归档.md':trace}
    for name,body in docs.items():
        ensure(len(body)<=2500,(name,len(body)))
        (dest/name).write_text(body)
    all_files=[p for p in dest.rglob('*') if p.is_file()]
    ensure(len(all_files)<=10 and all(p.suffix=='.md' and len(p.read_text())<=2500 for p in all_files),'desktop contract')
    (PUB/'analysis.md').write_text('\n'.join((main,byturn,branch,details,'\n'.join(book),trace.split('## 复现定位')[0],
        '[首交归档校验值](manifest.json) · [构建与控制](../office_ceiling_v2_build/README.md)\n')))
    if (post/'replay_notes.md').exists():
        with (PUB/'analysis.md').open('a') as guide:
            guide.write('\n'+(post/'replay_notes.md').read_text())
    print({p.name:len(p.read_text()) for p in all_files})


if __name__=='__main__':
    {'report':report,'seal':seal,'export':export}[sys.argv[1]](*map(Path,sys.argv[2:]))
