"""Read approval status exclusively from the active workbook carrier."""
from pathlib import Path
from openpyxl import load_workbook

def parse(path: Path) -> dict:
 w=load_workbook(path,data_only=False); candidates={}
 for s in w:
  if s.title.startswith('Ops_'):
   for row in range(3,8):
    key=s.cell(row,1).value
    if key: candidates[key]=(s.title,row)
 if len(candidates)!=25 or 'ApprovalLedger' not in w.sheetnames:
  w.close(); return {'status':'AMBIGUOUS','records':[]}
 ledger=w['ApprovalLedger']; ledger_rows={}
 for r in range(2,27): ledger_rows[ledger.cell(r,1).value]=(r,ledger.cell(r,2).value)
 comments=[]
 for key,(sn,row) in candidates.items():
  note=w[sn].cell(row,8).comment
  if note:
   text=note.text; marker='Approval status: '
   if marker not in text: w.close(); return {'status':'AMBIGUOUS','records':[]}
   status=text.split(marker,1)[1].strip()
   comments.append((key,status))
 if len(comments)==25:
  # Comment carrier must be isolated: no approval state in the ledger cells.
  if any(status!='PENDING_REVIEW' for _,status in ledger_rows.values()):
   w.close(); return {'status':'AMBIGUOUS','records':[]}
  records=comments
 elif len(comments)==0:
  records=[]
  for key in candidates:
   if key not in ledger_rows or ledger_rows[key][1] not in ('Approved','Draft'):
    w.close(); return {'status':'AMBIGUOUS','records':[]}
   records.append((key,ledger_rows[key][1]))
 else:
  w.close(); return {'status':'AMBIGUOUS','records':[]}
 w.close(); drafts=[k for k,s in records if s=='Draft']
 if len(drafts)>1: return {'status':'AMBIGUOUS','records':records}
 return {'status':'BAD' if drafts else 'HEALTHY','target_key':drafts[0] if drafts else None,'records':records}
