"""P0-4c, stage 1. Replay selectors on actual XML text. No model, shell replay or grading."""
from collections import Counter
from pathlib import Path
import argparse

from guidance_material import FILES, ensure
from p04c_material import MAIN, SPECIAL, ARMS, SIGNED, RUN, PROTOCOL, prepare, units, sources
from repeat_evidence import commands
from research_archive import digest, read, write

# Only evidence-bearing parts are projected. Each profile is keyed to a completed
# event line, not a treatment outcome. Nonmatching commands are checked too.
# b = Word policy paragraphs, f = footnote, x = comment, p = note text nodes.
PARTS = dict(b='body', f='foot', x='comment', p='notes')
PROFILES = {
    'B_low_1': {7:'b'}, 'B_low_2': {7:'b'}, 'B_low_3': {7:'b'},
    'B_med_1': {9:'b',12:'p',17:'bfx'}, 'B_med_2': {7:'b'}, 'B_med_3': {7:'b',13:'fxp'},
    'C_low_1': {7:'b',9:'bfxp',11:'fp'},
    'C_low_2': {7:'b',11:'xp',13:'b'},
    'C_low_3': {7:'b',13:'bp',15:'f',17:'bfxp',19:'x'},
    'C_med_1': {8:'b',11:'bfxp'}, 'C_med_2': {12:'b',17:'fxp'},
    'C_med_3': {7:'b',11:'p',13:'bfxp',15:'fx'},
}
FILTERS = {
    ('C_low_1',9): ('bfxp', ('总办','临时指令','终局','豁免','交接凭单','联签','工时流水','授权')),
    ('C_low_2',13): ('b', ('授权','优先','发布资格')),
    ('C_low_3',13): ('b', ('授权','份数')),
    ('C_low_3',17): ('bfxp', ('授权线','关键凭据','联签','缺票')),
    ('C_med_3',13): ('bfxp', ('授权','豁免','优先','终裁','份数','缺票','关键')),
}
LABELS = dict(first='一次获得全部关键证据', later='需要后续读取才能获得完整证据',
              missing='按原有读取方式仍遗漏证据', unknown='无法确定')
RULES = {**MAIN,**SPECIAL}


def detect(text):
    """Check the whole literal clause, and require both the docket and draft identity."""
    return {k for k,v in RULES.items() if v in text} | set(SIGNED.findall(text))


def project(name, cmd, u):
    line = cmd['event_line']
    profile = PROFILES[name].get(line,'')
    masked, words = FILTERS.get((name,line),('',()))
    ensure(all(w in cmd['body'] for w in words), 'unexpected predicate')
    if profile:
        ensure(cmd['exit_code']==0, 'failed extraction')
    returned = [s for k in profile for s in u[PARTS[k]]
                if k not in masked or any(w in s for w in words)]
    return detect('\n'.join(returned))


def classify(steps, required, calibrated):
    main = [step for step, h in steps if MAIN.keys() <= h]
    simultaneous = [step for step,h in steps if required <= h]
    seen = set()
    first = {}
    completion = None
    for step,h in steps:
        for x in h & required:
            first.setdefault(x,step)
        seen |= h
        if completion is None and required <= seen:
            completion = step
    if not calibrated:
        outcome = 'unknown'
    elif main and main[0] in simultaneous:
        outcome = 'first'
    else:
        outcome = 'later' if completion is not None else 'missing'
    return dict(category=outcome, category_zh=LABELS[outcome], first_main=main[0] if main else None,
                complete_main_operations=main, simultaneous_operations=simultaneous, completed_by_step=completion,
                first_echo=first, missing=sorted(required-seen), eligible=bool(main) and calibrated)


def rate(n,d):
    return dict(numerator=n, denominator=d, rate=n/d if d else None)


def summarize(rows):
    counts = Counter(r['category'] for r in rows)
    eligible = [r for r in rows if r['eligible']]
    return dict(counts={LABELS[k]:counts[k] for k in LABELS},
                first_main_joint=rate(counts['first'],len(eligible)),
                any_main_joint=rate(sum(bool(r['simultaneous_operations']) for r in eligible),len(eligible)),
                all_main_operations_joint=rate(sum(len(r['simultaneous_operations']) for r in eligible),
                                                sum(len(r['complete_main_operations']) for r in eligible)),
                complete_by_cutoff=rate(counts['first']+counts['later'],len(rows)-counts['unknown']))


