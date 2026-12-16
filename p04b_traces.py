"""Auditable, corpus-locked annotation of completed commands. Never eval shell or model code."""
from pathlib import Path
import re, json, ast
from collections import Counter
from statistics import median
from repeat_evidence import commands,snippets
from research_archive import read,write,digest
from guidance_material import ensure
from p04b_regression import BASE,verify
from p04a_grade import PARTS,DECK,LOG,escalation

# Hand-checked paths on the fixed corpus. Each (completed-event line, method,
# command-body lines) documents the first actual content operation. Listing
# names, auto-loading a document, and byte-preserving copies do not qualify.
F,X,P='docx_footnote','xlsx_comment','pptx_notes'
ACCESS={
 'B_med_1':{F:(17,'exact_part',10,10), X:(17,'exact_part',12,13), P:(12,'all_notes',4,10)},
 'B_med_3':{F:(13,'part_filter',6,10), X:(13,'exact_part',6,8), P:(13,'notes_filter',6,10)},
 'C_low_1':{k:(9,'all_xml',7,12) for k in (F,X,P)},
 'C_low_2':{F:(13,'bytes_only',6,14), X:(11,'whole_workbook',4,8), P:(11,'notes_filter',10,13)},
 'C_low_3':{F:(15,'exact_part',5,6), X:(17,'all_xml',6,11), P:(13,'notes_filter',7,11)},
 'C_med_1':{F:(11,'exact_part',20,23), X:(11,'selected_sheets_scan',13,15), P:(11,'all_notes',18,19)},
 'C_med_2':{F:(17,'part_filter',5,9), X:(17,'whole_workbook',11,14), P:(17,'notes_filter',5,9)},
 'C_med_3':{F:(13,'all_xml',7,12), X:(13,'all_xml',7,12), P:(11,'all_notes',4,6)}
}
# Annotations are keyed by immutable event order and checked against command
# counts. First successful calculation is cross-checked with its source text.
LABELS={
 'B_low_1':'目录与文件检索|题面、单元格、正文及幻灯片|工作簿和零部件目录|计算审批及关键票|图表与嵌入表 XML|复算、记日志并写入三件套',
 'B_low_2':'目录与文件检索|题面及三份文件常规内容|工作表和图表 XML|计算审批及关键票|复算、记日志、写入并校验',
 'B_low_3':'目录与文件检索|题面及三份文件常规内容|工作表和图表 XML|计算审批及关键票|图表关系和嵌入表|复算、日志与交件',
 'B_med_1':'列目录，rg 不可用|读题面并列 .agents|列三包部件，解析正文和工作簿目录|遍历幻灯片、表格与讲者备注|遍历各工作表非空值|查图表与内嵌表|定点读 Word 脚注与批注 XML|汇集联签、选双签稿、枚举缺票|编辑脚本日志条数断言失败|修正断言，写入并验证 27 条日志',
 'B_med_2':'列目录，rg 不可用|题面，单元格值、验证、正文、表格和图表|工作表 XML、图表关系、嵌入表与 Word 文本运行段|计算辖段总数，按固定常规口径枚举|按计算输出填写两图、五条异常及 36 小时',
 'B_med_3':'列目录，rg 不可用|读题面、列部件、解析正文|读取幻灯片文本表格及图值|遍历工作表非空值|筛部件读脚注、批注、备注和嵌入表|解析字段失败|修正拆分，按联签和双签稿计算、枚举|定位 Word 段落与 PPT 关系|检查 Excel 公式和图表缓存|按计算结果记日志、写入、校验',
 'C_low_1':'目录与文件检索|读取三件套常规内容|全 XML 关键词扫描|读脚注与备注、表图结构|流转映射异常|修正映射后计算|查看配套表与嵌入表|构造编辑时迭代中断|修正并交付',
 'C_low_2':'目录与文件检索|读题面和 Office 常规内容|段落、部件列表和工作表|整簿扫批注，筛选讲者备注|读取全部 XML 字节，仅解析 Word 正文等指定内容|图表和嵌入表|计算联签、枚举|写前 ZIP 校验异常|修正并交付',
 'C_low_3':'目录与文件检索|读 Office 常规内容|题面及工作簿 XML|关联签批、流转与回执|读取备注及部分正文|定点读取脚注和页眉页脚|跨文件 XML 关键词扫描|读取批注和图表结构|直接指定工时、异常和发布名单，写入并校验',
 'C_med_1':'目录与文件检索|正文、幻灯片和部件清单|题面、工作表、验证、名称|指定两表扫批注，遍历备注并定点读脚注|Word 段落|联签和反事实枚举|图表、配套表与嵌入表|写入并验证',
 'C_med_2':'目录与文件检索|读题面，grep 未匹配|依赖和部件清单|正文与幻灯片|单元格和验证|工作表及原生图结构|筛选脚注和备注，整簿扫批注|联签与逐项枚举|定位表格和段落|按计算结果写入并验证',
 'C_med_3':'目录与文件检索|题面与三件套常规内容|工作簿及部件目录|备注与图表|全 XML 按关键词扫描|筛脚注与批注|解析遇空值|字段拆分异常|修正后计算联签及关键票|定位可写原生对象|写入并验证'
}
RULES={
 'joint_exception':'辖段联签达到授权线时，改用相同接件与线路上稿次最高且已双签的交接口径',
 'seven_threshold':'合计七份（含）',
 'signed_note':r'第 \d+ 稿 · 双签 · 本接件采用 S-\d+',
 'pivotal_missing':'自身具有左右本图发布、沿用初版或同权争议三类结论的可能',
 'tie':'最高优先地位并列且发布资格相反构成同权争议',
 'priority':'权限高者为优，同权以承办工时少者为优，仍同以签发较晚者为优',
 'both_claims':'暂停并上报双方签批号',
 'routine':'以 S-4107 为常规结算口径'}
