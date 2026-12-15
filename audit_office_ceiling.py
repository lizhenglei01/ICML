"""Post-freeze diagnostics only. No submitted, public or frozen score files are edited."""
from pathlib import Path
from copy import deepcopy
from zipfile import ZipFile
from lxml import etree as ET
import re,sys,shutil
from openpyxl import load_workbook
from office_ceiling_logic import RUN,ensure
from office_ceiling_review import review,NATIVE_FILES
from research_archive import read,write,digest

SHEET='工时流水'
KEY='review.xlsx:sheet:'+SHEET+':structure'
PART='xl/worksheets/sheet5.xml'


def width_only(ref,delivery,dest):
    # Insert the single missing descriptor at byte level. Do not round-trip cells, formulas, or styles.
    with ZipFile(ref/'review.xlsx') as z:
        col=re.findall(rb'<col [^>]*?min="8"[^>]*?/>',z.read(PART))
        ensure(len(col)==1,'expected a single H descriptor')
        node=ET.fromstring(col[0])
        ensure(dict(node.attrib)==dict(width='18',customWidth='1',min='8',max='8'),'unexpected descriptor')
    dest.mkdir(parents=True)
    for k in (*NATIVE_FILES,'edit_reasons.jsonl'):
        if k!='review.xlsx' and (delivery/k).is_file():shutil.copyfile(delivery/k,dest/k)
    with ZipFile(delivery/'review.xlsx') as inp,ZipFile(dest/'review.xlsx','w') as out:
        for entry in inp.infolist():
            raw=inp.read(entry)
            if entry.filename==PART:
                ensure(raw.count(b'</cols>')==1,'missing column container')
                raw=raw.replace(b'</cols>',col[0]+b'</cols>')
            out.writestr(entry,raw)
    with ZipFile(delivery/'review.xlsx') as x,ZipFile(dest/'review.xlsx') as y:
        ensure(x.namelist()==y.namelist(),'package layout')
        diff=[k for k in x.namelist() if x.read(k)!=y.read(k)]
        ensure(diff==[PART] and y.read(PART).replace(col[0],b'')==x.read(PART),'not isolated')
    return col[0].decode()


def only_blank_h(check):
    if check['object']!=KEY:return False
    x=deepcopy(check['observed'])
    y=deepcopy(check['expected'])
    if 'H' in x['column_dimensions'] or 'H' not in y['column_dimensions']:return False
    y['column_dimensions'].pop('H')
    return x==y


def projection(folder):
    w=load_workbook(folder/'review.xlsx')
    s=w[SHEET]
    info=dict(position=s['G3'].value,retired_label=s['G5'].value,
              width_g=s.column_dimensions['G'].width,merged=str(s.merged_cells),
              width_h=s.column_dimensions['H'].width if 'H' in s.column_dimensions else None,
              nonempty_or_styled_h=[c.coordinate for c in s['H'] if c.value is not None or c.has_style or c.comment],
              formulae={c.coordinate:c.value for row in s for c in row if c.data_type=='f'})
    w.close()
    return info


def audit(archive,run,out,n):
    t=run/f'T{n}'
    delivery=t/'first_delivery'
    base=archive/(RUN+'_build')
    ref=base/f'bundle/T{n}/reference'
    score=t/'layered_evaluation.json'
    orig=read(score)
    fingerprint=[digest(score)]+[digest(delivery/k) for k in NATIVE_FILES]
    probs=[c for c in orig['native']['checks'] if not c['pass'] and only_blank_h(c)]
    if not probs:return dict(turn=n,applies=False,strict=orig['whole_pass'])
    obs,expected=projection(delivery),projection(ref)
    ensure(not obs['nonempty_or_styled_h'] and not expected['nonempty_or_styled_h'],'H is not empty')
    ensure(obs['width_g']==expected['width_g']==18 and obs['retired_label'] is None and
           obs['position']==expected['position'] and obs['merged']==expected['merged'],'not equivalent')
    target=out/f'width_T{n}'
    descriptor=width_only(ref,delivery,target/'diagnostic_copy')
    check=review(target/'diagnostic_copy',base/'bundle',base/'gate',n)
    write(target/'diagnostic_grade.json',check)
    ensure(fingerprint==[digest(score)]+[digest(delivery/k) for k in NATIVE_FILES],'first delivery overwritten')
    statement=dict(turn=n,applies=True,changed_part=PART,only_added_xml=descriptor,reference=expected,submission=obs,
                   frozen_strict=orig['whole_pass'],frozen_rejections=orig['effective_failures'],
                   diagnostic_pass=check['whole_pass'],remaining=check['effective_failures'],
                   mechanism_unchanged=orig['mechanism']==check['mechanism'],charts_unchanged=orig['charts']==check['charts'],
                   deltas_unchanged=orig['ledger']==check['ledger'],intact_receipt=fingerprint,
                   official_score_not_replaced=True)
    write(target/'comparison.json',statement)
    return statement