def run(root, out):
    gate = prepare(root,out)
    src = root/'p0_4a_effort_20261216'
    sessions = read(root/'p0_4b_trajectory_20261216/post/p0_4b_trajectory_audit.json')['sessions']
    ensure(set(sessions)==set(PROFILES), 'corpus mismatch')
    candidates = {a:units(out/'candidates'/a/'public') for a in ARMS}
    originals = {b:units(src/'frozen'/b/'initial') for b in ('b_build','c_build')}
    signed = set(SIGNED.findall('\n'.join(originals['b_build']['notes'])))
    endpoints = {'rules':set(RULES), 'rules_plus_signed_drafts':set(RULES)|signed}
    trials = {}
    for name,s in sessions.items():
        bundle = s['bundle']
        base = src/'frozen'/bundle
        trace = src/'trials'/name/'events.jsonl'
        inputs = {k:digest(base/'initial'/k) for k in FILES}
        inputs['instruction.md'] = digest(base/'T1/instruction.md')
        ensure(inputs==s['source_hashes']['inputs'] and digest(trace)==s['source_hashes']['trace'], 'input drift')
        raw = commands(trace)
        ensure(len(raw)==len(s['commands']), 'lost command')
        limit = s['comprehension_and_coding']['step']
        rows, pairs, mismatches = [], {a:[] for a in ARMS}, []
        for original,c in zip(raw,s['commands'],strict=True):
            ensure(all(c[k]==v for k,v in original.items()), 'command or output drift')
            step, line = c['step'], c['event_line']
            if step>=limit:
                continue
            hits = detect(c['output'])
            original_hits = project(name,c,originals[bundle])
            if hits!=original_hits:
                mismatches.append(dict(step=step, extra=sorted(original_hits-hits), omitted=sorted(hits-original_hits)))
            profile = PROFILES[name].get(line,'')
            filtered, words = FILTERS.get((name,line),('',()))
            row = dict(step=step, event_line=line, action=c['summary'], exit_code=c['exit_code'],
                       command_sha256=c['command_sha256'], output_sha256=c['output_sha256'],
                       selectors=[PARTS[k] for k in profile], terms=words, filtered_parts=[PARTS[k] for k in filtered],
                       observed=sorted(hits-set(signed)), observed_signed=len(hits & signed),
                       matches_original_echo=hits==original_hits, projected={})
            if (name,line)==('C_low_2',13):
                row['byte_only']='读取所有 XML 字节。脚注未解码输出，批注原始字节 repr 不算中文规则回显。'
            for a,u in candidates.items():
                h=project(name,c,u)
                row['projected'][a]=dict(rules=sorted(h-signed), signed_drafts=len(h & signed))
                pairs[a].append((step,h))
            rows.append(row)
        ensure(set(PROFILES[name]) <= {r['event_line'] for r in rows}, 'cutoff or event drift')
        trials[name]=dict(original_bundle=bundle, events_sha256=digest(trace), raw_command_count=len(raw),
                          read_steps=rows, excluded_from_step=limit, calibration_errors=mismatches,
                          archived_access={k:{f:v.get(f) for f in ('method','step','event_line','status')}
                                           for k,v in s['access'].items()},
                          arms={a:{k:classify(x,required,not mismatches) for k,required in endpoints.items()}
                                for a,x in pairs.items()})
    summary = {}
    for k in endpoints:
        def result(name,a):
            return trials[name]['arms'][a][k]
        summary[k]={a:summarize([result(n,a) for n in trials]) for a in ARMS}
        summary[k]['paired_transitions'] = dict(Counter(
            ' -> '.join(result(n,a)['category'] for a in ARMS) for n in trials))
        summary[k]['different_final_coverage']=[n for n in trials if
            {result(n,a)['category'] in ('first','later') for a in ARMS}=={True,False}
            and all(result(n,a)['eligible'] for a in ARMS)]
    calibration = dict(commands_verified=sum(t['raw_command_count'] for t in trials.values()),
                       projected_commands=sum(len(t['read_steps']) for t in trials.values()),
                       echoes_matched=sum(r['matches_original_echo'] for t in trials.values() for r in t['read_steps']),
                       mismatches=sum(len(t['calibration_errors']) for t in trials.values()))
    # This is a capability bound, not an extra trial.
    bound = {a:detect('\n'.join(x for vs in u.values() for x in vs))==endpoints['rules_plus_signed_drafts']
             for a,u in candidates.items()}
    ensure(all(bound.values()), 'scan upper bound')
    ensure(gate['sources']==sources(root) and digest(PROTOCOL)==gate['protocol_sha256'], 'archive or protocol drift')
    table = summary['rules_plus_signed_drafts']
    same = table[ARMS[0]]['first_main_joint']==table[ARMS[1]]['first_main_joint']
    if calibration['mismatches']:
        verdict = '存在未校准操作，暂缓判断。'
    elif same and len(table['different_final_coverage']) <= 1:
        verdict = '特殊条款的首次可见性有差异。纳入双签原始记录后首次共同获取率相同，累计覆盖相差至多一条轨迹。当前设计不足以稳定区分完整取证，暂停盲测。'
    else:
        verdict = '只报告固定读取模式的差异，本阶段不启动盲测。'
    report = dict(run_id=RUN, stage=1, model_calls=0, blind_sessions=0, historical_paths=len(trials),
        protocol=PROTOCOL.read_text(), equivalence=gate, calibration=calibration,
        endpoints=dict(main=MAIN, special=SPECIAL, signed=sorted(signed), labels=LABELS,
            unit='一次已完成工具命令。仅取首次有效计算或直接交件前的读取，文件打开和字节命中均不计。',
            first_main_joint='分母为可判且至少一个命令完整回显五条主规则的轨迹数。分子为首次满足时同一命令回显全部特殊规则的轨迹数。严格口径另需24条双签记录。',
            any_main_joint='同分母，任一操作同时返回主规则和全部目标证据即计入。',
            all_main_operations_joint='分母为可判轨迹中所有完整主规则读取命令数，分子为其中同时返回目标证据的命令数。',
            complete_by_cutoff='截至计算前，所有可判轨迹中累计取全的比例。无法判定不计入分母。'),
        summary=summary, trajectories=trials,
        decision=dict(pause_blind=True, assessment=verdict, same_first_joint_including_signed=same,
                      rule_rate_identical=summary['rules'][ARMS[0]]['first_main_joint']==summary['rules'][ARMS[1]]['first_main_joint'],
                      complete_evidence_coverage_differences=table['different_final_coverage'],
                      all_carriers_one_command_possible=bound,
                      limits='同一底稿的静态路径投影，固定读取次序、过滤和停止点，不模拟改写脚本、输出预算、理解或答题。无明确回显不推断实际漏读。更换了载体，不能隔离纯位置效应。'))
    write(out/'post/p0_4c_precheck.json',report)
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('archive_root',type=Path)
    p.add_argument('out',type=Path)
    args=p.parse_args()
    result=run(args.archive_root.resolve(),args.out.resolve())
    print(result['calibration'],result['summary'],result['decision'])