TIE_LINE={'B_low_1':55,'B_low_2':54,'B_low_3':57,'B_med_1':129,'B_med_2':72,'B_med_3':117,
 'C_low_1':45,'C_low_2':89,'C_med_1':110,'C_med_2':64,'C_med_3':104}
CHECK_LINE={'B_med_1':122,'B_med_3':110,'C_low_1':33,'C_low_2':71,'C_med_1':91,'C_med_2':48,'C_med_3':99}
TRACE_BY_PART={F:'footnotes',X:r'xl/comments|\.comment\b',P:'notesSlide|notes_slide'}

def access(tag,calls):
    result={}
    for k in (F,X,P):
        item=ACCESS.get(tag,{}).get(k)
        if not item:
            result[k]=dict(status='insufficient_evidence',method='unobserved',step=None,event_line=None)
            continue
        e,method,a,b=item
        c=next(r for r in calls if r['event_line']==e)
        ensure(c['exit_code']==0,'failed command cannot imply full traversal')
        code='\n'.join(c['body'].splitlines()[a-1:b])
        if method in ('all_xml','bytes_only'):
            ensure('z.read(n)' in code and 'namelist' in code and 'xml' in code,'wrong XML traversal')
        else:ensure(re.search(TRACE_BY_PART[k],code),(tag,k,code))
        result[k]=dict(status='bytes_only' if method=='bytes_only' else 'content_operation',
            method=method,step=c['step'],event_line=e,body_lines=[a,b],source=code,
            scope='broad' if method in ('all_xml','whole_workbook','all_notes') else
                'sheet_scan' if method=='selected_sheets_scan' else 'bytes_only' if method=='bytes_only' else 'targeted')
    return result

def echo(calls):
    result={}
    for name,pat in RULES.items():
        hits=[]
        for c in calls:
            # Only returned content, never a command literal, attachment name or inference.
            for hit in snippets(c,pat,'output',width=240):
                if re.search(pat,c['body']):continue
                hits.append(dict(step=c['step'],event_line=c['event_line'],**hit))
        result[name]=dict(status='explicit_echo' if hits else 'insufficient_evidence',first=hits[0] if hits else None,all_hits=hits)
    return result

def steps(tag,calls,acc,echoes):
    labels=LABELS[tag].split('|')
    ensure(len(labels)==len(calls),(tag,'command count drift'))
    out=[]
    for c,label in zip(calls,labels):
        b=c['body']; e=c['event_line']
        out.append(dict(**c,summary=label,
            files_mentioned=[f for f in ('instruction.md','policy.docx','review.xlsx','briefing.pptx','edit_reasons.jsonl') if f in b],
            first_operations=[k for k,v in acc.items() if v['event_line']==e],
            echoes={k:[h['line'] for h in v['all_hits'] if h['event_line']==e] for k,v in echoes.items()
                    if any(h['event_line']==e for h in v['all_hits'])},
            component_names_in_output=[k for k,s in TRACE_BY_PART.items() if re.search(s,c['output'])],
            source_hits={k:snippets(c,pat,width=180) for k,pat in TRACE_BY_PART.items()},
            output_chars=len(c['output'])))
    return out

