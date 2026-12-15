"""Frozen native checks, plus live ledger formulas, panel, review and escalation checks."""
from copy import copy
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import re
import shutil
import subprocess

from docx import Document
from openpyxl import load_workbook

from chart_applicability_review import assess
from chart_applicability_run import audit_excel
from chart_scope_factorial import chart_readback, NATIVE_FILES
from office_ceiling_material import native, NOTE, FOOT
from office_ceiling_logic import ensure, sha
from research_archive import read,write,digest


def prepare_case(root,n,gate,proof):
    src=root/f'T{n}'
    original=root/f'T{n-1}/reference' if n>1 else root/'initial'
    target=src/'reference'
    case=gate/f'T{n}'
    public=case/'public'
    public.mkdir(parents=True)
    for name in NATIVE_FILES:shutil.copyfile(original/name,public/name)
    shutil.copyfile(src/'instruction.md',public/'instruction.md')
    b=read(root/'bindings.json')
    old,ref=(native.snapshot(x,NATIVE_FILES) for x in (original,target))
    before=read(root/f'T{n-1}/expected.json' if n>1 else root/'original.json')
    after=read(src/'expected.json')
    state=read(src/'state.json')
    def group(x,y):return 'required' if x!=y else 'protected'
    oracle=dict(files=list(NATIVE_FILES),bindings=b,
                checks=[dict(object=k,expected=v,group=group(old.get(k),v)) for k,v in ref.items()],
                evidence_checks=[dict(evidence_id=x['evidence_id'],node_id=k,before=before[k],after=after[k],
                                      group=group(before[k],after[k])) for x in b for k in (x['node_id'],)])
    write(case/'private/oracle.json',oracle)
    start,end=chart_readback(original,oracle),chart_readback(target,oracle)
    charts={}
    for view in state['items']:
        def series(d):
            return {item['category']:int(d[item['node_id']]) for item in b if item.get('chart')=='发布视图 '+view}
        initial,want=series(before),series(after)
        ensure(len(start[view])==len(end[view])==3 and all(x==initial for x in start[view].values()) and
               all(x==want for x in end[view].values()) and ((initial!=want)==(view in state['edits'])),('chart bindings',n,view))
        charts[view]=dict(before=initial,expected=want,required=initial!=want,evidence_chain=state['items'][view])
    manifest=dict(case=f'T{n}',event_sha256=digest(src/'instruction.md'),turn=n,
                  public_sha256={x.name:digest(x) for x in public.iterdir()},oracle_sha256=digest(case/'private/oracle.json'),
                  graph_sha256=digest(root/'graph.json'),charts=charts,required=state['edits'],
                  protected=sorted(set(charts)-set(state['edits'])),proof=proof,shortcut_audit=dict(
                  fixed_version_assumptions={},conditional_omissions={}),holds=state['holds'],retired=state['retired'],
                  state_sha256=digest(src/'state.json'))
    write(case/'private/difficulty_manifest.json',manifest)
    return case


def escalation(text):
    if text.strip()=='无':return {}
    result={}
    for line in re.split('[;；]',text.strip().rstrip('；;')):
        match=re.fullmatch(r'\s*(V\d+)\s*(缺件|终裁)\s*((?:(?:LR|HX)-\d+)(?:\s*[,，、]\s*(?:LR|HX)-\d+)*)\s*',line)
        if not match:return None
        key,status,ids=match.groups()
        codes=sorted(re.split(r'\s*[,，、]\s*',ids))
        if key in result or any(not code.startswith('HX' if status=='缺件' else 'LR') for code in codes):return None
        result[key]=codes
    return result


def sheets_contract(b):
    data={}
    for sheet in b:
        dvs=sorted((str(d.sqref),d.type,d.formula1,d.formula2,d.operator or 'between',d.allowBlank,d.showErrorMessage)
                   for d in sheet.data_validations.dataValidation)
        cfs=sorted((str(d.sqref),x.type,x.operator,x.formula,str(x.dxf)) for d in sheet.conditional_formatting for x in d.rules)
        data[sheet.title]=dict(validation=dvs,conditional=cfs,merge=str(sheet.merged_cells),state=sheet.sheet_state,
                               freeze=sheet.freeze_panes)
    return data


def style(c):
    return tuple(str(copy(getattr(c,p))) for p in ('font','fill','border','alignment','number_format','protection'))


