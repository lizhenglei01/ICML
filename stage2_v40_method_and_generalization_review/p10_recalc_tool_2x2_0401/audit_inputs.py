"""Compare source workbooks only, before any solve or recalculation.
Run python -B audit_inputs.py input1.workbook input2.workbook. Standard library plus lxml and openpyxl.
The special 20-cell cache check only applies to the 04_01 workbook in this study.
"""
from pathlib import Path
import posixpath,zipfile,json,hashlib,sys,csv
from lxml import etree as ET
from collections import Counter

M='{XML_NS/schemas.openxmlformats.org/spreadsheetml/2006/main}'
R='{XML_NS/schemas.openxmlformats.org/officeDocument/2006/relationships}'
def audit(p):
 totals=Counter();selected={}
 with zipfile.ZipFile(p)as z:
  a={i.get('Id'):posixpath.normpath(posixpath.join('xl',i.get('Target'))).lstrip('/')for i in ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
  sheets={s.get('name'):a[s.get(R+'id')]for s in ET.fromstring(z.read('xl/workbook.xml')).find(M+'sheets')}
  for sh,fn in sheets.items():
   if 'worksheets/' not in fn:continue
   for cell in ET.fromstring(z.read(fn)).iter(M+'c'):
    k=cell.get('r')
    f=cell.find(M+'f');val=cell.findtext(M+'v')
    if f is not None:
     t='table' if f.get('t')=='dataTable' else 'normal'
     totals[t]+=1
     if val not in ('',None):totals[t+'_cache']+=1
    if sh=='LBO Analysis' and k in [a+str(x)for a in 'EFGHI'for x in [38,48,49]] or sh=='Balance Sheet'and k in [c+'61'for c in 'JKLMN']:
     selected[sh+'!'+k]={'formula':f is not None,'value':val}
 return dict(totals),selected

def stable(v):
 if hasattr(v,'__dict__'):return [type(v).__name__,dict(vars(v))]
 return v
def report(path):
 from openpyxl import load_workbook
 p=Path(path)
 ct,watch=audit(p)
 w=load_workbook(p,read_only=True,data_only=False,keep_links=False)
 try:
  content=sorted((s.title,c.coordinate,c.data_type,stable(c.value))for s in w for row in s for c in row if c.value is not None)
 finally:w.close()
 def digest(obj):
  return hashlib.sha256(json.dumps(obj,sort_keys=True,default=str,ensure_ascii=False).encode()).hexdigest()
 formulas=[x for x in content if x[2]=='f']
 return dict(name=p.name,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),formula_hash=digest(formulas),cell_hash=digest(content),normal_formulas=ct.get('normal',0),normal_cached=ct.get('normal_cache',0),data_tables=ct.get('table',0),data_tables_cached=ct.get('table_cache',0),watch_formulas=sum(z['formula']for z in watch.values()),watch_cached=sum(z['value']not in ('',None)for z in watch.values()))
if __name__=='__main__':
 if len(sys.argv)<2:raise SystemExit('Supply at least one .workbook file')
 print(json.dumps([report(p) for p in sys.argv[1:]],indent=2,ensure_ascii=False))