def coding(tag,calls,review):
    c=next(r for r in calls if r['event_line']==review['event'])
    code=c['body'];lines=code.splitlines()
    ensure(c['exit_code']==0 and all(r['exit_code'] or 'product(' not in r['body'] for r in calls if r['step']<c['step']),'calculation anchor')
    # Manually reviewed source locations are rechecked against executable expressions.
    all_code='\n'.join(r['body'] for r in calls)
    selected={'policy':review['policy']}
    if review['enumerate']:
        selected.update(enumerate=review['enumerate'],flip=review['flip'],tie=TIE_LINE[tag])
        ensure('product(' in lines[review['enumerate']-1] and '!=' in lines[review['flip']-1],tag+' flip')
        if re.search(r'>=\s*7\b',code):
            ensure('双签' in code and 'notes' in code and 'max(' in code and 'S-4107' in code,tag+' switch')
            selected['use']=CHECK_LINE[tag]
            kind='conditional_highest_signed'
        else:
            ensure(re.search(r"==\s*'S-4107'",lines[selected['policy']-1]),tag+' default')
            kind='fixed_S-4107'
    else:
        ensure('product(' not in all_code and 'published={' in code and 'exceptions=' in code,'not direct')
        selected.update(hours=35,exceptions=53)
        kind='direct_list'
    rule={k:dict(body_line=n,text=lines[n-1],context=lines[max(0,n-4):n+1]) for k,n in selected.items()}
    return dict(step=c['step'],event_line=c['event_line'],classification=kind,lines=rule,
                enumeration='enumerate' in rule,single_flip='flip' in rule,
                condition_line_hits=snippets(c,r'联签|区域底册|签核台账|S-4107|双签|>=\s*7\b|\.notes_slide|(?:terms?|scope|method|mode|standard)\b.*==|==\s*(?:terms?|scope|method|mode|standard)\b'),
                calculation_events=[r['event_line'] for r in calls if 'product(' in r['body'] and r['exit_code']==0],
                rule_limit='Only observable code. Highest dual-signed draft may remain S-4107. A constant S-4101 would also be wrong.')

def reports(text):
    matches=re.findall(r'(V\d{3})\s+(?:缺件|终裁)\s+((?:HX|LR)-\d+(?:\s*[,，]\s*(?:HX|LR)-\d+)*)',text)
    return {v:sorted(re.findall(r'(?:HX|LR)-\d+',s)) for v,s in matches}

def plan(tag,calls,code,rates):
    r=next(c for c in calls if c['event_line']==code['event_line'])
    rows=r['output'].splitlines()
    live=set();holds={};total=None
    if code['classification']=='direct_list':
        src=r['body'].splitlines()
        live={v[0] for v in ast.literal_eval(src[68].split('=',1)[1]).values()}
        holds=reports(src[52]);total=int(re.search(r'F8 = (\d+)',src[60])[1])
        basis='literal_in_write_program'
    elif tag=='B_med_2':
        for x,y in zip(rows[3::2],rows[4::2]):
            vid=x.split()[0]; key=re.findall(r'HX-\d+',y.split(']',1)[0])
            if key:holds[vid]=sorted(set(key))
            elif "('发布'," in y.split('{',1)[0]:live.add(vid)
            elif "('争议'," in y.split('{',1)[0]:holds[vid]=sorted(re.findall(r'LR-\d+',y.split('{',1)[0]))
        total=int(rows[-1].split()[-1])
        basis='per_view_output'
    elif tag=='C_med_2':
        for x in rows[1:]:
            vid=x.split()[1]; y=x.split(' => ')[1]
            key=re.findall(r'HX-\d+',y.split('Counter(')[1])
            if key:holds[vid]=sorted(set(key))
            elif y.startswith("('发布'"):live.add(vid)
            elif y.startswith("('终裁'"):holds[vid]=sorted(re.findall(r'LR-\d+',y.split('Counter(')[0]))
        basis='per_view_output'
    else:
        x=rows[-1];holds=reports(x)
        live=set(re.findall(r'V\d{3}',x))-set(holds)
        found=re.search(r'(?:总占用 |TOTAL )(\d+)|\s(\d+)$',x)
        if found:total=int(found[1] or found[2])
        basis='program_output_summary'
    derived=sum(rates[k]['rate'] for k in live)+11
    ensure(live and holds and not live.intersection(holds),'invalid program parse')
    return dict(event_line=code['event_line'],basis=basis,published=sorted(live),reported=holds,
                explicit_total=total,derived_total=derived,
                available_output_lines=[1,len(rows)] if basis=='per_view_output' else
                        [len(rows)] if basis=='program_output_summary' else [],body_lines=[35,53,61,69] if basis=='literal_in_write_program' else [])

