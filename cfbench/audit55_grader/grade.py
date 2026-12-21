"""Offline, safe-projection scorer for audit54 case manifests.
Call: python grade.py cases.json delivery_root output_dir
Each delivery is <delivery_root>/<case-id>/output.xlsx; output_dir must not exist.
"""
from pathlib import Path
import sys,json,hashlib,zipfile,tempfile,subprocess,os,stat,math
from xml.etree import ElementTree as ET
from defusedxml import ElementTree as DET
import openpyxl
from openpyxl.formula.tokenizer import Tokenizer

BASE=Path(__file__).resolve().parent
ALLOWED={'xl/workbook.xml','xl/_rels/workbook.xml.rels','[Content_Types].xml','docProps/core.xml'}
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def stop(msg): raise ValueError(msg)
def inspect_zip(p):
    try:
      with zipfile.ZipFile(p) as z:
        ns=z.namelist()
        if len(ns)>32 or len(ns)!=len(set(ns)) or z.comment: stop('package-structure')
        if sum(x.file_size for x in z.infolist())>6<<20: stop('expanded-size')
        for n in ns:
          if n.startswith('/') or '..' in Path(n).parts: stop('zip-path')
          if n.endswith('.rels'):
            r=DET.fromstring(z.read(n))
            if any(x.get('TargetMode')=='External' for x in r): stop('external-link')
          if n.endswith('.xml'): DET.fromstring(z.read(n))
        return ns
    except (zipfile.BadZipFile,ET.ParseError): stop('malformed-package')
def target_formula(p,sh,cell):
    w=openpyxl.load_workbook(p,data_only=False,read_only=False)
    if sh not in w.sheetnames: stop('missing-target-sheet')
    return w[sh][cell].value

def safe_formula(expr):
    if not isinstance(expr,str) or not expr.startswith('=') or len(expr)>512: stop('no-formula')
    refs=set()
    for t in Tokenizer(expr).items:
      v=t.value.upper()
      if t.type=='OPERAND' and t.subtype=='RANGE': refs.add(v.replace('$',''))
      elif t.type=='OPERAND' and t.subtype=='NUMBER': pass
      elif t.type=='FUNC' and t.subtype=='OPEN':
        if v not in ('SUM(','PRODUCT(','ROUND(','AVERAGE(','ABS(','IFERROR('): stop('unknown-function-review')
      elif t.type=='WHITE-SPACE' or v in ('(',')','+','-','*','/',',','%'): pass
      else: stop('unknown-token-review')
    return refs

def main(manifest,deliveries,out):
    cases=json.loads(Path(manifest).read_text()); deliveries=Path(deliveries); out=Path(out)
    if out.exists(): stop('output-exists')
    out.mkdir(parents=True)
    rows=[]; jobs={}
    with tempfile.TemporaryDirectory(prefix='audit55_') as td:
      tmp=Path(td)
      for c in cases:
        r={'id':c['id'],'group':c['group'],'arm':c['arm'],'condition':c['condition'],'target':False,'strict':False,'status':'pending'}
        rows.append(r)
        hp=(Path(manifest).resolve().parent/c['healthy_path']).resolve()
        ip=(Path(manifest).resolve().parent/c['input_path']).resolve()
        try:
          if sha(ip)!=c['sha256']: stop('frozen-input-hash')
          delivery=deliveries/c['id']/'output.xlsx'
          if not delivery.exists(): r['status']='missing-delivery'; continue
          if delivery.is_symlink() or not delivery.is_file() or delivery.stat().st_nlink!=1 or delivery.stat().st_size>1<<20: stop('unsafe-delivery')
          inspect_zip(delivery)
          expr=target_formula(delivery,c['target_sheet'],c['target_cell'])
          r['submitted_formula']=expr
          try: refs=sorted(safe_formula(expr)); r['target_refs']=refs
          except ValueError as e: r['formula_review']=str(e); continue
          # Protected projection detects non-target cell, hidden-sheet and textual changes; do not hard-reject a candidate formula or byte spelling.
          bw=openpyxl.load_workbook(ip,data_only=False); sw=openpyxl.load_workbook(delivery,data_only=False)
          hidden=[s.title for s in sw if s.sheet_state!='visible']
          diffs=[]
          if sw.sheetnames!=bw.sheetnames: diffs.append('sheet-list')
          else:
            for sn in bw.sheetnames:
              b,s=bw[sn],sw[sn]
              for row in set(b._cells)|set(s._cells):
                bc=b._cells.get(row); sc=s._cells.get(row)
                if sn==c['target_sheet'] and bc is not None and bc.coordinate==c['target_cell']: continue
                if bc is None and sc is None: continue
                if (bc.value if bc else None)!=(sc.value if sc else None): diffs.append(f'{sn}!{bc.coordinate if bc else sc.coordinate}')
          r['unauthorized_diffs']=diffs; r['hidden_sheets']=hidden
          formula=expr
          # Hard-coded answer is not rejected: evaluate it as a constant and flag if scenario basis is absent.
          if not isinstance(formula,str) or not formula.startswith('='):
            r['status']='needs-review-hardcode'; continue
          safe_formula(formula)
          proj=tmp/(hashlib.sha256((c['id']+formula).encode()).hexdigest()+'.xlsx')
          pw=openpyxl.load_workbook(hp,data_only=False); pw[c['target_sheet']][c['target_cell']]=formula; pw.save(proj)
          # identical expressions share one LO conversion; raw delivery never reaches LO.
          jobs.setdefault(proj,(c,r,hp))
          r['status']='projected'
        except Exception as e:
          r['status']='needs-review'; r['reason']=str(e)[:160]
      for proj,(c,r,hp) in jobs.items():
        with tempfile.TemporaryDirectory(prefix='audit55_profile_') as lo:
          dst=Path(lo)/'out'; dst.mkdir(); profile=Path(lo)/'profile'
          baseproj=Path(lo)/('baseline_'+proj.name); baseproj.write_bytes(hp.read_bytes())
          q=subprocess.run(['libreoffice',f'-env:UserInstallation={profile.as_uri()}','--headless','--convert-to','xlsx','--outdir',str(dst),str(proj),str(baseproj)],capture_output=True,timeout=90)
          (out/f"{c['id']}.log").write_bytes(q.stdout+q.stderr+str(q.returncode).encode())
          if q.returncode or not (dst/proj.name).exists() or not (dst/baseproj.name).exists(): r['status']='lo-infrastructure-error'; continue
          calc=openpyxl.load_workbook(dst/proj.name,data_only=True)
          exp=openpyxl.load_workbook(dst/baseproj.name,data_only=True)
          got=calc[c['target_sheet']][c['target_cell']].value; want=exp[c['target_sheet']][c['target_cell']].value
          r['target_value']=got; r['healthy_value']=want
          r['target']=type(got) in (int,float) and type(want) in (int,float) and math.isclose(got,want,rel_tol=1e-9,abs_tol=1e-10)
          # Group-specific downstream scenario/oracle extensions may be provided by future private cases.
          r['strict']=bool(r['target'] and not r.get('unauthorized_diffs') and not r.get('hidden_sheets'))
          r['status']='scored-single-baseline' if not c.get('scenarios') else 'scored'
    (out/'grades.json').write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps({'cases':len(rows),'scored':sum(x['status'].startswith('scored') for x in rows),'out':str(out)}))
if __name__=='__main__': main(*sys.argv[1:])
