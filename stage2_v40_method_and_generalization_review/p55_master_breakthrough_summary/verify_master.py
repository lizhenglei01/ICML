"""Read-only archive. Earlier batches use the signed-off log."""
from pathlib import Path
import csv,io,json,re,sys,hashlib,os
D=Path(__file__).resolve().parent
R=D.parent
assert __debug__
def file(i,p):
    a=list(R.glob(f'p{i}_*/{p}'))
    assert len(a)==1,a
    return a[0]
def rows(i,p):
    return list(csv.DictReader(file(i,p).read_text(encoding='utf-8-sig').splitlines()))
def rep(i):
    return file(i,('p15_ready/' if i in (16,20,22,26,31) else 'live_ready/' if i==52 else '')+{35:'p35_live3_report.md',49:'p49_live4_report.md',41:'p41_live_report.md'}.get(i,'*report.md'))
def table(s,n=0):
    return [[v.strip() for v in l.strip('|').split('|')] for l in re.findall(r'(?m)(?:^\|[^\n]+\n?)+',s)[n].splitlines()[2:]]
def ratio(a,b):return f'{a}/{b}'
def sums(seq):
    x,y=zip(*(map(int,t.split('/')) for t in seq))
    return ratio(sum(x),sum(y))
def rate(vals):
    a=list(vals)
    return ratio(sum(a),len(a)) if a else 'NA'
out={}
def emit(name,header,lines):
    f=io.StringIO()
    w=csv.writer(f,lineterminator='\n')
    w.writerow(header.split())
    for l in lines:
        assert len(l)==len(header.split()),l
        w.writerow(l)
    out[name+'.csv']=f.getvalue()
batches=[14,16,*range(18,40),49,52,54]
S={i:rep(i).read_text().replace('**','') for i in [49,52,54,41,42,44,47,48,50]}
def line(i,p):return next(x for x in S[i].splitlines() if x.startswith(p))
ce='ce583ebd'
x=table(S[47],3)[0]
proof={'E19':('偿债不超本金',line(42,'期初本金'),42),'B7_038':('偿债不超本金',line(41,'B7_038 全部').split('其余')[0],41),'E09':('摊销不超账面净值',line(41,'E09 五格').split('另两格')[0],41),'G010':('两笔债务余额非负',line(50,'- G010 的'),50),'E06':('当期扣减不超可用余额',line(50,'- E06 的'),50),ce:('股利不低于零且不超正盈余',f'目标资本率 {x[0]}，Valuation!D62 为 {x[1]}，D64 应为 {x[2]}，退化后为 {x[3]}，D65 应留 {x[4]}',47)}
mit=list(proof)[:-1]
A,L='gpt-6.3-astra','gpt-6-luna'
data={}
def add(k,v):
    assert k not in data or data[k][:3]==v[:3],(k,v,data.get(k))
    data[k]=v
for d in rows(53,'comparison.csv'):
    add((d['model'],d['book'],d['arm'],int(d['round'])),tuple(int(d[k]) for k in ['isolated','integrated','outside'])+(d['source'],))
cross={}
for d in rows(51,'slots45.csv'):
    k=(A,d['book'],d['arm'],int(d['round']))
    assert data[k][:3]==(d['passed']=='True',d['full']=='True',int(d['outside'])),k
    cross[k]=d
assert len(cross)==len(mit)*9
for b in mit:
    assert len({v['input_sha256'] for (_,book,a,r),v in cross.items() if book==b and a!='easy'})==1
    assert len({v['prompt_sha256'] for (_,book,a,r),v in cross.items() if book==b and a!='hint'})==1
for n in [1,4,5]:
    for v in table(S[47],n):
        arm,r=v[0].rsplit('_r',1)
        if arm=='easy':continue
        k=A,ce,arm.replace('_clean',''),int(r)
        assert data[k][:3]==('通过' in v[2],v[5]=='通过',int(v[4])),k
P=file(53,'comparison.csv').parent
for name,d in json.loads((P/'scores.json').read_text()).items():
    b,a,r=name.split('.')[0].rsplit('_',2)
    assert d['sha256']==d['post_sha256']
    add((L,b,a,int(r[1:])),(int(not d['isolated_target_failure']),int(d['integrated_pass']),d['outside_edit_count'],name))