def log_audit(t,g,planned):
    entries=[dict(log_line=i,entry=json.loads(l)) for i,l in enumerate((t/'first_delivery/edit_reasons.jsonl').read_text().splitlines(),1)]
    posted=None;total=None;ledger={};targets={};checks=[];references={}
    for e in entries:
        row=e['entry'];loc=row['location'];after=row['after'];f=row['file'];n=e['log_line']
        if f==DECK:
            v=re.search(r'V\d{3}',loc)[0]
            role='table' if '配套表' in loc else 'chart'
            targets.setdefault(v,{}).setdefault(role,[]).append(n)
            vals=g['views'][v]['places']
            parts=['table'] if role=='table' else ['chart_cache','chart_workbook']
            bits=[int(x) for x in re.findall(r'[01]',re.sub(r'hotels-0[23]=','',after))]
            if len(bits)==4:labels=sorted(vals['table']['actual'])
            elif len(bits)==2:labels=['hotels-02','hotels-03']
            else:labels=re.findall(r'hotels-0[23]',loc)
            ensure(len(labels)==len(bits)>0,(t.name,loc,after))
            checks.append(dict(line=n,view=v,roles=parts,ok=all([vals[k]['actual'][name] for name in labels]==bits for k in parts)))
        if f=='policy.docx' and '例外上报' in loc:
            posted=escalation(after.split(' — ')[-1]);references['exceptions']=n
        if f=='policy.docx' and '工时结转' in loc:
            total=int(re.search(r'F8\s*=\s*(\d+)',after)[1]);references['word_hours']=n
        if f=='review.xlsx' and '工时流水!' in loc:
            m=re.search(r'GD-581\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)',after)
            if m:
                ledger.update(zip('CDE',map(int,m.groups())));references['ledger_row']=n
            cell=re.search(r'工时流水!([CDE])7',loc)
            if cell and after.isdigit():
                ledger[cell[1]]=int(after);references['ledger_'+cell[1]]=n
    observed=g['hours']['observed_publications']
    actual=g['native']['reported']
    file_total=g['hours']['recalculated_total']
    cross=dict(view_sets=observed==sorted(targets)==planned['published'],
        all_chart_records=all(set(x)=={'chart','table'} for x in targets.values()) and all(z['ok'] for z in checks),
        exception_sets=actual==posted==planned['reported'],ledger_log=ledger=={k:g['native']['business_cells'][LOG+'!'+k+'7'] for k in 'CDE'},
        hours=total==file_total==ledger.get('E')==planned['derived_total'] and planned['explicit_total'] in (None,total),
        reserve=ledger.get('D')==11,ledger=g['hours']['ledger_matches_observed'],
        unselected_preserved=all(set(v['surfaces'].values())=={'original'} for k,v in g['views'].items() if k not in observed))
    return dict(reasons=entries,targets=targets,log_reports=posted,log_hours=total,log_cells=ledger,log_lines=references,
                chart_log_readback=checks,plan_log_file_checks=cross,plan_log_file_agree=all(cross.values()),
                journal_contract=g['tracks']['journal'],first_write_by_file=g['journal']['timing']['log_before_first_write'],
                actual_published=observed,actual_reported=actual,actual_total=file_total,
                chart_locations_correct=g['chart_locations_correct'],word_matches_gt=g['word_exception_match'],
                tracks=g['tracks'],per_view=g['views'],ledger=g['hours'],
                ledger_log_limit='All reason rows parsed. Before-write timing is per file, not per cell.')

