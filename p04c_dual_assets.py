"""Local candidate derivatives. Versioned text-only transplant, no solver edits."""
from collections import Counter
from copy import copy, deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import re
import shutil
import subprocess
import unicodedata

import fitz
from lxml import etree as ET
from pptx import Presentation
from openpyxl import load_workbook

from ceiling2_policy import independent, mapped, plan, resolve, trajectory
from chart_approval_conflict_build import read_facts
from chart_applicability_leak_audit import audit_public
from guidance_material import ensure, public_parts, scan
from p04c_dual_gate import LINKS, RUN
from p04c_material import PPT, XLS, DOC, SIGNED, graph_proof, units
from p04c_precheck import RULES
from research_archive import digest, read

P='{http://schemas.openxmlformats.org/presentationml/2006/main}'
X='{http://schemas.openxmlformats.org/drawingml/2006/main}'
RECORD=re.compile(r'(JC-\d+) / (LX-\d+) · 第 (\d+) 稿 · (双签|草拟) · 本接件采用 (S-\d+)。')
ANCHOR=re.compile(r'交接锚点 (V\d+) — (JC-\d+) / (LX-\d+)')
PARENT={'A':'B','B':'B','C':'D','D':'D'}


def relocate(deck, dest):
    # Keep original chart, left anchor text and all IDs intact. Split its
    # otherwise empty lower band horizontally, using a plain right text box.
    moves={}
    with ZipFile(deck) as old, ZipFile(dest,'w') as new:
        new.comment=old.comment
        for page,slide in enumerate(Presentation(deck).slides,1):
            if not slide.has_notes_slide:
                continue
            part=str(slide.part.partname)[1:]
            notes=str(slide.notes_slide.part.partname)[1:]
            xml=ET.fromstring(old.read(part))
            note=ET.fromstring(old.read(notes))
            paras=[p for p in note.iter(X+'p') if SIGNED.fullmatch(''.join(p.itertext()))]
            tree=xml.find('.//'+P+'spTree')
            anchor,=[sp for sp in tree.findall(P+'sp') if ANCHOR.fullmatch(''.join(sp.itertext()))]
            view,jc,lane=ANCHOR.fullmatch(''.join(anchor.itertext())).groups()
            ensure(len(paras)==2 and all(''.join(p.itertext()).startswith(jc+' / '+lane+' ·') for p in paras),page)
            anchor.find('.//'+X+'ext').set('cx',str(426*9525))
            box=deepcopy(anchor)
            box.find('.//'+P+'cNvPr').attrib.update({'id':'6','name':'TextBox 5'})
            box.find('.//'+X+'off').set('x',str(492*9525))
            box.find('.//'+X+'ext').set('cx',str(718*9525))
            body=box.find(P+'txBody')
            body.remove(body.find(X+'p'))
            fmt=body.find(X+'bodyPr')
            fmt.clear()
            fmt.attrib.update({'wrap':'square','anchor':'t'})
            ET.SubElement(fmt,X+'noAutofit')
            for para in paras:
                para.getparent().remove(para)
                run=para.find(X+'r')
                run.insert(0,ET.Element(X+'rPr',sz='1400'))
                body.append(para)
            tree.append(box)
            for path,node in ((part,xml),(notes,note)):
                moves[path]=ET.tostring(node,encoding='UTF-8',xml_declaration=True,standalone=True)
        ensure(len(moves)==24,'page count')
        for info in old.infolist():
            new.writestr(copy(info),moves.get(info.filename,old.read(info)))
    return set(moves)


def read_deck(deck):
    rows={}
    for page,slide in enumerate(Presentation(deck).slides,1):
        if not slide.has_notes_slide:
            continue
        visible=[p.text for s in slide.shapes if s.has_text_frame for p in s.text_frame.paragraphs]
        note=[p.text for p in slide.notes_slide.notes_text_frame.paragraphs]
        (view,jc,lane),=[m.groups() for t in visible if (m:=ANCHOR.fullmatch(t))]
        signed=[t for t in visible+note if SIGNED.fullmatch(t)]
        draft=[t for t in note if '草拟' in t]
        ensure(len(signed)==2 and len(draft)==1 and all(
            RECORD.fullmatch(t).groups()[:2]==(jc,lane) for t in signed+draft), (view,'alignment'))
        ensure(view not in rows,'duplicate view')
        rows[view]=dict(page=page,anchor=f'交接锚点 {view} — {jc} / {lane}',
                        slide_part=str(slide.part.partname)[1:],note_part=str(slide.notes_slide.part.partname)[1:],
                        signed=signed,draft=draft[0],visible=sum(t in visible for t in signed),
                        in_notes=sum(t in note for t in signed))
    ensure(len(rows)==12,'handoff count')
    return rows


