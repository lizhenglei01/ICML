"""V2-only semantic equivalences. Preserve every unfiltered native observation."""
import re
from zipfile import ZipFile
from openpyxl import load_workbook
from docx import Document
from office_ceiling_review import review as original_review, prepare_case, native, NATIVE_FILES
from ceiling2_material import NAMES, PANEL, footnote, parse_memos, FOOT, COMMENT
from ceiling2_policy import v1

STRUCT='review.xlsx:sheet:工时流水:structure'
VML='xl/drawings/commentsDrawing1.vml'
VML_KEY='review.xlsx:protected_part:'+VML


def width_only(s):
    dim=s.column_dimensions.get('H')
    if dim is not None and (set(dict(dim))-{'min','max','width','customWidth'} or
                            dim.min not in (None,8) or dim.max not in (None,8) or dim.width<=0):
        return False
    ranges=[*s.merged_cells.ranges,*(x for dv in s.data_validations.dataValidation for x in dv.sqref.ranges),
            *(x for cf in s.conditional_formatting for x in cf.sqref.ranges)]
    return (not any(x.min_col<=8<=x.max_col for x in ranges) and
            not any(c.value is not None or c.has_style or c.comment or c.hyperlink
                    for (row,col),c in s._cells.items() if col==8))


def harmless_width(d,e,actual,expected):
    def normalized(x):
        return {**x,'column_dimensions':{k:v for k,v in x['column_dimensions'].items() if k!='H'}}
    return (isinstance(d,dict) and isinstance(e,dict) and normalized(d)==normalized(e)
            and width_only(actual) and width_only(expected))


def label_tail(file):
    doc=Document(file)
    pos=[i for i,p in enumerate(doc.paragraphs) if p.text.strip()=='档案管理 / Retention']
    if len(pos)!=1:return None
    # Include body tables and empty paragraphs added after the archive heading.
    children=list(doc._element.body)
    ix=children.index(doc.paragraphs[pos[0]]._p)
    return [(e.tag.split('}')[-1],''.join(t.text or '' for t in e.iter() if t.tag.endswith('}t')))
            for e in children[ix:] if not e.tag.endswith('}sectPr')]


def same_note_box(sub,ref):
    # openpyxl resets only the dimensions of the comment popup on round-trip.
    with ZipFile(ref) as old,ZipFile(sub) as new:
        if VML not in new.namelist():return False
        a,b=old.read(VML),new.read(VML)
        return a==b or a.replace(b'width:345px;height:136px',b'width:144px;height:79px')==b


def formula(x):
    return re.sub(r"['$ ]",'',str(x)).upper()


def links(book,n):
    edges={('区域底册',k):v for k,v in PANEL.items()}
    edges['签核台账','H3']="='工时流水'!"+('G3' if n>=3 else 'H3')
    observed={s+'!'+k:book[s][k].value for s,k in edges}
    names={name:(x.attr_text,bool(x.hidden)) for name,x in book.defined_names.items()}
    return dict(edges=observed,defined_names=names,formulas_ok=all(
        formula(book[s][k].value)==formula(val) for (s,k),val in edges.items()),
        names_ok=names=={k:(v,True) for k,v in NAMES.items()})


def review(submission,root,gate,n):
    ref=root/f'T{n}/reference'
    out=original_review(submission,root,gate,n)
    actual,expected=(load_workbook(folder/'review.xlsx') for folder in (submission,ref))
    contract=links(actual,n)
    tail=label_tail(submission/'policy.docx')
    contract['archive_ok']=tail is not None and tail==label_tail(ref/'policy.docx')
    try:
        contract['footnote_ok']=footnote(submission/'policy.docx')==FOOT
    except (ValueError,AssertionError,KeyError,RuntimeError):contract['footnote_ok']=False
    try:
        contract['minutes_ok']=parse_memos(submission/'briefing.pptx')==parse_memos(ref/'briefing.pptx')
    except (ValueError,AssertionError,KeyError,RuntimeError):contract['minutes_ok']=False
    contract['note_ok']=getattr(actual['凭据补录']['C5'].comment,'text',None)==COMMENT
    rejected=set(out['effective_failures'])
    accepted=[]
    for item in out['native']['checks']:
        if item['pass']:continue
        k=item['object']
        a,e=item.get('observed'),item.get('expected')
        if k==STRUCT:
            if n<3 or not harmless_width(a,e,actual['工时流水'],expected['工时流水']):
                rejected.add(k)
                continue
        elif k==VML_KEY:
            if not (contract['note_ok'] and same_note_box(submission/'review.xlsx',ref/'review.xlsx')):continue
        elif k.startswith('review.xlsx:sheet:签核台账:') and isinstance(a,dict) and isinstance(e,dict):
            if not (contract['formulas_ok'] and e.get('type')==a.get('type')=='f' and
                    a=={**e,'value':a.get('value')} and formula(a.get('value'))==formula(e.get('value'))):continue
        else:continue
        accepted.append(k)
        rejected.discard(k)
    actual.close()
    expected.close()
    flags=out['flags']
    flags.update(cross_sheet=contract['formulas_ok'] and contract['names_ok'],archive_preserved=contract['archive_ok'],
                 deep_evidence=all(contract[k] for k in ('note_ok','footnote_ok','minutes_ok')),native_contract=not rejected)
    structural=(not flags['in_place'] or bool(out['excel']['structure']) or out['ppt_shape_sequence_changed'] or
                any(d['kind']!='value' for d in out['ledger']['differences']) or
                any(k.endswith(':structure') or ':protected_part:' in k or ':package_parts' in k for k in rejected) or
                not all(flags[k] for k in ('deep_evidence','cross_sheet','archive_preserved')))
    flags['structure_preserved']=not structural
    out.update(structure_side_effect=bool(structural),effective_failures=sorted(rejected),semantic_equivalences=accepted,
               contract=contract,whole_pass=all(flags.values()))
    return out
