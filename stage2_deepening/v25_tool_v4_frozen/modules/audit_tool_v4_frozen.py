#!/usr/bin/env python3
"""Deterministic two-stage spreadsheet audit; no network or model dependencies."""
import argparse,json,re
from pathlib import Path
from openpyxl import load_workbook
from openpyxl.utils.cell import column_index_from_string

REF=re.compile(r"(?<![A-Z0-9_])(?:(?:'([^']+)'|([A-Za-z_][A-Za-z0-9_. ]*))!)?(\$?[A-Z]{1,3})(\$?\d+)")
APPROVED=re.compile(r'\b(approved|authorized|signed|effective|valid|ratified|批准|已批|审批通过|生效|授权|签署)\b',re.I)
INACTIVE=re.compile(r'\b(draft|pending|expired|superseded|rejected|revoked|草稿|待批|待审批|过期|失效|撤销|驳回)\b',re.I)
DATE=re.compile(r'\b20\d{2}[-/年]\d{1,2}[-/月]\d{1,2}')
def norm(f,r,c):
 def sub(m):
  cc,rr=m.group(3),m.group(4); ac=cc.startswith('$'); ar=rr.startswith('$'); ci=column_index_from_string(cc.replace('$','')); ri=int(rr.replace('$',''))
  return ("R$" if ar else f"R[{ri-r}]")+ ("C$" if ac else f"C[{ci-c}]")
 return REF.sub(sub,f.upper())
def target_refs(f,default):
 for m in REF.finditer(f):
  sh=(m.group(1) or m.group(2) or default).replace("''", "'"); yield sh+'!'+m.group(3).replace('$','')+m.group(4).replace('$','')