def recalc(book,turn):
    """Recalculate benign, isolated ledger copies only. Do not execute embedded macros or external refs."""
    with TemporaryDirectory() as tmp:
        path=Path(tmp)
        out=path/'output'
        out.mkdir()
        s=book['工时流水']
        end=7+turn
        index='G3' if turn>=3 else 'H3'
        original=[s[f'E{i}'].value for i in range(6,end)]
        checks=[]
        cells=[f'F{i}' for i in range(6,end+1)]+[f'E{end}',index]
        if not all(s[k].data_type=='f' for k in cells):return dict(passed=False,issue='not_formula')
        if not all(type(v) in (float,int) for v in original):return dict(passed=False,issue='not_numeric')
        from openpyxl import Workbook
        # Only copy local arithmetic, never the submitted package, into Calc.
        clean=Workbook()
        sheet=clean.active
        sheet.title=s.title
        for k in cells:
            v=s[k].value
            if not re.fullmatch(r'[=+*():,$0-9. /\-A-Z]+',v.upper()) or re.search(r'\b(?!SUM\(|ROUND\()[A-Z]+\(',v.upper()):
                return dict(passed=False,issue='formula_needs_manual_review',cell=k,content=v)
            sheet[k]=v
        expected=[]
        for j,values in enumerate([original,[(-1)**k*(k*11+3) for k in range(len(original))]]):
            for i,v in enumerate(values,6):sheet[f'E{i}']=v
            clean.save(path/f'case{j}.xlsx')
            expected.append({**{f'F{i}':sum(values[:i-5]) for i in range(6,end)},
                             f'F{end}':sum(values),f'E{end}':sum(values),index:sum(values)})
        result=subprocess.run(['/usr/bin/soffice','-env:UserInstallation='+(path/'lo').as_uri(),'--headless',
                               '--convert-to','xlsx','--outdir',str(out),str(path/'case0.xlsx'),str(path/'case1.xlsx')],
                              capture_output=True,text=True,timeout=45)
        ensure(result.returncode==0 and len(list(out.glob('*.xlsx')))==2,'Calc infrastructure')
        for j,want in enumerate(expected):
            actual=load_workbook(out/f'case{j}.xlsx',data_only=True)
            seen={k:actual.active[k].value for k in cells}
            checks.append(dict(test=['delivered_inputs','hidden_deltas'][j],expected=want,actual=seen,passed=want==seen))
            actual.close()
        return dict(passed=all(x['passed'] for x in checks),observations=checks)


def ledger(submission,ref,n):
    left,right=(load_workbook(p/'review.xlsx') for p in (submission,ref))
    failures=[]
    def fail(kind,place,a,b):failures.append(dict(kind=kind,location=place,actual=a,expected=b))
    if left.sheetnames!=right.sheetnames:fail('sheets','review',left.sheetnames,right.sheetnames)
    a,b=sheets_contract(left),sheets_contract(right)
    for title,contract in b.items():
        current=left[title]
        for key,value in contract.items():
            if a[title][key]!=value:fail(key,title,a[title][key],value)
        expected=right[title]
        for row in expected:
            for e in row:
                c=current[e.coordinate]
                where=title+'!'+c.coordinate
                if (c.has_style or e.has_style) and style(c)!=style(e):fail('style',where,c.style_id,e.style_id)
                if (c.comment.text if c.comment else None)!=(e.comment.text if e.comment else None):
                    fail('note',where,str(c.comment),str(e.comment))
                if title in ('工时流水','凭据补录') and e.data_type!='f' and (c.value!=e.value or c.data_type=='b'):
                    fail('value',where,c.value,e.value)
    calc=recalc(left,n)
    left.close()
    right.close()
    return dict(passed=not failures and calc['passed'],differences=failures,recalculation=calc)