def render_check(deck, rows):
    """The PDF is a disposable visibility probe, not a public input."""
    with TemporaryDirectory() as tmp:
        folder=Path(tmp)
        subprocess.run(['libreoffice','-env:UserInstallation='+(folder/'profile').as_uri(),
                        '--headless','--convert-to','pdf','--outdir',tmp,str(deck.resolve())],
                       check=True,capture_output=True,timeout=100)
        def norm(t):
            return re.sub(r'\s+','',unicodedata.normalize('NFKC',t))
        with fitz.open(folder/'briefing.pdf') as pdf:
            ensure(len(pdf)==30,'page drift')
            checks={}
            for view,r in rows.items():
                pg=pdf[r['page']-1]
                text=norm(pg.get_text())
                ensure(all(text.count(norm(t))==1 for t in [r['anchor'],*r['signed']]) and
                       norm(r['draft']) not in text,(view,pg.get_text()[-420:]))
                lines=[line for block in pg.get_text('dict')['blocks'] for line in block.get('lines',[])]
                bounds={}
                for label,t in zip(('anchor','record_1','record_2'),[r['anchor'],*r['signed']]):
                    rect,=[fitz.Rect(x['bbox']) for x in lines if norm(''.join(
                        s['text'] for s in x['spans']))==norm(t)]
                    ensure(pg.rect.contains(rect) and rect.y0>pg.rect.height*0.77 and
                           rect.y1<pg.rect.height*0.955,(view,label,rect))
                    ensure(all(not rect.intersects(fitz.Rect(box)) for box in bounds.values()),'overlap')
                    bounds[label]=list(rect)
                checks[view]=dict(page=r['page'],bounds_pt=bounds,exact_and_visible=True)
            return dict(engine='LibreOffice PDF / MuPDF',pages=len(pdf),views=checks)


def extract(folder, deck_rows):
    # Only the carrier adapter changes. Both engines consume the public facts.
    raw,_,hints=read_facts(folder)
    ensure(not hints,'embedded handoff hints')
    w=load_workbook(folder/XLS)
    for ws in w:
        for title,value in ws.iter_rows(min_col=1,max_col=2,values_only=True):
            if str(title).startswith('签批归档 '):
                fields=value.split(' / ')
                for i in (3,5):
                    fields[i]=int(fields[i])
                raw['signatures'][title.split()[-1]]=tuple(fields)
    raw['time_lanes']=[]
    panel=w['区域底册']
    roster=[]
    for span in panel.merged_cells.ranges:
        if span.min_col==span.max_col==1 and span.min_row>=6:
            for r in range(span.min_row,span.max_row+1):
                roster.append((panel.cell(span.min_row,1).value,*(panel.cell(r,k).value for k in (2,3,4))))
    queue=list(w['签核台账'].iter_rows(min_row=6,max_row=29,max_col=5,values_only=True))
    w.close()
    memos=[]
    for row in deck_rows.values():
        for text in row['signed']+[row['draft']]:
            j,l,r,status,basis=RECORD.fullmatch(text).groups()
            memos.append((j,l,int(r),status,basis))
    text='\n'.join(t for vs in units(folder).values() for t in vs)
    normal,=re.findall(r'以 (S-\d+) 为常规',text)
    number,=re.findall(r'授权线为合计(.)份（含）',text)
    return raw,dict(panel=sorted(roster),queue=queue,memos=memos,threshold='一二三四五六七八九'.index(number)+1,
                    default=normal)


def compute(raw,reg,verify=True):
    decision=resolve(reg)
    if verify:
        ensure(decision==independent(reg),'SQL mismatch')
    state=trajectory(mapped(raw,decision),plan()[2][:1],verify=verify)[0]
    return decision,state


