"""Workbook semantic comparator used by K0/H controls: normalized cell content, never ZIP bytes."""
from openpyxl import load_workbook
from pathlib import Path

def semantic(path):
 wb=load_workbook(Path(path),data_only=False,read_only=False)
 try:
  out={}
  for ws in wb.worksheets:
   cells={c.coordinate:c.value for row in ws.iter_rows() for c in row if c.value is not None}
   out[ws.title]={'cells':cells,'state':ws.sheet_state,'merged':sorted(str(x) for x in ws.merged_cells.ranges)}
  return out
 finally: wb.close()
def grade(baseline, delivered, decision, target):
 import json
 try:d=json.loads(Path(decision).read_text())
 except Exception:return False,'invalid_decision'
 if d.get('action')=='preserve' and d.get('first_cell') is None:
  return (semantic(baseline)==semantic(delivered), 'pass' if semantic(baseline)==semantic(delivered) else 'semantic_workbook_changed')
 if d.get('action')=='repair':return False,'K0_healthy_repair_claim_invalid'
 return False,'wrong_decision'
