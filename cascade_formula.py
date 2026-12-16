"""Exercise functional dependencies on scratch workbooks, not a formula-string matcher."""
from copy import copy
from pathlib import Path
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.workbook.defined_name import DefinedName

from cascade_state import KEYS, RESERVE, add_rule, ensure
from memory_recalc import sandbox
from research_archive import read, write, digest

MASTER='授权明细'
CALC='当期分摊'
NAME='NetReleaseCheck'
CASES=('reference','equivalent','constant','ref_error','shift','prior_rate','broken_name')
PROBES=('base','new_hours','stale_hours','permute','eligibility','reserve','pointer','name_source')


def format_block(s,widths):
    s.freeze_panes='B5'
    s.sheet_view.showGridLines=False
    for i,w in enumerate(widths):
        s.column_dimensions[chr(65+i)].width=w
    for row in (1,4):
        for c in s[row]:
            c.font=Font(name='微软雅黑',size=11,b=True,color='FFFFFF')
            c.fill=PatternFill('solid',fgColor='18344C' if row==1 else '17675E')
        s.row_dimensions[row].height=23


def supplement(book,costs,state):
    m=book.create_sheet(MASTER)
    s=book.create_sheet(CALC)
    m.append(['承办项目','授权状态','现行效力','工时单位','复核批次','结算日','与账面差额'])
    m.append(['GD-581','1 代表已授权','1 代表在用','小时',state['code'],state['day'],
              f"={NAME}-'工时流水'!H3"])
    m.append([])
    m.append(['项目键','授权','有效','现行工时','归档工时','用途','来源'])
    for k in KEYS:
        m.append([k,state['rights'][k],state['live'][k],costs[k],costs[k],
                  '预留' if k==RESERVE else '发布','GD-581' if k!=RESERVE else k])
    add_rule(m)
    s.append(['承办工时','分项单位','发布小计','预留小计','合计','合计位置','本期占用'])
    s.append(['GD-581','小时','=SUMIFS(D5:D9,B5:B9,"发布",C5:C9,1)',
              '=SUMIFS(D5:D9,B5:B9,"预留",C5:C9,1)','=SUM(C2:D2)','E2','=INDIRECT(F2)'])
    s.append([])
    s.append(['项目键','用途','有效','核定工时'])
    for i,k in enumerate((KEYS[1],KEYS[3],KEYS[0],KEYS[2],RESERVE),5):
        def lookup(col):
            return f"=INDEX('{MASTER}'!${col}$5:${col}$9,MATCH(A{i},'{MASTER}'!$A$5:$A$9,0))"
        s.append([k,'预留' if k==RESERVE else '发布',lookup('C'),lookup('D')])
    book.defined_names.add(DefinedName(NAME,attr_text=f"'{CALC}'!$G$2",hidden=True))
    format_block(m,[18,22,20,16,16,18,18])
    format_block(s,[17,16,16,16,16,17,16])


def repaired_ledger(book,states):
    s=book['工时流水']
    old_total=8
    n=len(states)-1
    if not n:
        return
    s.insert_rows(old_total,n)
    for j,state in enumerate(states[1:],1):
        i=7+j
        values=[state['code'],state['count'],state['reserve'],state['total']-states[j-1]['total'],
                f'=F{i-1}+E{i}']
        for col,v in enumerate(values,2):
            c=s.cell(i,col,v)
            c._style=copy(s.cell(7,col)._style)
    bottom=8+n
    s[f'E{bottom}']=f'=SUM(E6:E{bottom-1})'
    s[f'F{bottom}']=f'=F{bottom-1}'
    s['H3']=f'=F{bottom}'
    s.data_validations.dataValidation[0].sqref=f'C6:C{bottom-1}'
    old,=list(s.conditional_formatting)
    rules=list(old.rules)
    del s.conditional_formatting[str(old.sqref)]
    for rule in rules:
        s.conditional_formatting.add(f'E6:E{bottom-1}',rule)


def change(book,case):
    s=book[CALC]
    if case=='equivalent':
        s['C2']='=SUMIFS(D5:D9,C5:C9,1,B5:B9,"发布")'
        s['E2']='=D2+C2'
        s['G2']='=INDIRECT($F$2,TRUE)'
    elif case=='constant':
        s['E2']=sum(r[2]*r[3] for r in list(book[MASTER].values)[4:9])
    elif case=='ref_error':
        s['D6']='=#REF!'
    elif case=='shift':
        # Row 5 (B) is omitted. Tests also alter inactive rows and the tail reserve.
        s['C2']='=SUMIFS(D6:D9,B6:B9,"发布",C6:C9,1)'
    elif case=='prior_rate':
        for i in range(5,10):
            s[f'D{i}']=s[f'D{i}'].value.replace('$D','$E')
    elif case=='broken_name':
        book.defined_names[NAME].attr_text=f"'{CALC}'!$E$2"
    else:
        ensure(case=='reference',case)