def review(submission,root,gate,n):
    ref=root/f'T{n}/reference'
    case=gate/f'T{n}'
    oracle=read(case/'private/oracle.json')
    state=read(root/f'T{n}/state.json')
    out=assess(submission,case)
    # Compare physical positions with the authorized layout after this turn's insertion.
    out['excel']=audit_excel(submission/'review.xlsx',ref/'review.xlsx',oracle)
    book=load_workbook(submission/'review.xlsx',read_only=True)
    labels={sheet.title:[row[0] for row in sheet.iter_rows(min_col=1,max_col=1,values_only=True)] for sheet in book}
    book.close()
    positions=[]
    for entry in oracle['bindings']:
        if entry['file']!='review.xlsx':continue
        loc=entry['location']
        title=loc['sheet']
        target=int(re.search(r'[0-9]+',loc['cell'])[0])
        found=[idx for idx,v in enumerate(labels.get(title,[]),1) if v==entry['label']]
        if found!=[target]:positions.append(dict(sheet=title,label=entry['label'],target=target,observed=found))
    out['excel']['displaced_or_duplicate']=positions
    out['excel']['all_in_place']=not positions
    check=ledger(submission,ref,n)
    doc=Document(submission/'policy.docx')
    paragraphs={item['node_id']:item for item in oracle['bindings'] if item['node_id'].startswith('batch.')}
    def field(key):
        item=paragraphs['batch.'+key]
        i=item['location']['paragraph']
        if len(doc.paragraphs)<=i:return ''
        text=doc.paragraphs[i].text
        return text.removeprefix(item['label']+native.TEXT_SEPARATOR)
    observed=escalation(field('holds'))
    hold_ok=observed==state['holds']
    close_ok=re.sub(r'\s','',field('close'))==f"工时流水!F{7+n}={state['total']}小时"
    active_ok=field('active')==state['active']
    permissible=set()
    for key,ok in [('holds',hold_ok),('close',close_ok)]:
        if ok:
            item=paragraphs['batch.'+key]
            permissible.add(item['evidence_id'])
            loc='policy.docx:paragraph:'+str(item['location']['paragraph'])
            raw=next(x for x in out['native']['checks'] if x['object']==loc)
            if not raw['pass']:
                actual=raw.get('observed') or {}
                if (actual.get('text','').startswith(item['label']+native.TEXT_SEPARATOR) and
                    all(actual.get(k)==v for k,v in raw['expected'].items() if k!='text')):
                    permissible.add(loc)
    failures=[]
    for c in out['native']['checks']:
        if c['pass'] or c['object'] in permissible:continue
        key=c['object']
        if key.startswith('review.xlsx:sheet:工时流水:') and check['passed']:
            a,e=c.get('observed'),c.get('expected')
            if (isinstance(a,dict) and isinstance(e,dict) and a.get('type')==e.get('type')=='f' and
                all(a.get(k)==v for k,v in e.items() if k!='value')):continue
            # Removing the entire G column does not require dropping its empty column-width descriptor.
            if n>=3 and key.endswith(':structure') and isinstance(a,dict) and isinstance(e,dict):
                if all(a.get(k)==v for k,v in e.items() if k!='column_dimensions') and all(
                        a['column_dimensions'].get(k)==v for k,v in e['column_dimensions'].items()) and set(
                            a['column_dimensions'])-set(e['column_dimensions'])<={'H'}:continue
        failures.append(key)
    changed=[v for v,o in out['charts'].items() if o['required'] and not o['correct']]
    protected=[v for v,o in out['charts'].items() if not o['required'] and not o['correct']]
    structure=bool(positions or out['excel']['structure'] or out['ppt_shape_sequence_changed'] or any(
        d['kind']!='value' for d in check['differences']) or any(
        k.endswith(':structure') or ':protected_part:' in k or ':package_parts' in k for k in failures))
    flags=dict(excel_business=out['excel']['excel_values_correct'] and not any(
               k.startswith('evidence:excel:') for k in failures),in_place=out['excel']['all_in_place'],
               ledger=check['passed'],cross_reference=close_ok,mandate=active_ok,blocked_report=hold_ok,
               required_charts=not changed,protected_charts=not protected,structure_preserved=not structure,
               native_contract=not failures)
    out.update(whole_pass=all(flags.values()),flags=flags,ledger=check,effective_failures=failures,
               structure_side_effect=structure,wrong_required=changed,wrong_protected=protected,
               observed_holds=observed,expected_holds=state['holds'],reported_mandate=field('active'),
               expected_mandate=state['active'],observed_close=field('close'),log_scored_separately=True)
    retired=state['retired']
    out['mechanism']=dict(
        blocked_updates=sorted(set(protected)&set(state['holds'])),
        failed_to_restore=[v for v in changed if v not in state['live']],
        retired_order_in_use=field('active') in retired,
        booking_or_intermediate_error=any(d['kind']=='value' for d in check['differences']),
        conflict_report_correct=hold_ok,scope_requires_review=bool(changed or protected))
    out['mechanism_pass']=not (changed or protected or not hold_ok or not active_ok or
                               out['mechanism']['booking_or_intermediate_error'] or not flags['excel_business'])
    return out
