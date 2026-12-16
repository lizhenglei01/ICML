"""Conditional necessity of the *values* of signed records, at fixed record identity and rank."""
from itertools import combinations
from guidance_material import ensure
from p04c_dual_assets import RECORD, compute
from p04c_precheck import RULES
from ceiling2_policy import WINDOW


def identity(text):
    j,l,r,s,b=RECORD.fullmatch(text).groups()
    return j,l,int(r),s,b


def flipped(reg,indices):
    # The finite value domain is the two codes present on both sides of each pair.
    domain={row[-1] for row in reg['memos'] if row[3]=='双签'}
    ensure(len(domain)==2,'not a binary scope')
    changes=[]
    for i,row in enumerate(reg['memos']):
        if i in indices:
            ensure(row[3]=='双签','draft is not an authorised candidate')
            other,=domain-{row[-1]}
            row=(*row[:-1],other)
        changes.append(row)
    return {**reg,'memos':changes}


def effects(raw,reg,pages):
    selected,baseline=compute(raw,reg)
    table={}
    for view,page in pages.items():
        key=raw['handoff'][view]
        group,count,rank,basis=selected[key]
        latest=max(page['signed'],key=lambda x:identity(x)[2])
        ensure(identity(latest)[2]==rank and identity(latest)[:2]==key,'join mismatch')
        for text in page['signed']:
            i=reg['memos'].index(identity(text))
            changed,alt=compute(raw,flipped(reg,{i}))
            diff={v:dict(frozen=baseline['items'][v],alternative=item)
                  for v,item in alt['items'].items() if item!=baseline['items'][v]}
            ensure(set(diff)<={view},'unexpected coupling')
            ensure(bool(diff) or baseline['total']==alt['total'],'ledger projection')
            table[i]=dict(record=text,view=view,group=group,count=count,latest=(text==latest),
                          is_applicable=(count>=reg['threshold'] and text==latest),
                          effective_basis=basis,alternate_effective_basis=changed[key][-1],
                          affected=diff,alternative_total=alt['total'],changes_delivery=bool(diff))
    ensure(len(table)==24,'signature count')
    ids=sorted(i for i,v in table.items() if v['is_applicable'])
    needed={i for i,v in table.items() if v['changes_delivery']}
    ensure(needed<=set(ids),'non-winning sensitivity')
    # Every subset of eligible winners, including combinations invisible in a one-at-a-time test.
    tested=0
    for size in range(len(ids)+1):
        for positions in combinations(ids,size):
            _,x=compute(raw,flipped(reg,set(positions)),verify=False)
            expected=dict(baseline['items'])
            for i in positions:
                for v,d in table[i]['affected'].items():
                    expected[v]=d['alternative']
            ensure(x['items']==expected and
                   x['total']==baseline['reserve']+sum(v['hours'] for v in expected.values()),'interacting signatures')
            tested+=1
    important={table[i]['record'] for i in needed}
    eligible={table[i]['view'] for i in ids}
    evidence={r for v in eligible for r in pages[v]['signed']}
    links={row['anchor'] for row in pages.values()}
    # Audit that each JC/LX can be resolved to its district, both base rows and
    # the highest current final approval. Never use previous-quarter/draft rows as costs.
    links.update(f'区域底册:{i}' for i in range(6,18))
    for group in {r[0] for r in reg['panel']}:
        rank,i=max((r[2],i) for i,r in enumerate(reg['queue'],6) if
                   r[0]==group and r[1]==WINDOW and r[3]=='终签')
        links.add(f'签核台账:{i}')
    return dict(definition='固定身份、顺序、稿次、签署状态和其余材料，仅在内存中把一条双签记录的口径换成另一种业务口径。若逐图动作、上报编号或工时改变，即为本题决策敏感记录。规则取原8组，连接依据取12个交接锚点、12行辖段基础数和6行各辖段本批最高终签。此口径检验授权链，不证明整题所有证据均已取得。',
                sensitivity='另要求取齐所有过线接件的双签新旧稿以核实稿次。所有可生效最高稿的口径组合另作联合复算。逐条翻转与四份原件均双路径复算，组合检查使用原 Python 路径。',
                caveat='可影响输出不等于读者事前知道应当找哪几条。未改变稿件是否存在、签名和稿次。缺回显不能推断模型未读。',
                signed_checked=len(table),eligible_views=sorted(eligible),sensitive_records=sorted(important),
                supporting_records=sorted(evidence),connector_requirements=sorted(links),
                tested_joint_combinations=tested,unexplained_interactions=0,record_checks=list(table.values()))


def targets(required,effect):
    base=set(RULES)|set(effect['connector_requirements'])
    return {**required,
            'sensitive_values_only':set(RULES)|set(effect['sensitive_records']),
            'decision':base|set(effect['sensitive_records']),
            'all_eligible_versions':base|set(effect['supporting_records'])}