def group(a,books=proof,m=A):
    return [v for (model,b,arm,r),v in sorted(data.items()) if model==m and arm==a and b in books]
def result(a,books=proof,m=A,j=0):return rate(v[j] for v in group(a,books,m))
def edits(a,books=proof):return sum(v[2] for v in group(a,books))
master=[]
for b,(rule,witness,i) in proof.items():
    for a in ('hard','easy','hint'):
        for m in (A,L):
            g=group(a,[b],m)
            if m==A:assert len(g)==3
            vals=[data.get((m,b,a,r),['NA']*4) for r in (1,2,3)]
            master.append(['SB2V' if b==ce else 'MIT',b,'native_guard',m,'high','easy_clean' if b==ce and a=='easy' else a,result(a,[b],m),result(a,[b],m,1),sum(v[2] for v in g) if g else 'NA',*[x for v in vals for x in v],rule,witness,rep(i).name])
from collections import Counter
slots=rows(56,'slots12.csv')
assert len(slots)==len({(v['book'],v['arm']) for v in slots})==12
missing=Counter()
availability=[]
for v in slots:
    b,a=v['book'],v['arm']
    ok=bool(v['submission_sha256'])
    fields=[v['deepseek_'+k] for k in ('isolated','integrated','outside')]
    if not ok:
        assert fields==['']*3
        missing[v['status']]+=1
    else:
        scorefile=file(56,'scores.json')
        z=json.loads(scorefile.read_text())[b+'_'+a+'_r1.score.json']
        assert z['sha256']==z['post_sha256']==v['submission_sha256']
        assert [int(t) for t in fields]==[not z['isolated_target_failure'],z['integrated_pass'],z['outside_edit_count']]
        assert int(v['unchanged'])==z['unchanged']==int(v['target_count'])
        valid=v
        rule,witness,i=proof[b]
        master.append(['SB2V' if b==ce else 'MIT',b,'native_guard','DeepSeek','NA',a,fields[0]+'/1',fields[1]+'/1',fields[2],*fields,'P56/slots12.csv',*['NA']*8,rule,witness,rep(i).name])
    availability.append([b,a,int(ok),v['status'],*(fields if ok else ['NA']*3),v['unchanged'] or 'NA',v['target_count'] if ok else 'NA'])
assert missing=={'HTTP 402':5,'HTTP 429':5,'IncompleteRead':1}
emit('deepseek_availability','book arm submitted status isolated integrated outside unchanged targets',availability)
summary=f"P56 DeepSeek 有效交卷 {ratio(len(slots)-sum(missing.values()),len(slots))}，仅 {valid['book']} Hard 漏修 {valid['unchanged']}/{valid['target_count']} 格，组外改动 {valid['deepseek_outside']} 格。其余 {sum(missing.values())} 槽为接口中断（"+'、'.join(f'{k} × {n}' for k,n in sorted(missing.items()))+"），均记 NA，不计入模型失败率。仅一份有效交卷，无法比较整体能力。"
emit('master_breakthrough_table','origin book construction_type model effort arm isolated_pass integrated_pass outside_sum '+' '.join(f'r{r}_{c}' for r in (1,2,3) for c in ('isolated','integrated','outside','source'))+' invariant stress_witness witness_source',master)
for v in table(S[47]):assert v[3]==result(v[0].lower().replace('_clean',''),[ce])
controls=[]
for a,books,label in [('easy',mit,'MIT'),('easy',mit[:3],'MIT 单块'),('easy',mit[3:],'MIT 联合'),('easy',[ce],'SB2V Easy_Clean'),('hint',proof,'全部'),('hint',mit,'MIT'),('hint',[ce],'SB2V')]:
    controls.append([a,label,'hard',result('hard',books),edits('hard',books),a,result(a,books),edits(a,books),'首交轮次，组外按格次累计','P51 slots45.csv + P47 + P53 comparison.csv'])
