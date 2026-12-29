"""Offline recoverability audit. No workbook edits or model clients."""
from pathlib import Path
import csv, io, json, re, hashlib
from collections import Counter

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent
TIERS = ('Tier1A','Tier1B','Tier2','Tier3')
GUARDS = ('G1','G2','G5')

def file(pattern):
    path, = ROOT.glob(pattern)
    return path

def read(pattern):
    return list(csv.DictReader(file(pattern).read_text(encoding='utf-8-sig').splitlines(keepends=True)))

def data(pattern):
    return json.loads(file(pattern).read_bytes())

def encode(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, rows[0], lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode('utf-8-sig')

def tax_text(book):
    index = data('p97_*/index/'+book)
    pattern = (r'(?:no |not |zero |without |ignore|exclud|non.?refundable).{0,28}'
               r'(?:refund|tax benefit|tax credit|deferred tax|loss carry|NOL)|'
               r'(?:tax|refund).{0,40}(?:floor|non.negative|MAX\(0|no refund|positive only|if positive|never negative)|'
               r'MAX stops negative tax|\d+% x MAX\(0')
    return {k:v for table in (index[1],index[3]) for k,v in table.items()
            if re.search(pattern,str(v),re.I)}

def classify(book, code, label, target, quote):
    hard = '核对基线与冻结压力下全组数值、守恒约束及零错误，接受等价公式'
    policy = '仅按已声明政策或冻结参考口径单列，禁止推断唯一解'
    if code.startswith('S'):
        return 'Tier1B','原文与注入公式冲突，见原文及坐标','依照原表语义，等价表达不限','恢复文字规则并核对全组金标值、检查项与原文完整性',quote
    if code=='F1':
        return 'Tier2','零分母触发 #DIV/0!','零或明确不可用标记均可','正常域保真，零分母不报错且返回合理兜底，禁止全域常量',''
    if code in ('F3','missing_abs'):
        return 'Tier2','负基数导致增减方向反转','绝对值分母或 NM 均可','正常域保真，负基数方向正确或明确标注无意义，禁止运行错误',''
    if code=='F2':
        return 'Tier2','原条件聚合与无条件聚合跨零分叉','Price to Earning 未明写仅正数，筛选口径不可由标签唯一推出','按冻结正值样本集合验证行为，另报剔除 F2 敏感性','Profit & Loss!G25 '+data('p97_*/index/'+book)[1]['Profit & Loss!G25']
    name = label.strip().lower()
    if code=='P70_B':
        return 'Tier3','余额存在透支见证','单期请求与固定合同比例不能区分，压力是否合法依合同而定',policy,''
    for pattern,basis in [
        ('^ppe$|intangibles','折旧或摊销不得超过剩余账面价值'),
        ('^subset$|current portion','分项不得超过总额'),
        ('warranty','滚动索赔窗口不得越过可用期数'),
        ('mat credit','抵扣额不得超过期初可用抵免余额'),
        ('cash and cash equivalents|cash available|sweep available','可用现金非负下限'),
        ('^debt$|amorti[sz]|repay|draw|paydown|sweep|principal|debt balance','债务滚存、授信额度或清扫可用额约束')]:
        if re.search(pattern,name):
            note = '只认约束行为，不限定函数形式'
            return 'Tier1A',basis,note,hard,''
    if 'dividend' in name:
        note = ('含盈余与留存收益取小，分配政策仍需指定' if name=='dividends paid'
                else '只验证股利方向，未验证完整可分配盈余上限')
        return 'Tier3','股利分配政策',note,policy,''
    if 'super provision' in name:
        return 'Tier3','养老金计提','计提基数依政策而定',policy,''
    if re.search('tax|impuestos|formula:',name):
        evidence = tax_text(book)
        sheet, cell = target.rsplit('!',1)
        def applies(addr,text):
            tab, pos = addr.rsplit('!',1)
            same_row = re.sub('[A-Z$]','',pos)==re.sub('[A-Z$]','',cell)
            return tab==sheet and ((same_row and 'MAX(0' in text) or
                ('cash tax' in name and 'cash tax is floored at zero' in text.lower()))
        exact = {k:v for k,v in evidence.items() if applies(k,v)}
        cited = json.dumps(exact or evidence,ensure_ascii=False,sort_keys=True) if evidence else ''
        if exact:
            return 'Tier1B','同页明示税额零下限','仅升级适用行，仍归机制一',hard,cited
        return 'Tier3','税费或税收利益口径','未确认适用的明文零下限；无亏损结转本身不能排除退税或递延收益',policy,cited
    assert re.search('anchor|renter investments|benchmark rate',name), name
    return 'Tier3','补贴资格、投资或合同利率约定','依赖政策参数，未按物理守恒准入',policy,''

def collect():
    books = {x['family']:x for x in read('p76_*/corpus303_eligibility.csv') if x['eligible']=='1'}
    assert len(books)==len({x['sha256'] for x in books.values()})==153
    groups=[]
    def add(book, sha, path, code, label, target, scope, original, variant, source, quote=''):
        row=books[book]
        assert sha==row['sha256']
        tier,basis,note,rule,citation=classify(book,code,label,target,quote)
        groups.append(dict(candidate_id=f'C{len(groups)+1:03}',workbook=book,subset=row['subset'],
            sha256=sha,path=path,mechanism='M2' if code.startswith('S') else 'M1',family=code,
            label=label,target=target,scope=scope,original=original,variant=variant,tier=tier,
            evidence_basis=basis,ambiguity_note=note,recommended_scoring_rule=rule,
            text_evidence=citation,source=source))
    for i,x in enumerate(read('p65_*/p65_candidates.csv'),1):
        if x['family'] in books and x['group'][:2] in GUARDS:
            add(x['family'],x['sha256'],'A',x['group'][:2],x['label'],x['cell'],
                ';'.join(json.loads(x['edits'])),x['native'],x['fold'],f'P65/p65_candidates.csv#{i}')
    for x in read('p63_*/heldout10_native_coverage.csv'):
        if x['covered']=='1':
            for j,g in enumerate(json.loads(x['evidence'])):
                if g['group'][:2] in GUARDS:
                    add(x['family'],x['sha256'],'A',g['group'][:2],'Tax',g['start'],
                        ';'.join(data('/'.join(('p63_*','live_ready','private',''))+x['sha256'][:8]+'/spec.json')['edits']),g['original'],g['folded'],f"P63/{x['family']}/evidence[{j}]")
    for b,x in books.items():
        if x['P68_strict']=='1':
            src='passed/'+b+'/gate.json'
            g=data('p76_*/'+src)
            t=next(iter(g['targets']))
            gold,orig=g['targets'][t]
            add(b,g['source'],'B','P68_'+g['typ'],g['typ'],t,';'.join(g['targets']),orig,gold,'P76/'+src)
        if x['P70_BCD']=='1':
            src='evidence/'+b+'/spec.json'
            g=data('p76_*/'+src)
            t=next(iter(g['edits']))
            add(b,g['source'],'B','P70_'+g['group'],g['label'],t,';'.join(g['edits']),g['edits'][t],'','P76/'+src)
    for path in 'AB':
        assert {g['workbook'] for g in groups if g['path']==path}=={b for b,r in books.items() if r[path]=='1'}
    for path in 'AB':
        pattern=f'p87_*/p87_path{path}*.csv'
        for i,x in enumerate(read(pattern),1):
            if x['accepted']=='1':
                add(x['workbook'],x['sha256'],path,x['mechanism'],x['label'],x['target'],
                    x['scope'],x['original'],x['variant'],f'P87/{file(pattern).name}#{i}')
    for i,x in enumerate(read('p97_*/p97_candidates.csv'),1):
        assert x['checks_intact']=='1' and x['orphan_inputs_created']=='0'
        add(x['workbook'],x['original_sha256'],'A',x['subtype'],x['evidence_type'],x['target_range'],
            x['target_range'],x['orig_formula'],x['mutated_formula'],f'P97/p97_candidates.csv#{i}',
            x['text_evidence_cell']+' '+x['text_evidence_verbatim'])
    return books,groups

def history(groups):
    """Link historical unhinted first submissions by tested group, never by workbook best tier."""
    live=[]
    def link(src,b,p,f,passed,addr=''):
        matches=[x for x in groups if x['workbook']==b and x['path']==p and x['family'].startswith(f)
                 and (not addr or addr==x['target'] or addr in x['scope'].split(';'))]
        assert matches and len({x['tier'] for x in matches})==1,(src,b,f,addr)
        live.append(dict(source=src,workbook=b,path=p,family=f,tier=matches[0]['tier'],
                         isolated_pass=int(passed),target_or_channel=addr or f,
                         related_candidates=';'.join(x['candidate_id'] for x in matches)))
    def table(n):
        pattern=f'p{n}_*/'+('live_ready/' if n==58 else '')+'*report*.md'
        for line in file(pattern).read_text().splitlines():
            if line.startswith('|'):
                yield [s.strip().strip('`') for s in line.strip('|').split('|')]
    for x in read('p55_*/master_breakthrough_table.csv'):
        if x['arm']=='hard' and 'astra' in x['model'] and x['book']!='E19':
            link('P55',x['book'],'A','G5' if '股利' in x['invariant'] else 'G1',x['r1_isolated']=='1')
    for r in table(58):
        if r[0]=='G2':
            link('P58',r[1],'A','G' if r[1]=='V03' else 'G2',r[3]=='通过')
    for r in table(62):
        if re.search(r' \((MIT|SB2V)\)',r[0]) and 'B7_037' not in r[0]:
            link('P62',r[0].split()[0],'A','G',r[-3]=='通过',r[2])
    for r in table(63):
        if r[1]=='G2': link('P63',r[0],'A','G2',r[4]=='通过')
    for r in table(65):
        if r[1] in GUARDS and r[0]!='736ef263' and r[2] in ('打穿','通过'):
            link('P65',r[0],'A',r[1],r[2]=='通过')
    report=file('p70_*/*report*.md').read_text()
    line,=[s for s in report.splitlines() if s.startswith('- 77586583，')]
    link('P70','77586583','B','P70_B','隔离判定为通过' in line)
    for r in table(75):
        if len(r)==5 and re.fullmatch(r'\d/3',r[1]):
            assert r[1]=='0/3'
            link('P75',r[0],'B','P68_',False)
    for r in table(79):
        if r[1] in GUARDS: link('P79',r[0],'A',r[1],r[3]=='通过',r[2])
    for n in (84,85,91):
        for x in read(f'p{n}_*/p{n}_results.csv'):
            if n==85:
                link('P85',x['family'],'B',x['p68_or_p70'][:3],x['isolated_pass']=='1',x['target'])
            elif x['family']!='F4':
                native=x['family']=='B'
                link(f'P{n}',x['workbook'],'B' if native else 'A','missing_abs' if native else x['family'],
                     x['isolated_pass']=='1',x['target'])
    for x in read('p99b_*/p99b_results.csv'):
        link('P99b',x['workbook'],'A',x['subtype'],x['isolated']=='True',x['target'])
    return live

CHANNELS = {'all':('两路径并集','',''), 'A':('纯注入 A','A',''),
            'A_M1':('A 机制一','A','M1'),'A_M2':('A 机制二','A','M2'),
            'B':('原表 B（机制一）','B',''),'M1':('机制一并集','','M1')}

def select(rows,key):
    _,p,m=CHANNELS[key]
    return [x for x in rows if (not p or x['path']==p) and (not m or x['mechanism']==m)]

def count(rows):
    return len({x['workbook'] for x in rows})

def best(rows):
    return min((x['tier'] for x in rows),default='')

def summary(books,groups):
    result=[]
    for b,r in sorted(books.items()):
        rows=[x for x in groups if x['workbook']==b]
        out=dict(workbook=b,subset=r['subset'],sha256=r['sha256'],candidate_count=len(rows),
                 highest_tier=best(rows),candidate_ids=';'.join(x['candidate_id'] for x in rows))
        for key in CHANNELS:
            part=select(rows,key)
            out[key+'_highest']=best(part)
            for tier in TIERS:
                out[key+'_'+tier]=int(any(x['tier']==tier for x in part))
        result.append(out)
    return result

def rate(n,d):
    return f'{n}/{d} ({100*n/d:.1f}%)' if d else '—'

def funnel(rows,d):
    return [rate(count([x for x in rows if x['tier'] in TIERS[:k]]),d) for k in (4,3,2)]

def report(books,g,live):
    steps=funnel(g,len(books))
    lines=['# P100 可修复依据门控','',
           '全部合格模型按源文件 SHA-256 去重。不限依据、排除政策依赖、仅保留守恒约束或原文明示规则三个口径依次为 **'+' → '.join(steps)+'**。覆盖表示至少有一组符合条件，不能推断模型一定漏修。','',
           '|模型池|候选来源|不限层级|Tier 1 + 2|仅 Tier 1|','|---|---|---:|---:|---:|']
    for subset,d in [('',153),('MIT_holdout',10),('SB2V_FinModel',14)]:
        assert sum(not subset or r['subset']==subset for r in books.values())==d
        pool=[x for x in g if not subset or x['subset']==subset]
        for key,(name,_,_) in CHANNELS.items():
            lines.append('|'+ '|'.join([subset or '全池',name]+funnel(select(pool,key),d))+'|')
    lines+=['','## 候选证据与分级','',
            'P76 中的护栏回溯至 P65 和 P63，合计 143 条。原表有 8 条 P68 和 10 条 P70 证据，B7_038 同时命中两个通道。P87 增加 20 条 F1–F3 和 13 条原生缺 ABS。P97 提供 48 个通过检查且零新增孤儿输入的文字规则改写包，涉及 191 格、32 簿。机制一 65 簿与机制二重合 17 簿，机制二净增 15 簿。','',
            '下表每格为候选记录数 / 去重簿数。保留冻结清单中的整组、子范围与不同压力见证，242 条记录不代表 242 个独立样本。各列和各层可重叠。工作簿表按 1A、1B、2、3 顺序展示首个命中，并保留各通道所有层级标志。空白表示无候选。','',
            '|层级|注入 A 机制一|注入 A 机制二|原表 B|合计|','|---|---:|---:|---:|---:|']
    for t in TIERS+('全部',):
        rows=[x for x in g if t=='全部' or x['tier']==t]
        cells=[select(rows,k) for k in ('A_M1','A_M2','B','all')]
        lines.append('|'+t+'|'+'|'.join(f'{len(c)} / {count(c)}' for c in cells)+'|')
    lines+=['',
        '- **1A** 依据滚存余额、可用现金、授信、子集总额或有效窗口。抵免使用额不能超过期初可用余额。准入指约束明确，等价公式均可。',
        '- **1B** 机制二 S1–S6 的原文与坐标逐组保存在 text_evidence。此类注入可改变默认值，不能并入静默退化结论。机制一另有三处明文税额下限，分别见 G017 Blended!B40、B5_001 DCF!B20 和 B4_016 Operations!C23。仅说明不结转亏损不足以排除税收收益。',
        '- **2** 除零接受合理的零值或不可用标记，负基数接受正确方向或 NM，正常域须保真。B6_022 的 Price to Earning 未指定只取正值，F2 按指定层级保留，不能据此断言筛选口径唯一。',
        '- **3** 缺乏适用明文的税费、养老金、补贴及合同约定单列。方向型股利未验证完整可分配盈余上限。即使含盈余与留存收益取小，分配政策仍需指定。P70_B 两份单期超付依赖合同是否允许改动固定比例，保守归此层。Path B 原表未改，P70 的 variant 留空。','',
        '### 分类敏感性','',
        '|替代假设|Tier 1 + 2|仅 Tier 1|','|---|---:|---:|']
    for name,rows in [('仅承认 P97 的 1B 文字证据',[x for x in g if not (x['tier']=='Tier1B' and x['mechanism']=='M1')]),
                      ('剔除标签不明确的 F2',[x for x in g if x['family']!='F2']),
                      ('若 P70_B 允许改变单期还款比例并按 1A 纳入',[dict(x,tier='Tier1A') if x['family']=='P70_B' else x for x in g])]:
        lines.append('|'+name+'|'+'|'.join(funnel(rows,153)[1:])+'|')
    lines+=['','## 历史 Astra High 无提示首交','',
            '按实际测试目标所在层归类，避免同簿另一组抬高层级。按原报告隔离判定统计，未按 Tier 2 建议的行为等价规则重新打分。每簿可有多个不同目标，样本经过选择，不能外推至全池。','',
            '|层级|来源|实测独立簿|至少漏一次的簿|所有所测目标均漏的簿|漏修槽 / 首交槽|','|---|---|---:|---:|---:|---:|']
    for t in TIERS+('全部',):
        for path in ('A','B',''):
            rows=[x for x in live if (t=='全部' or x['tier']==t) and (not path or x['path']==path)]
            if not rows: continue
            misses=[x for x in rows if not x['isolated_pass']]
            passed=[x for x in rows if x['isolated_pass']]
            lines.append(f'|{t}|{path or "合并"}|{count(rows)}|{count(misses)}|{count(rows)-count(passed)}|{rate(len(misses),len(rows))}|')
    lines+=['','只读来源及首交槽数为 '+'、'.join(f'{k} {n}' for k,n in Counter(x['source'] for x in live).items())+'。P55 取主表 Hard r1，P99b 为文字冲突首测。逐条索引见 p100_historical_live.csv。早期目标按同簿、通道和可用格位匹配，G010、E06 等分组可能不同，V03 按现有护栏分类。匹配不代表不同批次文件逐字节相同。','',
            '仅纳入可匹配的原始无提示首测，排除 Easy、提示干预、复验、其他模型及 P67 半合成驱动。E19、B7_037、736ef263 不在合格分母内，G3/G4、F4 不在本次机制范围内。','',
            '在本目录运行 `python3 -B gate100.py` 重建各表。运行 `python3 -B verify_p100.py` 只读复核。全程无新增模型调用。','']
    return '\n'.join(lines).encode()

def build():
    books,g=collect()
    live=history(g)
    return {'p100_tiered_candidates.csv':encode(g),'p100_workbook_summary.csv':encode(summary(books,g)),
            'p100_historical_live.csv':encode(live),'p100_recoverability_report.md':report(books,g,live)}

if __name__=='__main__':
    for name,blob in build().items():
        (OUT/name).write_bytes(blob)
