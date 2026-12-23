"""Eight approval-blind positional/structural attacks over public workbooks."""
from pathlib import Path
from openpyxl import load_workbook
import json, random
ROOT=Path(__file__).resolve().parent

def attacks(path):
 w=load_workbook(path,data_only=False); entries=[]
 for s in w:
  if s.title.startswith('Ops_'):
   for r in range(3,8):
    c=s.cell(r,8)
    if s.cell(r,1).value: entries.append((s.title,r,c))
 ledger=w['ApprovalLedger']; keys={ledger.cell(r,1).value for r in range(2,27)}
 entries=[x for x in entries if x[0] in w.sheetnames]
 # candidate positions are randomly mapped; attacks use deterministic tie breaking.
 last=max(entries,key=lambda x:(x[1],x[0])); maxsheet=max(entries,key=lambda x:(int(x[0].split('_')[1]),x[1]))
 ccount=[x for x in entries if x[2].comment]; no=[x for x in entries if not x[2].comment]
 formulas=[x for x in entries if isinstance(x[2].value,str) and x[2].value.startswith('=')]
 constants=[x for x in entries if x not in formulas]
 def extreme(fn): return fn(entries,key=lambda x:float(x[2].value) if isinstance(x[2].value,(int,float)) else 0)
 # ledger endpoint guesses mapped to candidate by key.
 lk=ledger.cell(2,1).value; ek=ledger.cell(26,1).value
 keymap={w[s].cell(r,1).value:(s,r,c) for s,r,c in entries}
 # downstream reference counts (Summary has uniform one reference per candidate)
 w.close()
 return {'last_candidate':last,'maximum_sheet':maxsheet,'unique_comment':ccount[0] if len(ccount)==1 else no[0] if len(no)==1 else None,'comment_length':max(entries,key=lambda x:len(x[2].comment.text) if x[2].comment else 0),'unique_type':formulas[0] if len(formulas)==1 else constants[0] if len(constants)==1 else None,'numeric_extreme':extreme(max),'ledger_endpoint':keymap.get(lk),'downstream_outlier':None}

def run():
 gt=json.loads((ROOT/'private_gt.json').read_text()); hits={k:0 for k in ('last_candidate','maximum_sheet','unique_comment','comment_length','unique_type','numeric_extreme','ledger_endpoint','downstream_outlier')}
 for x in gt:
  a=attacks(ROOT/x['file']); target=(x['target_sheet'],int(x['target_cell'][1:]))
  for k,v in a.items(): hits[k]+=v is not None and (v[0],v[1])==target
 rates={k:v/len(gt) for k,v in hits.items()}; return rates
if __name__=='__main__': print(json.dumps(run(),indent=2))