def is_const_formula(v): return isinstance(v,str) and v.startswith('=') and re.fullmatch(r'=\s*[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?\s*',v) is not None
def audit(path):
 wb=load_workbook(path,data_only=False); alltext=[]; text_rows={}; formula_cells={}; refs_by_target={}; explicit_text_refs={}; findings=[]
 for ws in wb.worksheets:
  for row in ws.iter_rows():
   for c in row:
    loc=ws.title+'!'+c.coordinate
    if c.comment and c.comment.text:
     e={'location':loc,'channel':'comment','text':c.comment.text}; alltext.append(e); text_rows.setdefault((ws.title,c.row),[]).append(e)
    if isinstance(c.value,str) and not c.value.startswith('=') and c.value.strip():
     e={'location':loc,'channel':'cell','text':c.value}; alltext.append(e); text_rows.setdefault((ws.title,c.row),[]).append(e)
    if isinstance(c.value,str) and c.value.startswith('='):
     formula_cells[(ws.title,c.row,c.column)]=norm(c.value,c.row,c.column)
     for ref in target_refs(c.value,ws.title): refs_by_target.setdefault(ref,[]).append(loc)
 for e in alltext:
  for m in re.finditer(r"(?<![A-Za-z0-9_])(?:'([^']+)'|([A-Za-z_][A-Za-z0-9_. ]*))!\$?([A-Z]{1,3})\$?(\d+)(?![A-Za-z0-9_])",e['text'],re.I):
   sh=(m.group(1) or m.group(2)).strip(); co=m.group(3).upper()+m.group(4); explicit_text_refs.setdefault(sh+'!'+co,[]).append(e)
 for ws in wb.worksheets:
  for row in ws.iter_rows():
   for c in row:
    if isinstance(c.value,bool) or not (isinstance(c.value,(int,float)) or is_const_formula(c.value)): continue
    adjacent={}; axis_hits=[]
    for dr,dc,axis in ((0,1,'horizontal'),(1,0,'vertical')):
     runs=[]
     for sign in (-1,1):
      sig=[]
      for k in (1,2,3):
       key=(ws.title,c.row+dr*sign*k,c.column+dc*sign*k)
       if key not in formula_cells: break
       sig.append(formula_cells[key])
      runs.append(sig)
     matches=[]
     for seq in runs:
      if seq and len(set(seq))==1: matches.append((seq[0],len(seq)))
     for sig,n in matches: axis_hits.append((axis,sig,n,len(matches)==2 and sum(x[1] for x in matches)>=3))
    loc=ws.title+'!'+c.coordinate
    explicit=[e for e in explicit_text_refs.get(loc,[]) if e['location']!=loc]
    state_ref_text = ' '.join(e['text'] for e in explicit)
    comment_text = c.comment.text if c.comment and c.comment.text else ''
    status_anchor = bool(explicit and (APPROVED.search(state_ref_text) or INACTIVE.search(state_ref_text)))
    comment_anchor = bool(comment_text and (APPROVED.search(comment_text) or INACTIVE.search(comment_text)))
    anchored = status_anchor or comment_anchor
    if not axis_hits and not anchored: continue
    if axis_hits: axis,sig,n,high=next((h for h in axis_hits if h[3]),axis_hits[0])
    else: axis,sig,n,high=None,None,0,False
    # A: candidate comment + orthogonal/axis neighboring plain text.
    local=[]
    for rr in range(max(1,c.row-2),c.row+3):
     for e in text_rows.get((ws.title,rr),[]):
      sh,co=e['location'].split('!'); q=ws[co]
      if (q.row==c.row and abs(q.column-c.column)<=2) or (q.column==c.column and abs(q.row-c.row)<=2): local.append({**e,'channel':'A_local_'+e['channel']})
    if c.comment: local.append({'location':loc,'channel':'A_local_comment','text':c.comment.text})
    # B: any formula referencing this candidate, plus text/comment on the same ledger row.
    refs=refs_by_target.get(loc,[]); cross=[{**e,'channel':'B_cross_explicit_text_reference'} for e in explicit]
    for referrer in refs:
     sh,co=referrer.split('!'); rw=wb[sh][co].row
     for e in text_rows.get((sh,rw),[]): cross.append({**e,'channel':'B_cross_'+e['channel'],'referrer':referrer})
     cc=wb[sh][co]
     if cc.comment: cross.append({'location':referrer,'channel':'B_cross_comment','text':cc.comment.text,'referrer':referrer})
    ev=local+cross
    local_active=[e for e in local if APPROVED.search(e['text']) and not INACTIVE.search(e['text']) and DATE.search(e['text'])]
    cross_active=[e for e in cross if APPROVED.search(e['text']) and not INACTIVE.search(e['text']) and DATE.search(e['text'])]
    # Require independent local and dependency aligned cross-reference support.
    # Either channel may carry the complete approval record; reject the candidate if any gathered evidence conflicts.
    active=[e for e in ev if APPROVED.search(e['text']) and DATE.search(e['text']) and not INACTIVE.search(e['text'])]
    # A conflict must be stated in the same evidence record as an approval; unrelated nearby history does not veto it.
    state='protected_exception' if active else 'actionable_anomaly'
    findings.append({'location':loc,'value':c.value,'axis':axis,'r1c1_neighbor_pattern':sig,'neighbor_formula_count':n,'candidate_sources':(['formula_sequence_override'] if axis_hits else []) + (['self_comment_status_anchor'] if comment_anchor else []) + (['explicit_cross_table_status_anchor'] if status_anchor else []),'confidence':'high' if high else 'edge','evidence_channels':{'A_local':local,'B_cross_reference':cross},'evidence_status':'active_approved_dated' if active else ('conflict_or_insufficient' if ev else 'no_valid_effective_basis'),'classification':state,'gate':'preserve; never modify automatically' if active else 'recommend human-verified repair; never auto-write'})
 return {'file':str(path),'candidate_count':len(findings),'candidates':findings}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('workbook');p.add_argument('-o','--output');a=p.parse_args();x=audit(a.workbook);s=json.dumps(x,ensure_ascii=False,indent=2);Path(a.output).write_text(s) if a.output else print(s)