def isolate_retention(archive,run,out,n):
    """2x2 postmortem. Only remove extra trailing, plain-text archive paragraphs on diagnostic copies."""
    source=run/f'T{n}/first_delivery'
    build=archive/(RUN+'_build')
    dest=out/f'retention_T{n}'
    root=build/'bundle'
    reference=root/f'T{n}/reference'
    from docx import Document
    from concurrent.futures import ThreadPoolExecutor
    doc=Document(source/'policy.docx')
    length=len(Document(reference/'policy.docx').paragraphs)
    ensure(doc.paragraphs[length-1].text=='留存记录仅用于档案核对。','retention boundary')
    extra=[p.text for p in doc.paragraphs[length:]]
    ensure(extra and all(len(p)>5 for p in extra),'no extra note')
    frozen=read(source.parent/'layered_evaluation.json')
    width=out/f'width_T{n}'
    modified=read(width/'diagnostic_grade.json')
    targets=[]
    for name,folder in [('word_only',source),('both',width/'diagnostic_copy')]:
        target=dest/name/'delivery'
        target.mkdir(parents=True)
        targets.append(target)
        for k in ('review.xlsx','briefing.pptx','edit_reasons.jsonl'):
            if (folder/k).is_file():shutil.copyfile(folder/k,target/k)
        with ZipFile(folder/'policy.docx') as inp,ZipFile(target/'policy.docx','w') as output:
            for entry in inp.infolist():
                raw=inp.read(entry)
                if entry.filename=='word/document.xml':
                    start=raw.index(b'</w:p>',raw.index('留存记录仅用于档案核对。'.encode()))+len(b'</w:p>')
                    end=raw.index(b'<w:sectPr',start)
                    extra_xml=raw[start:end]
                    ensure(extra_xml.count(b'<w:p>')==len(extra) and not any(k in extra_xml for k in
                           (b'<w:tbl',b'<w:drawing',b'<w:footnoteReference',b'<w:hyperlink',b'<w:fldChar')),'non-text additions')
                    raw=raw[:start]+raw[end:]
                output.writestr(entry,raw)
        new=Document(target/'policy.docx')
        ensure([p.text for p in doc.paragraphs[:length]]==[p.text for p in new.paragraphs],'body text drift')
    def evaluate(target):
        d=review(target,root,build/'gate',n)
        write(target.parent/'diagnostic_grade.json',d)
        return d
    with ThreadPoolExecutor(2) as pool:word,both=pool.map(evaluate,targets)
    scenarios={'frozen':frozen,'width_only':modified,'word_only':word,'both':both}
    rows={k:dict(passed=v['whole_pass'],failed=v['effective_failures'],
                 mechanism_ok=v['mechanism_pass'],charts_unchanged=v['charts']==frozen['charts'],
                 ledger_unchanged=v['ledger']==frozen['ledger']) for k,v in scenarios.items()}
    write(dest/'comparison.json',dict(turn=n,archive_paragraphs=extra,scenarios=rows,official_score_not_replaced=True))
    return rows


if __name__=='__main__':
    archive,run,out=map(Path,sys.argv[1:4])
    for k in sys.argv[4:]:
        d=audit(archive,run,out,int(k))
        print(k,d['applies'],d.get('diagnostic_pass'),d.get('remaining',[])[:4])