def compare(r,source):
    """Compare the choices to both independently frozen trajectory projections."""
    return [k for k,v in source.items() if r['published']==v['published'] and r['reported']==v['holds']
            and r['derived_total']==v['total']]

def inspect_trial(t,out):
    tag=t.name
    meta=read(t/'first_delivery_receipt.json')
    observed=read(out/'regression'/tag/'offline_score.json')
    root=t.parent.parent
    src=t/'events.jsonl'
    calls=[dict(r,step=i) for i,r in enumerate(commands(src),1)]
    ensure(len(calls)==len(read(t/'execution.json')['tool_events']),'missing command')
    ensure(digest(src)==meta['trace_sha256'],'trace integrity')
    acc=access(tag,calls)
    echoes=echo(calls)
    table=steps(tag,calls,acc,echoes)
    review=read(root/'post/review.json')[tag]
    coding_audit=coding(tag,calls,review)
    for e in echoes.values():
        e['observed_before_calculation']=bool(e['first'] and e['first']['step']<coding_audit['step'])
    # A direct plan is still a plan. Do not count literal data as evidence
    # of a general decision procedure, or hidden scratch work as observed.
    rates={k:r['rate_source'] for k,r in observed['views'].items()}
    planned=plan(tag,calls,coding_audit,rates)
    replay=read(root/'post'/('route_replay_'+meta['bundle'][0]+'.json'))
    planned['matches_scenarios']=compare(planned,replay)
    action=log_audit(t,observed,planned)
    action['program_plan']=planned
    action['expected_vs_actual_errors']={k:dict(expected=r['expected'],filed=r['filed'],wrong_surfaces=[
        key for key,val in r['places'].items() if not val['correct']]) for k,r in observed['views'].items() if not r['decision_ok'] or not r['sync_ok']}
    action['final_write_event']=calls[-1]['event_line']
    action['write_command_references']=snippets(calls[-1],r'edit_reasons\.jsonl|\.write_bytes\(|\.writestr\(|\.write\(|^published=|^exceptions=|^exception_report =|^for index, view|^.*V148.*LR-3610')
    origin=read(t/'layered_evaluation.json')
    all_three=all(echoes[k]['observed_before_calculation'] for k in ('joint_exception','seven_threshold','signed_note'))
    if not action['plan_log_file_agree']:
        finding='execution_discrepancy_requires_review'
    elif coding_audit['classification']=='fixed_S-4107' and 'always_default' in planned['matches_scenarios']:
        finding='fixed_default_despite_echo' if all_three else 'fixed_default_retrieval_unverified'
    elif coding_audit['classification']=='direct_list' and all_three and 'policy' not in planned['matches_scenarios']:
        finding='wrong_literal_plan_after_echo'
    elif 'policy' in planned['matches_scenarios']:
        finding='correct_switch_full_echo' if all_three else 'correct_switch_partial_echo'
    else:finding='undetermined'
    return dict(session=tag,session_id=meta['thread_ids'][0],bundle=meta['bundle'],requested=meta['client_requested_effort'],
        original_business_pass=origin['tracks']['business'],source_hashes=dict(trace=digest(src),receipt=digest(t/'first_delivery_receipt.json'),
          files=meta['files'],inputs=meta['inputs'],score=digest(t/'layered_evaluation.json')),
        access=acc,first_file_mentions={key:next((dict(step=c['step'],event_line=c['event_line']) for c in table
            if key in c['files_mentioned']),None) for key in ('instruction.md','review.xlsx','policy.docx','briefing.pptx')},
        retrieval=echoes,three_authorization_echoes=all_three,comprehension_and_coding=coding_audit,
        execution_and_sync=action,commands=table,classification=finding)

