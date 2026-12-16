"""Grade GD-581 by exposed business objects. Never compare serialized documents."""
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
from tempfile import TemporaryDirectory
import re
from decimal import Decimal, InvalidOperation
from docx import Document
from openpyxl import load_workbook
from pptx import Presentation
from paired_formula import audit_formulae
from paired_grade import carriers
from office_ceiling_review import sheets_contract,style,escalation
from memory_recalc import sandbox,read_values
from report_ceiling2 import xml_triplets
from research_archive import read,digest
from guidance_material import FILES,footnote,xml,W

BOOK='review.xlsx'
WORD='policy.docx'
DECK='briefing.pptx'
ISS='复核报表 · Issued review'
LOG='工时流水'
ARCH='档案核对 · Archive check'
OPEN={ISS:{'B'+str(i) for i in range(4,9)}, LOG:{'B7','C7','D7','E7'},'凭据补录':{'C'+str(i) for i in range(6,12)}}

def word(path):
    d=Document(path)
    text=[p.text for p in d.paragraphs]
    fields=[]
    for i in range(98,104):
        head,sep,val=text[i].partition(' — ')
        text[i]=head+sep
        fields.append(val.strip())
    parsed=xml(ZipFile(path).read('word/document.xml'))
    return dict(paragraphs=text,levels=[p.style.name for p in d.paragraphs],
        flow=[e.tag.split('}')[-1] for e in parsed.find(W+'body')],
        tables=[[[c.text for c in r.cells] for r in tab.rows] for tab in d.tables],
        notes=footnote(path),anchors=[(i,[e.get(W+'id') for e in p._p.iter(W+'footnoteReference')]) for i,p in enumerate(d.paragraphs) if list(p._p.iter(W+'footnoteReference'))]),fields

def deck(path):
    p=Presentation(path)
    body=[]
    for i,s in enumerate(p.slides):
        for j,x in enumerate(s.shapes):
            k=f'{i+1}/{j+1}'
            val=None
            if x.has_text_frame:val=x.text
            if x.has_table:
                val=[[c.text for c in row.cells] for row in x.table.rows]
                if len(val)==5 and len(val[1])==2 and val[1][0].startswith('hotels-'):
                    for row in val[1:]:row[1]='*'
            if x.has_chart:
                val=(str(x.chart.chart_type),[t.name for t in x.chart.series],
                    [c.label for c in x.chart.plots[0].categories])
            body.append((k,x.shape_type,val))
        body.append(('notes',i,s.notes_slide.notes_text_frame.text if s.has_notes_slide else None))
    embeds=[]
    with ZipFile(path) as z:
        for n in sorted(z.namelist()):
            if not n.endswith('.xlsx'):continue
            w=load_workbook(BytesIO(z.read(n)))
            embeds.append([(sh.title,sh.sheet_state,sorted((c.coordinate,c.value,c.comment.text if c.comment else '')
              for c in sh._cells.values() if (c.value is not None or c.comment) and c.coordinate not in ('B2','B3','B4','B5'))) for sh in w])
            w.close()
    return body,embeds

def book(w):
    values,comments={},{}
    for s in w:
        for c in s._cells.values():
            key=s.title+'!'+c.coordinate
            if c.comment:comments[key]=c.comment.text
            if c.value is not None and c.coordinate not in OPEN.get(s.title,()):
                values[key]=('formula',) if c.data_type=='f' else (c.data_type,c.value)
    defs=sorted((s,n,v.attr_text,bool(v.hidden)) for s,obj in [('',w)]+[(sh.title,sh) for sh in w] for n,v in obj.defined_names.items())
    return dict(cells=values,comments=comments,names=defs,order=w.sheetnames,structures=sheets_contract(w),
       row_style=[style(c) for c in w[LOG]['B7:F7'][0]],hidden=[(s.title,i) for s in w for d in (s.row_dimensions,s.column_dimensions) for i,o in d.items() if o.hidden])

