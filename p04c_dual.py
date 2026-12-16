"""P0-4c stage 2. Offline only. The frozen historical read window is never extended."""
from pathlib import Path
import argparse
import shutil

from guidance_material import ensure
from p04c_material import sources
from p04c_precheck import RULES, summarize, rate
from p04c_dual_gate import FULL, LABEL, RUN, baseline, require_match
from p04c_dual_reads import gate, simulate
from p04c_dual_assets import build
from p04c_dual_dependency import effects, targets
from research_archive import digest, write

FOCUS=('B_low_1','B_low_2','B_low_3','B_med_2')
PROTOCOL=Path('experiments')/LABEL/'protocol.md'
NAME='p0_4c_ab_cd_precheck.json'


def covered(row):
    return row['category'] in ('first','later')


def compare(rows,kind):
    edges={}
    for edge in ('AB','CD','AC','BD'):
        a,b=edge
        groups={k:[] for k in ('both','left_only','right_only','neither','unknown')}
        for name,t in rows.items():
            x,y=(t['arms'][arm][kind] for arm in edge)
            k='unknown' if 'unknown' in (x['category'],y['category']) else {
                (True,True):'both',(False,False):'neither',(True,False):'left_only',
                (False,True):'right_only'}[covered(x),covered(y)]
            groups[k].append(name)
        edges[edge]=dict(left=a,right=b,variable='fact_location' if edge in ('AB','CD') else 'rule_location',
                         paired=groups)
    return edges


def details(trial,arm,sensitive):
    r=trial['arms'][arm]
    rules=r['rules']
    signed=set()
    steps=[]
    for op in trial['operations']:
        got=op['projected'][arm]['signed']
        if got:
            signed.update(got)
            steps.append(op['event_line'])
    return dict(rule_count=len(RULES)-len(rules['missing']),all_rules=covered(rules),
                missing_rules=rules['missing'],signed_count=len(signed),signed_event_lines=steps,
                sensitive_count=len(signed & sensitive),full=covered(r[FULL]),decision=covered(r['decision']),
                full_step=r[FULL]['completed_by_step'],decision_step=r['decision']['completed_by_step'])


def run(root,out):
    f,old,proof,sessions,required=gate(root)
    out.mkdir(parents=True,exist_ok=False)
    shutil.copyfile(PROTOCOL,out/'protocol.md')
    public,audit,inputs=build(root,out,f,old)
    # Repeat the regression on the actual unchanged B/D copies before deriving any new results.
    recheck=simulate(sessions,{a:public[a] for a in 'BD'},required)
    proof['candidate_copies']=require_match(old,{k:t['arms'] for k,t in recheck.items()},'copies')
    influence=effects(*inputs,audit['B']['page_records'])
    required=targets(required,influence)
    rows=simulate(sessions,public,required)
    proof['final_mapping']=require_match(old,{n:t['arms'] for n,t in rows.items()},'final')
    proof['pass']=True
    summary={}
    sensitive=set(influence['sensitive_records'])
    for t in rows.values():
        t['coverage']={a:details(t,a,sensitive) for a in 'ABCD'}
    for a in 'ABCD':
        z={k:summarize([t['arms'][a][k] for t in rows.values()]) for k in required}
        cs=[t['coverage'][a] for t in rows.values()]
        z['signed_facts_alone']=rate(sum(c['signed_count']==24 for c in cs),len(cs))
        z['sensitive_facts_alone']=rate(sum(c['sensitive_count']==len(sensitive) for c in cs),len(cs))
        summary[a]=z
    focus={}
    for n in FOCUS:
        s=sessions[n]
        ensure(s['execution_and_sync']['actual_total']==36 and
               s['classification']=='fixed_default_retrieval_unverified',n)
        c=rows[n]['coverage']
        focus[n]=dict(original_hours=36,original_class=s['classification'],original_events=s['source_hashes']['trace'],
                      arms=c,A_complete_B_missing=c['A']['decision'] and not c['B']['decision'],
                      A_complete_C_missing=c['A']['decision'] and not c['C']['decision'],
                      A_missing=not c['A']['decision'],historical_scores_unchanged=True)
    ensure(sources(root)==old['equivalence']['sources'] and baseline(root)[2]['report_sha256']==proof['report_sha256'],
           'archived inputs changed')
    report=dict(run_id=RUN,phase=2,stage='offline_only',model_calls=0,blind_sessions=0,
                historical_paths=len(rows),blind_paused=True,original_scores_changed=False,
                protocol_sha256=digest(PROTOCOL),protocol=PROTOCOL.read_text(),regression=proof,
                inherited_pins=old['equivalence']['sources'],locked_hashes=old['equivalence']['locked'],
                groups={a:dict(special_rules='Word 正文' if a in 'AB' else 'Word 脚注及 Excel 批注',
                               raw_facts='原页普通文本框' if a in 'AC' else 'PPT 讲者备注') for a in 'ABCD'},
                equivalence=audit,dependency=influence,summary=summary,
                definitions={**old['endpoints'],
                   'sensitive_values_only':'同分母直接对照，仅把原24条换成对最终交付敏感的口径，连接依据另列。',
                   'decision':'decision 的首次共同获取率和累计覆盖均按本轮 dependency.definition 所列全部证据计算。全量口径严格沿用前轮，不追加台账要求。',
                   'all_eligible_versions':'在决策口径上，将敏感记录换成所有过线接件的新旧双签稿。表格和备注分开识别。'},
                paired={key:compare(rows,key) for key in required},
                trajectories=rows,focus_36h=focus,
                limitations=['同一酒店历史读取路径的静态投影。取齐不意味着重跑时会主动检索、正确理解、采用或同步。不能据此回判旧成绩。',
                             '回显按原计算前时间窗及原过滤条件评估。模拟读取范围，不执行旧脚本，不预测新文档下的错误、输出截断或搜索策略变化。',
                             'A/C 缩窄原锚点的空白宽度，在右侧加普通文本框。原形状索引不变，但按最后形状定位的旧代码可能需要调整。原 C_low_1 第13行是一次失败的计算尝试，此前已读取全部相关载体。',
                             '口径只覆盖规则与授权事实。两组载体的展示显著性随位置变化。未发现登记的求解提示和私有标记，不能排除未知捷径。',
                             '同一页仅双签稿移到可见区、草案留在备注，可能弱化草案干扰。两类候选均可被一段 Python 读取。'],
                decision=dict(stage_complete=True,continue_blind=False,expand=False,
                              interpretation='只评价原读取路径的证据可达性，未测模型表现，暂停盲测。'))
    write(out/'post'/NAME,report)
    return report


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('archive',type=Path)
    ap.add_argument('out',type=Path)
    args=ap.parse_args()
    result=run(args.archive.resolve(),args.out.resolve())
    for arm,metrics in result['summary'].items():
        print(arm,[(key,m['counts']) for key,m in metrics.items() if 'counts' in m])
