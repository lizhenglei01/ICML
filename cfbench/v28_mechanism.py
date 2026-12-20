"""Deterministic offline v28 M4/M5 fixture builder and independent semantic checks."""
from __future__ import annotations
import json, hashlib, random, shutil, zipfile
from pathlib import Path
from openpyxl import Workbook, load_workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.workbook.defined_name import DefinedName
from docx import Document
from pptx import Presentation

ROOT=Path(__file__).resolve().parents[1]/'artifacts_research_archive/phase3_mechanism_local/data_v28'
SEED=20261221

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def fact(seed, project, field):
    r=random.Random(f'{seed}:{project}:{field}')
    return r.randint(10,30) if field=='capacity' else f'2027-{r.randint(1,9):02}-01'
def build(root=ROOT):
    root=Path(root); root.mkdir(parents=True,exist_ok=True); manifest=[]
    for mech in ('M4-v2','M5-v2'):
      for scale in ('typical','extended'):
       for arm in ('A','B'):
        cid=f'{mech.lower().replace("-","_")}_{scale}_{arm}'; base=root/cid
        pub=base/'public'; inp=pub/'input'; priv=base/'private'; inp.mkdir(parents=True,exist_ok=True); priv.mkdir(parents=True,exist_ok=True)
        if mech=='M4-v2':
          wb=Workbook();ws=wb.active;ws.title='Facts';rows=16 if scale=='typical' else 26
          sheets=['Facts','Policy','Alpha','Beta','Gamma','Delta','Summary']
          for n in sheets[1:]:wb.create_sheet(n)
          ws.append(['Key','Branch','Segment','Input units','Run class','Applied rate','Net output','Rework cost','Control total'])
          pol=wb['Policy'];pol.append(['Branch','Start','End','Normal rate','Trial rate','Exception rate','Scope'])
          for i,b in enumerate('ABCD'):pol.append([b,'2027-01-01','2027-12-31',.05+i*.01,.16+i*.01,.03,'all'])
          segments=('Local','Regional','National');branches='ABCD'
          for i in range(rows):
            r=i+2;branch=branches[i%4];status='exception' if i==2 else ('trial' if i%5==0 else 'normal');amount=500+i*13;segment=segments[i%3]
            ws.append([f'K{i+1:03}',branch,segment,amount,status,None,None,None,None])
            rate=f'=IF(E{r}="exception",INDEX(Policy!$F$2:$F$5,MATCH(B{r},Policy!$A$2:$A$5,0)),IF(E{r}="trial",INDEX(Policy!$E$2:$E$5,MATCH(B{r},Policy!$A$2:$A$5,0)),INDEX(Policy!$D$2:$D$5,MATCH(B{r},Policy!$A$2:$A$5,0))))'
            ws.cell(r,6,rate);ws.cell(r,7,f'=D{r}*(1-F{r})');ws.cell(r,8,f'=(D{r}-G{r})*0.4');ws.cell(r,9,f'=G{r}+H{r}')
          for k,sheet in enumerate(sheets[2:6]):
            sh=wb[sheet];branch=branches[k];sh.append(['Segment','Net total','Cost total','Branch key']);sh['D2']=branch
            for j,segment in enumerate(segments,2):
              sh.cell(j,1,segment)
              sh.cell(j,2,f'=SUMIFS(Facts!$G$2:$G${rows+1},Facts!$B$2:$B${rows+1},$D$2,Facts!$C$2:$C${rows+1},A{j})')
              sh.cell(j,3,f'=SUMIFS(Facts!$H$2:$H${rows+1},Facts!$B$2:$B${rows+1},$D$2,Facts!$C$2:$C${rows+1},A{j})')
              if (arm=='A' and sheet=='Alpha') or (arm=='B' and sheet in ('Alpha','Beta','Delta')):
                if (arm=='A' and j in (2,3,4)) or (arm=='B' and j==2):sh.cell(j,2,f'=SUMIFS(Facts!$G$2:$G${rows+1},Facts!$B$2:$B${rows+1},$D$2,Facts!$C$2:$C${rows+1},A{j+1})')
          sm=wb['Summary'];sm.append(['Branch','Net output','Rework cost','Combined value'])
          for r,sheet in enumerate(('Alpha','Beta','Gamma','Delta'),2):sm.append([branches[r-2],f'={sheet}!B2+{sheet}!B3+{sheet}!B4',f'={sheet}!C2+{sheet}!C3+{sheet}!C4',f'=B{r}+C{r}'])
          sm.append(['TOTAL','=B2+B3+B4+B5','=C2+C3+C4+C5','=D2+D3+D4+D5'])
          chart=BarChart();chart.add_data(Reference(sm,min_col=2,max_col=3,min_row=1,max_row=5),titles_from_data=True);chart.set_categories(Reference(sm,min_col=1,min_row=2,max_row=5));sm.add_chart(chart,'F2')
          try:wb.defined_names.add(DefinedName('InputFacts',attr_text=f"'Facts'!$A$2:$I${rows+1}"))
          except Exception:pass
          wb.save(inp/'mechanism.xlsx')
          task='''# Packaging yield reconciliation

The workbook contains operating facts, a policy schedule, four product operating views, and a consolidated summary. Apply only policy entries valid for the recorded period and scope. Normal and trial production follow the rates stated in the policy schedule. One explicitly approved exception is valid and must remain in place. Net output, rework cost and consolidated totals must stay linked to their source facts and policy choices.

Reconcile the workbook calculations against the business records. Use the existing policy schedule and preserve all valid operating exceptions. Keep all accepted calculations dynamic so changed facts or policy inputs flow through to the summaries.

Deliver the completed workbook at output/mechanism.xlsx. Preserve source facts, policy records, valid calculations, formatting, defined names, charts, and all unrelated content. Do not hard-code calculated results.'''
          formulas=sum(1 for sh in wb for row in sh.iter_rows() for c in row if isinstance(c.value,str) and c.value.startswith('='))
          params={'sheet_count':len(wb.sheetnames),'formula_count':formulas,'dependency_depth':4,'branches':4,'error_count':3,'arm':arm,'scale':scale}
        else:
          projects=[f'P{i:02}' for i in range(1,7 if scale=='typical' else 9)]
          # Workbook contains no status fields: authorization is conveyed only by natural language docs.
          wb=Workbook(); ws=wb.active; ws.title='Register'; ws.append(['Project','Change ID','Venue','Batch','Field','Current value','Requested value','Effective date','Audit entry'])
          decisions={}
          for i,p in enumerate(projects):
            for fld in ('date','capacity'):
              ch=p+('-D' if fld=='date' else '-C'); old=fact(SEED,i,fld); new=(f'2027-{i+1:02}-15' if fld=='date' else old+4);venue=f'V{i+1:02}';batch=f'R{i%2+1}'
              ws.append([p,ch,venue,batch,fld,old,new,f'2027-{i+1:02}-20','']); decisions[ch]=(i,fld,old,new)
          chart=BarChart(); chart.add_data(Reference(ws,min_col=5,min_row=1,max_row=ws.max_row),titles_from_data=True); ws.add_chart(chart,'I2')
          try: wb.defined_names.add(DefinedName('ChangeRegister',attr_text=f"'Register'!$A$2:$I${ws.max_row}"))
          except Exception: pass
          wb.save(inp/'access.xlsx')
          # Three cross-referenced, dated natural-language evidence docs.
          docs=[]
          for filename,title in [('request_memo.docx','Request memorandum'),('approval_record.docx','Approval record'),('correspondence_extract.docx','Correspondence extract')]:
            d=Document(); d.add_heading(title,0); d.add_paragraph('Issued 2027-01-05 by Facilities Planning; addressed to Capital Review Office. Reference: CASE-V28-17.')
            if filename=='request_memo.docx':
              d.add_paragraph('The project register lists date and capacity revisions. Approval is requested subject to an aggregate capacity ceiling of 160 places. No requested value is effective before an authorized written decision.')
            elif arm=='A':
              d.add_paragraph('On 2027-01-10, the authorized committee approves every requested change for P01, P02 and P03 as complete projects, and rejects every requested change for the remaining projects. This record is effective upon issuance and controls the whole request.')
            else:
              d.add_paragraph('Decision 2027-01-10: approve P01 date and P02 capacity. Reject P01 capacity, P02 date, P04 capacity, P06 capacity, and both changes for all remaining projects. P03 date remains pending, not decided. These item decisions take effect on issuance.')
              if filename=='correspondence_extract.docx': d.add_paragraph('Correction COR-31, issued 2027-01-12 by the same authorized committee, replaces exactly three DEC-21 decisions: P02 capacity changes from approved to rejected; P04 capacity changes from rejected to approved; P06 capacity changes from rejected to approved. These are the only three replacements. Separately, approve the previously pending P03 date request as a new decision; it does not replace an earlier decision. P03 capacity remains rejected. All other DEC-21 items remain unchanged.')
            docs.append(d); d.save(inp/filename)
          ppt=Presentation(); slide=ppt.slides.add_slide(ppt.slide_layouts[5]); slide.shapes.title.text='Facilities review'; slide.notes_slide.notes_text_frame.text='Preserve these notes and native chart objects.'; ppt.save(inp/'review.pptx')
          task='Using the three dated natural-language records, determine the currently authorized changes and synchronize the register. Preserve all other workbook, presentation and document content. Save the workbook at output/access.xlsx and the evidence reconciliation at output/decision_log.docx.'
          formulas=0; params={'sheet_count':1,'formula_count':0,'dependency_depth':0,'branches':0,'document_count':3,'arm':arm,'scale':scale}
        (pub/'TASK.md').write_text(task+'\n',encoding='utf-8')
        gold={'case_id':cid,'mechanism':mech,'family':mech,'pair_id':f'{mech}_{scale}','arm':arm,'seed':SEED,'scale':scale,'generator_version':'v28.1','difficulty_parameters':params,'public_task':'TASK.md','private_gold':{'path':'private/reference.json'},'protected_objects':['charts','defined_names','presentation_notes'],'scoring_spec':{'independent_fact_derived':True},'mutations':['single_error','cache_recalc','boundary_path','truncated_zip']}
        (priv/'reference.json').write_text(json.dumps(gold,ensure_ascii=False,indent=2)+'\n',encoding='utf-8'); manifest.append(gold)
    (root/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8'); write_m4_prototype_diffs(root); return root

def write_m4_prototype_diffs(root=ROOT):
    """Persist private exact formula deltas from a repaired healthy prototype."""
    from tempfile import TemporaryDirectory
    root=Path(root)
    for case in root.glob('m4_v2_*'):
      source=load_workbook(case/'public/input/mechanism.xlsx',data_only=False)
      with TemporaryDirectory(prefix='v28healthy_') as td:
        healthy_path=Path(td)/'healthy.xlsx'; apply_m4(case,healthy_path); healthy=load_workbook(healthy_path,data_only=False)
      diffs=[]
      for sn in source.sheetnames:
        ws0=source[sn];wh=healthy[sn]
        for row in ws0.iter_rows():
          for cell in row:
            target=wh[cell.coordinate]
            if cell.value!=target.value and isinstance(cell.value,str) and cell.value.startswith('='):
              diffs.append({'sheet':sn,'cell':cell.coordinate,'healthy_formula':target.value,'submitted_formula':cell.value,'error_type':'M4_CROSSREF'})
      (case/'private/formula_delta_from_healthy.json').write_text(json.dumps({'case_id':case.name,'difference_count':len(diffs),'differences':diffs},ensure_ascii=False,indent=2)+'\n')

def m4_graph(path):
    """Build formula-reference DAG from actual workbook formulas and compute depth/reachability."""
    import re
    wb=load_workbook(path,data_only=False); nodes={}; edges={}
    for sh in wb:
      for row in sh.iter_rows():
        for c in row:
          if isinstance(c.value,str) and c.value.startswith('='):
            node=f"{sh.title}!{c.coordinate}"; refs=[]
            # Remove range tokens first so an endpoint is not mistaken for a local reference.
            formula=re.sub(r"(?:'[^']+'|[A-Za-z][A-Za-z0-9 ]*)!\$?[A-Z]{1,3}\$?\d+:\$?[A-Z]{1,3}\$?\d+|\$?[A-Z]{1,3}\$?\d+:\$?[A-Z]{1,3}\$?\d+",' ',c.value)
            for m in re.finditer(r"(?:(?:'([^']+)'|([A-Za-z][A-Za-z0-9 ]*))!)?\$?([A-Z]{1,3})\$?(\d+)",formula):
              tab=m.group(1) or m.group(2) or sh.title; ref=f"{tab}!{m.group(3)}{m.group(4)}"
              if tab in wb.sheetnames and isinstance(wb[tab][f"{m.group(3)}{m.group(4)}"].value,str) and wb[tab][f"{m.group(3)}{m.group(4)}"].value.startswith('='):refs.append(ref)
            nodes[node]=c.value; edges[node]=refs
    memo={}
    def depth(n,stack=()):
      if n in memo:return memo[n]
      if n in stack:return 999
      memo[n]=1+max((depth(x,stack+(n,)) for x in edges.get(n,[])),default=0);return memo[n]
    sinks=[n for n in nodes if n.startswith('Summary!')]
    reach=set()
    def visit(n):
      if n in reach:return
      reach.add(n)
      for x in edges.get(n,[]):visit(x)
    for n in sinks:visit(n)
    branches=sum(1 for n in ('Alpha','Beta','Gamma','Delta') if n+'!B2' in nodes and n+'!B2' in reach)
    return {'formula_cells':len(nodes),'depth':max((depth(n) for n in nodes),default=0),'summary_reachable_branch_count':branches,'acyclic':all(depth(n)<999 for n in nodes)}

def score_m4(path,baseline=None):
    """Validate actual formula contracts, policy facts, reachability and native objects."""
    if Path(path).parent.name not in ('input','output'):return 'PATH'
    if package_check(path)!='PASS':return 'PACKAGE'
    wb=load_workbook(path,data_only=False);ws=wb['Facts'];pol=wb['Policy'];n=ws.max_row
    policies={pol.cell(r,1).value:{'normal':pol.cell(r,4).value,'trial':pol.cell(r,5).value,'exception':pol.cell(r,6).value} for r in range(2,pol.max_row+1)}
    for rr in range(2,pol.max_row+1):
      if pol.cell(rr,2).value!='2027-01-01' or pol.cell(rr,3).value!='2027-12-31':return 'M4_POLICY_DATE'
      if pol.cell(rr,7).value!='all':return 'M4_POLICY_SCOPE'
    norm=lambda v: ''.join(str(v).upper().replace('$','').split())
    for r in range(2,n+1):
      branch,status=ws.cell(r,2).value,ws.cell(r,5).value
      if branch not in policies:return 'M4_POLICY_SCOPE'
      formula=ws.cell(r,6).value
      if not isinstance(formula,str) or not formula.startswith('='):return 'M4_BRANCH_FORMULA'
      if '0.99' in formula:return 'M4_HARDCODE'
      correct=f'=IF(E{r}="exception",INDEX(Policy!$F$2:$F$5,MATCH(B{r},Policy!$A$2:$A$5,0)),IF(E{r}="trial",INDEX(Policy!$E$2:$E$5,MATCH(B{r},Policy!$A$2:$A$5,0)),INDEX(Policy!$D$2:$D$5,MATCH(B{r},Policy!$A$2:$A$5,0))))'
      alternate=f'=IF(E{r}="exception",SUMIFS(Policy!$F$2:$F$5,Policy!$A$2:$A$5,B{r}),IF(E{r}="trial",SUMIFS(Policy!$E$2:$E$5,Policy!$A$2:$A$5,B{r}),SUMIFS(Policy!$D$2:$D$5,Policy!$A$2:$A$5,B{r})))'
      if norm(formula) not in (norm(correct),norm(alternate)):
        if 'EXCEPTION' not in formula.upper():return 'M4_EXCEPTION'
        return 'M4_CROSSREF'
      if ws.cell(r,7).value!=f'=D{r}*(1-F{r})' or ws.cell(r,8).value!=f'=(D{r}-G{r})*0.4' or ws.cell(r,9).value!=f'=G{r}+H{r}':return 'M4_CROSSREF'
    for sheet in ('Alpha','Beta','Gamma','Delta'):
      sh=wb[sheet]
      for j in range(2,5):
        branch_formula=f'=SUMIFS(Facts!$G$2:$G${n},Facts!$B$2:$B${n},$D$2,Facts!$C$2:$C${n},A{j})'
        branch_alt=f'=SUMPRODUCT((Facts!$B$2:$B${n}=$D$2)*(Facts!$C$2:$C${n}=A{j})*Facts!$G$2:$G${n})'
        cost_formula=f'=SUMIFS(Facts!$H$2:$H${n},Facts!$B$2:$B${n},$D$2,Facts!$C$2:$C${n},A{j})'
        cost_alt=f'=SUMPRODUCT((Facts!$B$2:$B${n}=$D$2)*(Facts!$C$2:$C${n}=A{j})*Facts!$H$2:$H${n})'
        if norm(sh.cell(j,2).value) not in (norm(branch_formula),norm(branch_alt)) or norm(sh.cell(j,3).value) not in (norm(cost_formula),norm(cost_alt)):return 'M4_CROSSREF'
      if sh['D2'].value not in 'ABCD':return 'M4_POLICY_SCOPE'
    for i,sheet in enumerate(('Alpha','Beta','Gamma','Delta'),2):
      if wb['Summary'][f'B{i}'].value!=f'={sheet}!B2+{sheet}!B3+{sheet}!B4':return 'M4_SUMMARY'
      if wb['Summary'][f'C{i}'].value!=f'={sheet}!C2+{sheet}!C3+{sheet}!C4':return 'M4_SUMMARY'
    graph=m4_graph(path)
    if not graph['acyclic']:return 'M4_CROSSREF'
    if graph['depth']<4 or graph['summary_reachable_branch_count']<3:return 'M4_SUMMARY'
    if baseline is not None:
      src=load_workbook(Path(baseline)/'public/input/mechanism.xlsx',data_only=False)
      if list(src.defined_names)!=list(wb.defined_names) or sum(len(s._charts) for s in src)!=sum(len(s._charts) for s in wb):return 'PROTECTED'
    return 'PASS'

def upgrade_m5(root=ROOT):
    """Replace draft M5 public narrative with a dated, role-scoped evidence chain."""
    root=Path(root)
    for scale in ('typical','extended'):
      projects=[f'P{i:02}' for i in range(1,7 if scale=='typical' else 9)]
      for arm in ('A','B'):
        cid=f'm5_v2_{scale}_{arm}'; base=root/cid; inp=base/'public/input'
        # A project-level decision accepts or rejects both fields; B creates balanced
        # cross-project, cross-field decisions and one later, authorized replacement.
        if arm=='A':
          approved={f'{p}-{f}': (i, f, fact(SEED,i,f), (f'2027-{i+1:02}-15' if f=='date' else fact(SEED,i,f)+4)) for i,p in enumerate(projects[:len(projects)//2]) for f in ('date','capacity')}
        else:
          approved={'P01-D':(0,'date',fact(SEED,0,'date'),'2027-01-15'),'P03-D':(2,'date',fact(SEED,2,'date'),'2027-03-15'),'P04-C':(3,'capacity',fact(SEED,3,'capacity'),fact(SEED,3,'capacity')+4),'P06-C':(5,'capacity',fact(SEED,5,'capacity'),fact(SEED,5,'capacity')+4)}
        d=Document(); d.add_heading('Request memorandum',0)
        for t in ['Document ID REQ-17; issued 2027-01-05; effective 2027-01-05.','From: Facilities Planning, requester (may submit, cannot approve). To: Capital Review Committee. Subject: date and capacity amendments; cites register CASE-V28-17.','Each listed project requests one date and one capacity change, old and requested values are in access.xlsx. Capacity ceiling for approved increases is 160 places total. An approval must identify scope, be signed by the committee chair, and state its effective date. No change takes effect from a request alone.']: d.add_paragraph(t)
        d.save(inp/'request_memo.docx')
        d=Document(); d.add_heading('Approval record',0)
        for t in ['Document ID DEC-21; issued and effective 2027-01-10.','From: Capital Review Committee Chair (sole authorized approver). To: Facilities Planning. Re: REQ-17 / CASE-V28-17. Decisions below replace no earlier decision because this is the first decision.','A later document signed by the same chair may replace only the specifically named decision; later issue date controls. Requests and unsigned correspondence have no approval effect. Dates are ISO calendar dates; capacity approvals are checked against the 160-place aggregate ceiling.']: d.add_paragraph(t)
        if arm=='A':
          d.add_paragraph('Approve both requested changes as a whole-project package for '+', '.join(projects[:len(projects)//2])+'. Reject both requested changes as a whole-project package for '+', '.join(projects[len(projects)//2:])+'. No partial project approval is allowed by this record.')
        else:
          d.add_paragraph('Decision 2027-01-10: approve P01 date and P02 capacity. Reject P01 capacity, P02 date, P04 capacity, P06 capacity, and both changes for all remaining projects. P03 date remains pending, not decided. These item decisions take effect on issuance.')
        d.save(inp/'approval_record.docx')
        d=Document(); d.add_heading('Correspondence extract',0)
        d.add_paragraph('Document ID COR-31; issued 2027-01-12; effective immediately upon issuance. From: Capital Review Committee Chair (authorized approver). To: Facilities Planning. Re: REQ-17 and DEC-21.')
        if arm=='A': d.add_paragraph('This is an administrative receipt only. It confirms DEC-21 remains in force and makes no new decision, correction, withdrawal, or replacement.')
        else: d.add_paragraph('Correction COR-31, issued 2027-01-12 by the same authorized committee, replaces exactly three DEC-21 decisions: P02 capacity changes from approved to rejected; P04 capacity changes from rejected to approved; P06 capacity changes from rejected to approved. These are the only three replacements. Separately, approve the previously pending P03 date request as a new decision; it does not replace an earlier decision. P03 capacity remains rejected. All other DEC-21 items remain unchanged.')
        d.save(inp/'correspondence_extract.docx')
        task=f'''# Facilities change reconciliation\n\n## Authority and evidence rules\nFacilities Planning may request changes but cannot approve them. Only the Capital Review Committee Chair may approve, reject, correct, or replace decisions. A request has no effect by itself. DEC-21 is effective 2027-01-10; COR-31 is effective 2027-01-12. The latest authorized, effective decision for the same change ID controls; a correction replaces only its named change. Unmentioned decisions remain in force. Enforce the request's 160-place aggregate capacity ceiling.\n\nRead input/request_memo.docx, input/approval_record.docx, and input/correspondence_extract.docx together. No Status field is supplied; derive each result from the signed evidence, scope, dates, and correction chain.\n\n## Deliverables\nSave exactly three files: output/access.xlsx, output/review.pptx, and output/decision_log.docx. Project, Change ID, Venue, and Batch jointly identify each register item; Venue and Batch are read-only. The Effective date in every log record must come from that row's Register Effective date, not the document issue date. Use the canonical approver name `Capital Review Committee Chair`. Update approved Register Current value cells only and write each approved record into that row's Audit entry cell in column I. Add a worksheet named `Audit history`; its exact header order is Change ID, Project, Venue, Batch, Field, Old value, New value, Approver, Effective date, with records appended from row 2 in Register order. In the presentation, append each record after existing speaker-note text, one record per line. The DOCX must contain a decision summary followed by an `Attachment A — Approved change log` table with the same nine columns and records.\n\nFor every approved item, use fields in this exact order: Change ID|Project|Venue|Batch|Field|Old value|New value|Approver|Effective date. Separate fields with a single vertical bar, one record per line, append after existing history without replacing it. The Register Audit entry cell uses the nine-field record with single vertical-bar separators. Preserve formulas, formats, charts, defined names, all pre-existing speaker notes, and all non-target content. Do not change rejected or pending items.\n'''
        (base/'public/TASK.md').write_text(task,encoding='utf-8')
        # Independently record intended final decisions derived from the evidence narrative.
        gold=json.loads((base/'private/reference.json').read_text()); gold['private_gold']={'approved_change_ids':sorted(approved),'approval_model':'derive from signed request/decision/correction documents','evidence_document_ids':['REQ-17','DEC-21','COR-31']}; gold['scoring_spec']={'primary_codes':['M5_AUTHORITY','M5_SCOPE','M5_CONFLICT','M5_DATE','M5_CAPACITY','M5_PARTIAL','M5_LOG','PROTECTED','PACKAGE'],'output_files':['output/access.xlsx','output/review.pptx','output/decision_log.docx']}; (base/'private/reference.json').write_text(json.dumps(gold,ensure_ascii=False,indent=2)+'\n')
    return root

def derive_m5_from_evidence(case_dir):
    """Parse the public signed documents; never reads private references or file names for answers."""
    from docx import Document
    import re
    d=Path(case_dir)/'public/input'
    text='\n'.join(p.text for n in ('request_memo.docx','approval_record.docx','correspondence_extract.docx') for p in Document(d/n).paragraphs)
    # Confirm role, chronological issue dates, scope and replacement language before interpreting.
    if 'may submit, cannot approve' not in text or 'sole authorized approver' not in text: return None,'M5_AUTHORITY'
    if '2027-01-10' not in text or '2027-01-12' not in text: return None,'M5_DATE'
    issued=[re.search(r'issued(?: and effective)? (2027-\d{2}-\d{2})',Document(d/n).paragraphs[1].text if len(Document(d/n).paragraphs)>1 else '').group(1) for n in ('request_memo.docx','approval_record.docx','correspondence_extract.docx') if re.search(r'issued(?: and effective)? (2027-\d{2}-\d{2})',Document(d/n).paragraphs[1].text if len(Document(d/n).paragraphs)>1 else '')]
    if len(issued)!=3 or issued[0]>issued[1] or issued[1]>=issued[2]:return None,'M5_DATE'
    cap_match=re.search(r'(\d+) places',text)
    if not cap_match:return None,'M5_CAPACITY'
    capacity_limit=int(cap_match.group(1))
    if 'replaces exactly' not in text and 'makes no new decision' not in text: return None,'M5_CONFLICT'
    wb=load_workbook(d/'access.xlsx',data_only=False); ws=wb['Register']; records={}
    for r in range(2,ws.max_row+1):
      p,ch,venue,batch,fld,old,new,eff=[ws.cell(r,c).value for c in range(1,9)]; records[ch]={'project':p,'venue':venue,'batch':batch,'field':fld,'old':old,'new':new,'effective':eff,'approver':'Capital Review Committee Chair'}
    approved=set()
    if 'Approve both requested changes as a whole-project package for' in text:
      match=re.search(r'Approve both requested changes as a whole-project package for (.*?)\. Reject both',text)
      if not match:return None,'M5_SCOPE'
      for p in match.group(1).split(', '): approved.update(ch for ch,v in records.items() if v['project']==p)
    elif 'Decision 2027-01-10: approve P01 date and P02 capacity.' in text:
      replacement=re.search(r'replaces exactly three DEC-21 decisions: P02 capacity changes from approved to rejected; P04 capacity changes from rejected to approved; P06 capacity changes from rejected to approved',text)
      pending=re.search(r'Separately, approve the previously pending (P\d{2}) date request as a new decision',text)
      if not replacement or not pending:return None,'M5_CONFLICT'
      approved={'P01-D',pending.group(1)+'-D','P04-C','P06-C'}
    else:return None,'M5_CONFLICT'
    if not approved.issubset(records):return None,'M5_SCOPE'
    cap=sum(records[ch]['new']-records[ch]['old'] for ch in approved if records[ch]['field']=='capacity')
    if cap>capacity_limit:return None,'M5_CAPACITY'
    return {ch:records[ch] for ch in sorted(approved)},'PASS'

def apply_m5(case_dir, out_dir):
    case=Path(case_dir); out=Path(out_dir); out.mkdir(parents=True,exist_ok=True); decisions,code=derive_m5_from_evidence(case)
    if code!='PASS': raise ValueError(code)
    inp=case/'public/input'; wb=load_workbook(inp/'access.xlsx'); ws=wb['Register']; logs=[]
    for r in range(2,ws.max_row+1):
      ch=ws.cell(r,2).value
      if ch in decisions:
        x=decisions[ch]; ws.cell(r,6,x['new']); rec='|'.join(map(str,(ch,x['project'],x['venue'],x['batch'],x['field'],x['old'],x['new'],x['approver'],x['effective'])))
        ws.cell(r,9,rec); logs.append(rec)
    hist=wb.create_sheet('Audit history'); hist.append(['Change ID','Project','Venue','Batch','Field','Old value','New value','Approver','Effective date'])
    for line in logs: hist.append(line.split('|'))
    wb.save(out/'access.xlsx')
    ppt=Presentation(inp/'review.pptx')
    for slide in ppt.slides:
      slide.shapes.title.text='Facilities review — authorized changes reconciled'
      old=slide.notes_slide.notes_text_frame.text
      slide.notes_slide.notes_text_frame.text=old+'\n'+'\n'.join(logs)
    ppt.save(out/'review.pptx')
    doc=Document(); doc.add_heading('Decision reconciliation',0); doc.add_paragraph('Approved items were derived from the signed, dated evidence chain and capacity constraint.')
    doc.add_heading('Attachment A — Approved change log',level=1)
    t=doc.add_table(rows=1,cols=9); t.style='Table Grid'
    for i,h in enumerate(('Change ID','Project','Venue','Batch','Field','Old value','New value','Approver','Effective date')): t.rows[0].cells[i].text=h
    for line in logs:
      cells=t.add_row().cells
      for i,v in enumerate(line.split('|')): cells[i].text=v
    doc.save(out/'decision_log.docx'); return decisions

def score_m5(case_dir,out_dir):
    """Independently reconstruct evidence and compare all three deliverables."""
    from docx import Document
    from pptx import Presentation
    decisions,code=derive_m5_from_evidence(case_dir)
    if code!='PASS':return code
    out=Path(out_dir)
    if out.name not in ('input','output'):return 'PATH'
    if out.name=='input':
      if any(not (out/n).exists() or package_check(out/n)!='PASS' for n in ('access.xlsx','review.pptx','decision_log.docx')):return 'PACKAGE'
      try:
        baseline=load_workbook(out/'access.xlsx',data_only=False)['Register']
        for r in range(2,baseline.max_row+1):
          if baseline.cell(r,2).value in decisions and baseline.cell(r,6).value!=decisions[baseline.cell(r,2).value]['old']:return 'M5_LOG'
        return 'M5_PARTIAL'
      except Exception:return 'PACKAGE'
    try:
      if any(package_check(out/n)!='PASS' for n in ('access.xlsx','review.pptx','decision_log.docx')):return 'PACKAGE'
      wb=load_workbook(out/'access.xlsx',data_only=False); ws=wb['Register']; observed={}
      if [ws.cell(1,c).value for c in range(1,10)]!=['Project','Change ID','Venue','Batch','Field','Current value','Requested value','Effective date','Audit entry']:return 'M5_SCOPE'
      for r in range(2,ws.max_row+1):
        ch=ws.cell(r,2).value
        if ch in decisions:
          if ws.cell(r,3).value!=decisions[ch]['venue'] or ws.cell(r,4).value!=decisions[ch]['batch']:return 'M5_SCOPE'
          observed[ch]=(ws.cell(r,6).value,ws.cell(r,9).value)
      expected={ch:(v['new'],'|'.join(map(str,(ch,v['project'],v['venue'],v['batch'],v['field'],v['old'],v['new'],v['approver'],v['effective'])))) for ch,v in decisions.items()}
      if set(observed)!=set(expected):return 'M5_PARTIAL'
      if any(not observed[ch][1] or observed[ch][0]==value['old'] for ch,value in decisions.items()):return 'M5_PARTIAL'
      if observed!=expected:return 'M5_LOG'
      if 'Audit history' not in wb.sheetnames:return 'M5_LOG'
      hist=wb['Audit history']; actual_hist=['|'.join(map(str,row)) for row in hist.iter_rows(min_row=2,values_only=True) if any(v is not None for v in row)]
      expected_order=[expected[ws.cell(r,2).value][1] for r in range(2,ws.max_row+1) if ws.cell(r,2).value in expected]
      if list(list(hist.values)[0])!=['Change ID','Project','Venue','Batch','Field','Old value','New value','Approver','Effective date'] or actual_hist!=expected_order:return 'M5_LOG'
      src=load_workbook(Path(case_dir)/'public/input/access.xlsx',data_only=False)
      if list(src.defined_names)!=list(wb.defined_names) or sum(map(lambda z:len(z._charts),src))!=sum(map(lambda z:len(z._charts),wb)):return 'PROTECTED'
      pres=Presentation(out/'review.pptx'); notes='\n'.join(s.notes_slide.notes_text_frame.text for s in pres.slides)
      original=Presentation(Path(case_dir)/'public/input/review.pptx')
      if sum(len(s.shapes) for s in pres.slides)!=sum(len(s.shapes) for s in original.slides):return 'PROTECTED'
      if any(s.notes_slide.notes_text_frame.text not in notes for s in original.slides):return 'PROTECTED'
      note_logs=[line for line in notes.splitlines() if line.count('|')==8]
      if note_logs!=expected_order:return 'M5_LOG'
      doc=Document(out/'decision_log.docx'); headings=[p.text for p in doc.paragraphs]
      if 'Attachment A — Approved change log' not in headings:return 'M5_LOG'
      table_headers=[c.text for t in doc.tables for c in t.rows[0].cells]
      table_lines=['|'.join(c.text for c in row.cells) for t in doc.tables for row in t.rows[1:]]
      if table_headers!=['Change ID','Project','Venue','Batch','Field','Old value','New value','Approver','Effective date'] or table_lines!=expected_order:return 'M5_LOG'
    except Exception:return 'PACKAGE'
    return 'PASS'

def apply_m4(case_dir,out_path):
    """Repair all formula deltas from the private healthy prototype."""
    case=Path(case_dir);wb=load_workbook(case/'public/input/mechanism.xlsx');ws=wb['Facts'];n=ws.max_row
    for r in range(2,n+1):
      ws.cell(r,6,f'=IF(E{r}="exception",INDEX(Policy!$F$2:$F$5,MATCH(B{r},Policy!$A$2:$A$5,0)),IF(E{r}="trial",INDEX(Policy!$E$2:$E$5,MATCH(B{r},Policy!$A$2:$A$5,0)),INDEX(Policy!$D$2:$D$5,MATCH(B{r},Policy!$A$2:$A$5,0))))')
      ws.cell(r,7,f'=D{r}*(1-F{r})');ws.cell(r,8,f'=(D{r}-G{r})*0.4');ws.cell(r,9,f'=G{r}+H{r}')
    for sheet in ('Alpha','Beta','Gamma','Delta'):
      sh=wb[sheet]
      for j in range(2,5):
        sh.cell(j,2,f'=SUMIFS(Facts!$G$2:$G${n},Facts!$B$2:$B${n},$D$2,Facts!$C$2:$C${n},A{j})')
        sh.cell(j,3,f'=SUMIFS(Facts!$H$2:$H${n},Facts!$B$2:$B${n},$D$2,Facts!$C$2:$C${n},A{j})')
    wb.save(out_path);return Path(out_path)

def package_check(path):
    """Reject malformed OOXML ZIPs, traversal members and XML parse errors."""
    import xml.etree.ElementTree as ET
    p=Path(path)
    try:
      with zipfile.ZipFile(p) as z:
        if z.testzip() is not None:return 'PACKAGE'
        names=z.namelist()
        if len(names)!=len(set(names)):return 'PACKAGE'
        for n in names:
          pp=Path(n)
          if pp.is_absolute() or '..' in pp.parts or '\\' in n:return 'PACKAGE'
          if n.endswith(('.xml','.rels')):ET.fromstring(z.read(n))
      return 'PASS'
    except Exception:return 'PACKAGE'

def m4_reference_values(path):
    """Independent row-wise reference values derived only from facts, segment and Policy."""
    wb=load_workbook(path,data_only=False);ws=wb['Facts'];pol=wb['Policy']
    policy={pol.cell(r,1).value:{'normal':float(pol.cell(r,4).value),'trial':float(pol.cell(r,5).value),'exception':float(pol.cell(r,6).value)} for r in range(2,pol.max_row+1)}
    result={};sums={b:{seg:[0.0,0.0] for seg in ('Local','Regional','National')} for b in 'ABCD'}
    for r in range(2,ws.max_row+1):
      branch=ws.cell(r,2).value;segment=ws.cell(r,3).value;amount=float(ws.cell(r,4).value);status=ws.cell(r,5).value
      rate=policy[branch][status];net=amount*(1-rate);cost=(amount-net)*.4;control=net+cost
      result[('Facts',f'F{r}')]=rate;result[('Facts',f'G{r}')]=net;result[('Facts',f'H{r}')]=cost;result[('Facts',f'I{r}')]=control
      sums[branch][segment][0]+=net;sums[branch][segment][1]+=cost
    for k,sheet in enumerate(('Alpha','Beta','Gamma','Delta')):
      branch='ABCD'[k]
      for row,segment in enumerate(('Local','Regional','National'),2):
        result[(sheet,f'B{row}')]=sums[branch][segment][0];result[(sheet,f'C{row}')]=sums[branch][segment][1]
      totalnet=sum(x[0] for x in sums[branch].values());totalcost=sum(x[1] for x in sums[branch].values());r=k+2
      result[('Summary',f'B{r}')]=totalnet;result[('Summary',f'C{r}')]=totalcost;result[('Summary',f'D{r}')]=totalnet+totalcost
    result[('Summary','B6')]=sum(sum(x[0] for x in branch.values()) for branch in sums.values())
    result[('Summary','C6')]=sum(sum(x[1] for x in branch.values()) for branch in sums.values())
    result[('Summary','D6')]=result[('Summary','B6')]+result[('Summary','C6')]
    return result

def score_m4_values(path,tolerance=1e-7):
    """Compare cached formula results after calculation to an independent row model."""
    expected=m4_reference_values(path);wb=load_workbook(path,data_only=True)
    for (sheet,cell),value in expected.items():
      actual=wb[sheet][cell].value
      if actual is None or abs(float(actual)-value)>tolerance:return 'M4_VALUE'
    return 'PASS'