def recalc(path):
    with TemporaryDirectory() as t:
        a,b=Path(t)/'in',Path(t)/'out'
        a.mkdir();b.mkdir()
        reports=[]
        for name in ('current','perturbed','delta'):
            w=load_workbook(path)
            s=w[LOG]
            if name=='perturbed':
                s['E6']=3;w['区域底册']['B6']=None;w['签核台账']['H4']=-2;w[ARCH]['B4']=7
            if name=='delta':s['E7']=-9
            total=s['E6'].value+s['E7'].value
            expected=[total]*4+([11,-2] if name=='perturbed' else [12,0])+[s['E6'].value,total,total,14 if name=='perturbed' else 12]
            f=name+'.xlsx'
            w.save(a/f);w.close()
            reports.append(dict(file=f,expected=expected,input_sha=digest(a/f)))
        engine=sandbox(a,b)
        for r in reports:
            out=b/r['file']
            w=load_workbook(out,data_only=True)
            vals=read_values(out,1)+[w[LOG][x].value for x in ['F6','F7','E8']]+[w[ARCH]['B6'].value]
            r.update(actual=vals,ok=vals==r['expected'],output_sha=digest(out))
            w.close()
        return dict(no_network=True,engine=engine,original_sha=digest(path),tests=reports,passed=all(r['ok'] for r in reports))

def number(x,y):
    try:return Decimal(x.replace(',',''))==Decimal(y)
    except InvalidOperation:return False

def grade(first,root,gate,n,*,calc=True):
    ref=root/'T1/reference'
    state=read(root/'T1/state.json')
    a,f=word(first/WORD);b,g=word(ref/WORD)
    flags={'word_'+k:a[k]==v for k,v in b.items()}
    w,v=[load_workbook(z/BOOK) for z in (first,ref)]
    x,y=book(w),book(v)
    flags.update({'excel_'+k:x[k]==z for k,z in y.items()})
    deps=audit_formulae(w,v,1)
    flags['formulae']=all(row['ok'] for row in deps)
    flags['ppt_structure']=deck(first/DECK)==deck(ref/DECK)
    flags['auxiliary']=all(carriers(first/k)==carriers(ref/k) for k in FILES)
    changes={k:dict(actual=x['cells'].get(k),required=y['cells'].get(k)) for k in set(x['cells'])|set(y['cells']) if x['cells'].get(k)!=y['cells'].get(k)}
    row={sh+'!'+addr:w[sh][addr].value for sh in OPEN for addr in sorted(OPEN[sh])}
    reported=escalation(f[3])
    expected=xml_triplets(ref/DECK);submitted=xml_triplets(first/DECK)
    diff={k:[t for t in expected[k] if expected[k][t]!=submitted[k][t]] for k in expected}
    business={'word_results':f[0]==g[0] and number(f[1],g[1]) and number(f[2],g[2]),
        'holds':reported==state['holds'],'order':f[4]==g[4],
        'carry':re.sub(r'\s+','',f[5])==re.sub(r'\s+','',g[5]),
        'changed_charts':all(not diff[k] for k in state['edits']),
        'protected_charts':all(not diff[k] for k in expected if k not in state['edits'])}
    for sh,keys in OPEN.items():
        business[sh]=all(w[sh][addr].value==v[sh][addr].value for addr in keys)
    w.close();v.close()
    if calc:
        evidence=recalc(first/BOOK)
        flags['recalc']=evidence['passed']
        business['computed_total']=evidence['tests'][0]['actual'][:4]==[state['total']]*4
    else:evidence=None
    office=all(flags.values()) if calc else None
    return dict(whole_pass=office,office_pass=office,mechanism_pass=all(business.values()),business_pass=all(business.values()),
        flags=flags,business=business,readonly_deltas=changes,word_fields=f,expected_word_fields=g,reported=reported,
        holds=state['holds'],business_cells=row,triplets=submitted,expected=expected,differences=diff,dependencies=deps,recalc=evidence)