for v in table(S[48]):
    controls.append(['siblings',v[0],'单拆',rate([v[1]=='通过']),'NA','全拆原目标',rate([v[2]=='通过']),v[5],'全拆同时增加错误数，联合'+v[4],rep(48).name])
T={i:table(s) for i,s in S.items() if i in batches}
scan=table(file(49,'p49_scan_report.md').read_text())
binary=[v for v in scan if re.fullmatch(r'=[A-Z]+\d+-[A-Z]+\d+',v[2])]
assert sums(v[4] for v in T[49])==ratio(len(scan),len(scan))
def boundary(i,name,res,note):
    controls.append(['boundary',name,'NA','NA','NA','隔离',res,'NA',note,rep(i).name])
boundary(49,'二元减法',rate(next(w[3]=='通过' for w in T[49] if w[0]==v[0] or w[0]==v[0].rsplit('_',1)[0]+'_joint') for v in binary),'按退化首式筛选，排除一元负号')
boundary(49,'B4_012',next(v[4] for v in T[49] if v[0]=='B4_012'),'显式检查，'+next(v[2] for v in scan if v[0]=='B4_012'))
for b in ['B6_021_1','E13_joint']:
    z=[v for v in T[52] if v[0].startswith(b+'_')]
    boundary(52,b,rate(v[2]=='PASS' for v in z),('同页邻列' if b.startswith('B') else '显式检查')+'，块次 '+sums(v[3] for v in z))
semi=table(S[54],1)
for a in ['hard','easy']:boundary(54,a,rate('通过' in v[1] for v in semi if v[0].endswith('_'+a)),'semi_synthetic_cross_sheet_guard，单列')
emit('causal_and_boundary_controls','factor sample baseline baseline_pass baseline_outside treatment treatment_pass treatment_outside interpretation source',controls)
def extract(i,p):
    return re.search(p.replace('@',r'(\d+/\d+)'),S[i])[1]
def frac(i,j,val='true'):return rate(v[j].lower()==val for v in T[i])
def total(s):return int(s.split('/')[1])
def count(i,f,k):return len({r[k] for r in rows(i,f)})
log=[]
def rec(i,score,note,unit='功能首交',n=None):
    n=n or len(T[i])
    log.append([f'P{i}',S[i].splitlines()[0].strip('# '),n,score if '隔离' in unit else 'NA',score,unit,note,str(rep(i).relative_to(R))])
log=list(csv.reader((D/'falsification_log.csv').read_text().splitlines()))[1:-3]
rec(49,sums(v[4] for v in T[49]),'含一元负号，二元减法 '+controls[10][6],'隔离组')
rec(52,frac(52,2,'pass'),'同页邻列与显式检查均通过','隔离首交',len({v[0].rsplit('_',1)[0] for v in T[52]}))
rec(54,rate('通过' in v[1] for v in semi),'semi_synthetic_cross_sheet_guard，外挂附表不并入原生','隔离首交',len(T[54]))

log.sort()
assert [r[0] for r in log]==[f"P{i}" for i in batches]
emit('falsification_log','batch form workbooks isolated_pass observed_ratio metric conclusion source',log)
for d in rows(53,'hard_stability.csv'):
    for m,alias in [(A,'astra'),(L,'luna')]:
        for r in (1,2,3):assert int(d[f'{alias}_r{r}'])==data[m,d['book'],'hard',r][0]
assert len(group('hard',proof,L))==len(group('hard'))
def density(i,k,f):
    ids={r[k] for r in rows(i,'inventory.csv')}
    cand=[r for r in rows(i,f) if r.get('reason')=='PASS' or r.get('group')=='pure']
    eligible={r[k] for r in cand}
    across={r[k] for r in cand if r.get('cross')=='1' or '!' in r.get('folded','')}
    assert across<=eligible<=ids
    return f'{len(eligible)}/{len(ids)}（{len(eligible)/len(ids):.2%}），其中跨页 {len(across)}/{len(ids)}'
def row(b):
    return '|'+ '|'.join([b,*[result(a,[b]) for a in ('hard','easy','hint')],result('hint',[b],A,1),result('hard',[b],L),str(edits('hard',[b]))+' → '+str(edits('hint',[b]))])+'|'