def hashed_parts(folder):
    parts={}
    for fn in (DOC,XLS,PPT):
        with ZipFile(folder/fn) as z:
            parts.update({fn+'/'+k:sha256(z.read(k)).hexdigest() for k in z.namelist()})
    return parts


def build(root, out, f, old):
    import json
    original=root/'guidance_dispersion_20261216/frozen/b_build/bundle'
    state=read(original/'T1/state.json')
    public={}
    audit={}
    reference=None
    for a in 'BDAC':
        parent=LINKS[PARENT[a]]
        source=f/'candidates'/parent/'public'
        folder=out/'candidates'/a/'public'
        folder.mkdir(parents=True)
        public[a]=folder
        modified=set()
        for name in [DOC,XLS,PPT,'instruction.md']:
            if name==PPT and a in 'AC':
                modified=relocate(source/name,folder/name)
            else:
                shutil.copyfile(source/name,folder/name)
        hashes={p.name:digest(p) for p in folder.iterdir()}
        base=old['equivalence']['candidates'][parent]['public_sha256']
        ensure({k for k in hashes if hashes[k]!=base[k]}==({PPT} if modified else set()),a)
        parts=hashed_parts(folder)
        before=hashed_parts(source)
        ensure(parts.keys()==before.keys() and {k for k in parts if parts[k]!=before[k]}==
               {PPT+'/'+k for k in modified},'unexpected mutation')
        rows=read_deck(folder/PPT)
        ensure(all((r['visible'],r['in_notes'])==((2,0) if modified else (0,2)) for r in rows.values()),a)
        ensure(all({k:v for k,v in r.items() if k not in ('visible','in_notes')}==
                   {k:v for k,v in rows[view].items() if k not in ('visible','in_notes')}
                   for view,r in read_deck(source/PPT).items()),'content/order drift')
        raw,reg=extract(folder,rows)
        if reference is None:
            reference=(raw,reg)
        ensure(reference==(raw,reg),'fact mismatch')
        _,got=compute(raw,reg)
        ensure(json.loads(json.dumps(got))=={k:state[k] for k in got},'oracle mismatch')
        graph=graph_proof(original,folder,parent)
        pub=public_parts(folder,folder/'instruction.md')
        text='\n'.join(s for vals in pub.values() for s in vals)
        ensure(Counter(SIGNED.findall(text))==Counter(old['endpoints']['signed']),'fact inventory')
        ensure(all(text.count(t)==1 for t in RULES.values()) and not scan(pub),'clause or hints')
        leak=audit_public(folder,state['live'],list(rows),{},forbidden_values=(RUN,'Co-Path','Indep-Path','p0_4c','top_claims'))
        ensure(leak['fixed_metadata_pass'] and leak['private_boundary_pass'] and leak['prompt_has_no_views'],'leak')
        ensure(not any(sorted(v)==sorted(state['live']) for v in leak['order_probes'].values()),'order')
        for doc,flags in leak['metadata'].items():
            ensure(not any(flags[k] for k in ('explicit_highlights','hidden_sheets','excel_nonempty_formula_caches')),doc)
            ensure(flags['comment_components']==(['xl/comments/comment1.xml','xl/drawings/commentsDrawing1.vml']
                    if doc==XLS else []) and flags['conditional_formats']==int(doc==XLS),'original extras')
        audit[a]=dict(parent=parent,sha256=hashes,part_sha256=parts,changed_ppt_parts=sorted(modified),
                      page_records=rows,graph=graph,all_facts_match=True,matched_frozen_fields=sorted(got),
                      worlds=len(got['worlds']),published=got['live'],total=got['total'],original_solver=True,
                      rule_count=len(RULES),all_tracked_rules_once=True,solver_hint_hits=scan(pub),
                      metadata=leak['metadata'],page_probes=leak['order_probes'],no_prompt_views=True,
                      private_marker_hits=leak['private_marker_locations'],existing_comment_and_cf_only=True)
    for a,b in [('A','C'),('B','D')]:
        ensure(audit[a]['sha256'][PPT]==audit[b]['sha256'][PPT],'fact arm identity')
    audit['render']=render_check(public['A']/PPT,audit['A']['page_records'])
    audit['render']['also_applies_to']='C (identical PPTX bytes)'
    return public, audit, reference