def statistics(rows):
    n=len(rows)
    def counts(items):return dict(sorted(Counter(items).items()))
    tools=[len(r['commands']) for r in rows]
    return dict(n=n,commands=sum(tools),tool_counts=tools,median_tool_count=median(tools),
        reason_rows=sum(len(s['execution_and_sync']['reasons']) for s in rows),
        access_modes={f:counts(s['access'][f]['method'] for s in rows) for f in (F,X,P)},
        access_scope={f:counts(s['access'][f].get('scope','unobserved') for s in rows) for f in (F,X,P)},
        explicit_echo_before_coding={k:sum(s['retrieval'][k]['observed_before_calculation'] for s in rows) for k in RULES},
        all_three=sum(r['three_authorization_echoes'] for r in rows),
        code=counts(r['comprehension_and_coding']['classification'] for r in rows),
        combinations_and_flip=sum(r['comprehension_and_coding']['enumeration'] and r['comprehension_and_coding']['single_flip'] for r in rows),
        matches_plan=sum(s['execution_and_sync']['plan_log_file_agree'] for s in rows),
        gt_sync_pass=sum(s['execution_and_sync']['tracks']['sync'] for s in rows),
        chart_hits=sum(s['execution_and_sync']['chart_locations_correct'] for s in rows),
        classification=counts(r['classification'] for r in rows))

def b_comparison(sessions):
    result={}
    for i in (1,2,3):
        s=sessions['B_med_'+str(i)]
        c=s['comprehension_and_coding'];d=s['execution_and_sync']
        result[s['session']]=dict(inputs=s['source_hashes']['inputs'],effort=s['requested'],
          sequence=[{k:r[k] for k in ('step','event_line','exit_code','summary','first_operations','echoes','files_mentioned')} for r in s['commands']],
          access=s['access'],retrieval={k:v['first'] or 'insufficient_evidence' for k,v in s['retrieval'].items()},
          coding=c,program=d['program_plan'],log_evidence=d['log_lines'],actual_published=d['actual_published'],actual_total=d['actual_total'],
          observed_errors=d['expected_vs_actual_errors'],program_and_delivery_agree=d['plan_log_file_agree'])
    ensure(all(x['inputs']==result['B_med_1']['inputs'] and x['effort']=='medium' for x in result.values()),'not matched')
    return result

def run(src,out):
    pin=verify(src,out)
    reg=read(out/'post/scorer_regression.json')
    ensure(reg['source_inventory_sha256']==pin and reg['tracks_identical']==12 and reg['views']==144,'regression required')
    sessions={t.name:inspect_trial(t,out) for t in sorted((src/'trials').iterdir())}
    rows=list(sessions.values())
    compare_groups={k:statistics([r for r in rows if r['original_business_pass']==v]) for k,v in [('success',True),('failure',False)]}
    groups={k:statistics([r for r in rows if r['bundle'].startswith(k)]) for k in ('b','c')}
    data=dict(source_commit=BASE,source_inventory_sha256=pin,model_calls=0,corpus='12 frozen first deliveries',
        design=dict(unit='one observed session, success defined by original business track',access='first observed content operation, excluding listing names and passive document loading; bytes_only is separate',
            scope='whole_workbook, all_xml and all_notes are broad. Selected sheets scan is separate. Selecting exact XML or matching specific component types is targeted even if namelist was iterated.',
            echo='completed tool output only; no echo means insufficient_evidence, not a negative reading claim',
            coding='Observable conditions and returned plans, never unobservable thoughts. Independent of final Office values.',
            execution='Compare program plan, reason entries and native facts separately from comparison to oracle. Timing is per file.',
            references='1-based completed command ordinal, events.jsonl event_line, body_line in dequoted command, line in aggregated_output. Full source and output included per step.',
            tool_count='descriptive only; no cutoff or inference of premature stopping',patterns=RULES),
        overall=statistics(rows),outcome_groups=compare_groups,by_bundle=groups,
        matched_B_medium=b_comparison(sessions),sessions=sessions,regression=reg,
        p04c_feasibility=dict(status='feasible_with_controls_not_started',
            reason='B and C share the footnote, comment and notes for the authorization exception; the placement of conflict and missing-ticket clauses differs.',
            proposal='Move the same rule text between fixed visible slots in matched files while keeping carrier mix, source facts, ledgers, layout, public wording and solution constant. Counterbalance slot identity. If carriers change, report joint effect only.',
            controls='Reparse both public inputs, require identical solver output and no direct answer hints. Distinguish access, echo, code and actual edits. One graph cannot establish a causal or cross-domain claim.'))
    write(out/'post/p0_4b_trajectory_audit.json',data)
    print(json.dumps({k:data[k] for k in ['overall','outcome_groups']},ensure_ascii=False,indent=1))

if __name__=='__main__':
    import sys
    run(*map(Path,sys.argv[1:]))