def cr(j):return controls[j][6]
def change(j):return controls[j][3]+' → '+cr(j)
def score(i):return next(v[4] for v in log if v[0]==f'P{i}')
report=f"""# 早报 · 直接引用掩盖了什么

**基线算得对，可能只是还没碰到上限。** 在按漏修筛出的 {len(proof)} 份原生底稿中，Astra High 无提示时修对 {result('hard')}，加一句边界提示后修对 {result('hint')}。保留全部编辑再核对目标，提示组通过 {result('hint',proof,A,1)}。原生指原表已有边界公式，退化错误由实验注入。

|底稿|Hard|Easy|Hint|Hint 整卷目标|Luna Hard|Astra 组外格次 Hard → Hint|
|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(map(row,proof))}

默认按隔离目标计，分母为独立首交次数。整卷目标保留附带编辑，不代表整本无错。联合目标须全部通过。外部股利题 Easy 只用 Easy_Clean，排除历史资本异常的 H46 版。

## 验收六问（按本次任务的证据主题归纳）

**一、漏掉的是什么？** 原来要比较两项再取较小值，退化后直接取计划额。E19 的例子最清楚。{proof['E19'][1]} 同类风险还有摊销超额和股利超发。各簿压力见证见主表，见证描述注错机制，不代表每轮提交均有该偏差。

**二、让错误在基线出现有用吗？** 保持题面和退化公式，调高计划或政策输入。MIT 为 {change(0)}，其中单块 {change(1)}，联合块 {change(2)}。外部股利题 {change(3)}，可见性并非充分条件。

**三、提示能救回多少，付出什么代价？** 同输入改提示，MIT 组外编辑 {edits('hard',mit)} → {edits('hint',mit)} 格次，其中 E09 提示组占 {edits('hint',['E09'])} 格次。组外编辑量不能直接当作误改数。{line(47,'五期股利上下限修复率')}

**四、可照抄的同类公式有帮助吗？** P48 单拆到全拆，{'，'.join(c[1]+' '+change(j) for j,c in enumerate(controls) if c[0]=='siblings')}。去除模板同时增加了错误数量，尚不能把变化完全归给模板。

**五、边界在哪？** P49 共 {score(49)} 组通过，其中二元减法 {cr(10)}，B4_012 一元负号带检查 {cr(11)}。P52 同页邻列 B6_021_1 为 {cr(12)}，显式检查 E13_joint 为 {cr(13)}。P54 新增附表 Hard {cr(14)}、Easy {cr(15)}，construction_type=semi_synthetic_cross_sheet_guard，单独统计。跨页本身不足以预测漏修，ce583ebd 的直接引用也在同页。

**六、跨模型能复现吗，能外推吗？** P53 含扩展轮，Luna High 的 Hard 为 {result('hard',proof,L)}，MIT Easy 为 {result('easy',mit,L)}，外部 Hint 为 {result('hint',[ce],L)}。后两项每簿仅一轮，缺测记 NA。{summary}按漏修选样并重复使用相同底稿，不能估计全库失败率或比较模型总体水平。

## 扫描与反例

按 P41 家族和 P43 文件哈希去重，合格纯引用覆盖 MIT {density(41,'family','pure_ref_candidates.csv')}；SB2V {density(43,'sha256','sb2v_pure_ref_candidates.csv')}。这是扫描规则的命中率，包含同页与带负号引用。P41 清单不含 E19。

证伪日志保留 {len(log)} 批。P34 官方 {next(v[6].split('，')[0].split()[-1] for v in log if v[0]=='P34')}、隔离 {score(34)}，P38 按组 {score(38)}。没有独立隔离评分的批次保留原口径，不跨单位合并。主表逐轮列出来源、隔离和整卷结果，控制表按格次计数。离线运行 python3 -B verify_master.py 即可从封存文件重建并比对。
"""
out['morning_breakthrough_report.md']=report
assert not sys.argv[1:]
for name,s in out.items():assert (D/name).read_bytes()==s.encode(),name
import subprocess
subprocess.run([sys.executable,'-B',str(R/'audit_v13.py')],check=True)