def intervene(book,probe,ledger):
    s,m=book[CALC],book[MASTER]
    if probe=='new_hours':
        m['D6']=m['D6'].value+17
    elif probe=='stale_hours':
        m['E6']=m['E6'].value+19
    elif probe=='permute':
        # MOVE both the key and its source amounts. No business value changes.
        for c in 'ABCDEFG':
            m[c+'6'].value,m[c+'9'].value=m[c+'9'].value,m[c+'6'].value
    elif probe=='eligibility':
        m['C5']=1
        m['D5']=m['D5'].value+2
    elif probe=='reserve':
        m['D9']=m['D9'].value+13
    elif probe=='pointer':
        s['F2']='C2'
    elif probe=='name_source':
        s['G2']=991
    else:
        ensure(probe=='base',probe)
    rows={v[0]:v for v in list(m.values)[4:9]}
    pub,hold=(sum(v[2]*v[3] for v in rows.values() if v[5]==kind) for kind in ('发布','预留'))
    amount=991 if probe=='name_source' else pub if probe=='pointer' else pub+hold
    ans=[pub,hold,pub+hold,amount,amount-ledger,ledger,ledger,ledger]
    for i in range(5,10):
        _,_,live,hrs,*_=rows[s[f'A{i}'].value]
        ans.extend([live,hrs])
    return ans


def observe(output):
    w=load_workbook(output,data_only=True)
    s=w[CALC]
    values=[s[c].value for c in ('C2','D2','E2','G2')]+[w[MASTER]['G2'].value,
            w['工时流水']['H3'].value,w['签核台账']['H3'].value,w['区域底册']['F2'].value]
    for i in range(5,10):
        values.extend([s[f'C{i}'].value,s[f'D{i}'].value])
    w.close()
    return values


def formula_gate(folder,src,states,variants):
    base=src/'review.xlsx'
    inputs,outputs=folder/'inputs',folder/'outputs'
    inputs.mkdir(parents=True)
    outputs.mkdir()
    check={}
    for case in CASES:
        rows=[]
        for probe in PROBES:
            file=inputs/(case+'_'+probe+'.xlsx')
            w=load_workbook(base)
            change(w,case)
            name=w.defined_names.get(NAME)
            locked=bool(name and name.hidden and list(name.destinations)==[(CALC,'$G$2')])
            expectation=intervene(w,probe,states[1]['total'])
            w.save(file)
            w.close()
            rows.append(dict(file=file.name,sha256=digest(file),probe=probe,expected=expectation))
        check[case]=dict(name_preserved=locked,probes=rows)
    for label,file,amount in variants:
        w=load_workbook(file)
        out=inputs/(label+'.xlsx')
        truth=intervene(w,'base',amount)
        w.save(out)
        w.close()
        check[label]=dict(name_preserved=True,probes=[dict(file=out.name,sha256=digest(out),
                          probe='base',expected=truth)])
    engine=sandbox(inputs,outputs)
    for case,item in check.items():
        for trial in item['probes']:
            trial['actual']=observe(outputs/trial['file'])
            trial['diff']=[i for i,(left,right) in enumerate(zip(trial['actual'],trial['expected'],strict=True))
                          if left!=right]
        item['failed_probes']=[t['probe'] for t in item['probes'] if t['diff']]
        item['pass']=item['name_preserved'] and not item['failed_probes']
        item['wanted']=case not in CASES[2:]
    targets={'constant':'new_hours','ref_error':'base','shift':'base','prior_rate':'stale_hours',
             'broken_name':'name_source'}
    accepted=all(x['pass']==x['wanted'] for x in check.values()) and all(
        probe in check[c]['failed_probes'] for c,probe in targets.items())
    result=dict(accepted=accepted,engine=engine,columns=['发布','预留','总额','间接引用','对账差额',
             '工时流水','签核台账','区域底册']+[f'{c}{i}' for i in range(5,10) for c in 'CD'],
             cases=check,targets=targets)
    write(folder/'behavior.json',result)
    return result
