"""Build an offline 6-family/3-mechanism confirmatory workbook suite."""
from __future__ import annotations
import hashlib,json,random,shutil,subprocess,tempfile,os,re,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
from decimal import Decimal
from openpyxl import load_workbook
from cfbench.v30_semisynthetic_bench import _refresh, numeric_cells, norm, cellkey, equivalent_formula, classify_s2_error
REPO=Path(__file__).resolve().parents[1]
SOURCE=Path('/mnt/docker_disk/tmp/data/OfficeAgent_hard80_20261219/private/gold')
ROOT=REPO/'artifacts_research_archive/phase3_mechanism_local/data_v31'
SEED=20261221
FAMILIES=[('dbg02','ssv2_dbg_02_01_02','Embedded Hardcode - Corrupted Model.xlsx'),('fm02','ssv2_fm_02_02_02','02_02_PP_input.xlsx'),('fm12','ssv2_fm_12_12_02','12_02_Infra_input.xlsx'),('dbg11','ssv2_dbg_11_02_01','Double Counting - Corrupted Model.xlsx'),('fm01','ssv2_fm_01_01_01','01_01_Education_input.xlsx'),('fm15','ssv2_fm_15_15_01','15_01_KIMS_input.xlsx')]
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def formulas(path):
 w=load_workbook(path,data_only=False,read_only=True); out=[]
 for s in w:
  for row in s.iter_rows():
   for c in row:
    if isinstance(c.value,str) and c.value.startswith('=') and c.row>5: out.append((s.title,c.coordinate,c.value))
 w.close(); return out

def shift_seeded_calendar(path, years=30):
    """Move the complete business calendar uniformly beyond prototype years."""
    w=load_workbook(path,data_only=False)
    for ws in w:
      for c in list(ws._cells.values()):
       if hasattr(c.value,'year') and c.value.__class__.__name__=='datetime': c.value=c.value.replace(year=c.value.year+years)
    w.save(path);w.close()

def xml_numeric_literals(path):
    """Raw worksheet numeric literals, including date serials, as Decimals."""
    out=set(); ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    with zipfile.ZipFile(path) as z:
      for name in z.namelist():
       if name.startswith('xl/worksheets/sheet') and name.endswith('.xml'):
        root=ET.fromstring(z.read(name))
        for c in root.findall('.//m:c',ns):
         if c.attrib.get('t') not in (None,'n'): continue
         if c.find('m:f',ns) is not None: continue
         v=c.find('m:v',ns)
         if v is not None and v.text is not None:
          try: out.add(Decimal(v.text))
          except Exception: pass
    return out

def assert_zero_xml_overlap(source, artifact):
    overlap=xml_numeric_literals(source)&xml_numeric_literals(artifact)
    if overlap: raise AssertionError(f'XML numeric literal overlap {Path(artifact).name}: {sorted(overlap)[:20]}')
    return True


def lo_cached_value(path, sheet, cell):
    path=Path(path)
    if path.stat().st_size>1024**3: raise RuntimeError('1GiB fuse tripped before LO')
    with tempfile.TemporaryDirectory(prefix='v31-target-',dir='/dev/shm') as td:
      t=Path(td);t.chmod(0o700);profile=t/'profile';profile.mkdir(mode=0o700);out=t/'out';out.mkdir(mode=0o700)
      p=subprocess.run(['timeout','120s','libreoffice',f'-env:UserInstallation=file://{profile}','--headless','--convert-to','xlsx','--outdir',str(out),str(path.resolve())],capture_output=True,text=True)
      if p.returncode or not (out/path.name).is_file(): raise RuntimeError(f'LO target recalc failed {path}: {p.returncode} {p.stderr}')
      w=load_workbook(out/path.name,data_only=True,read_only=True);v=w[sheet][cell].value;w.close()
      if not isinstance(v,(int,float)) or isinstance(v,bool): raise RuntimeError(f'non-numeric LO target {sheet}!{cell}: {v!r}')
      return float(v)

def shown_precision(number_format):
    fmt=str(number_format).split(';')[0]
    decimals=len(fmt.split('.',1)[1].split('%',1)[0]) if '.' in fmt else 0
    return max(0,decimals+(2 if '%' in fmt else 0))

def build(root=ROOT,seed=SEED):
 root=Path(root); root.mkdir(parents=True,exist_ok=True); manifest=[]; records=[]; hardcode_rows=[]
 for fam,folder,name in FAMILIES:
  src=SOURCE/folder/name
  if not src.is_file(): records.append({'family':fam,'status':'missing source','path':str(src)}); continue
  fs=formulas(src)
  if len(fs)<3: records.append({'family':fam,'status':'insufficient formulas','count':len(fs)}); continue
  by={}
  for x in fs: by.setdefault(x[0],[]).append(x)
  sn=next((k for k,v in by.items() if len(v)>=3),None)
  if sn is None: records.append({'family':fam,'status':'no shared target sheet'}); continue
  # Freeze the healthy prototype and place one isolated corruption in each copy.
  picks=[by[sn][0]]*3
  if fam=='dbg02':
   wsrc=load_workbook(src,data_only=False,read_only=True); target_formula=wsrc['Ex 3 - PF P&L']['D16'].value; wsrc.close()
   picks=[('Ex 3 - PF P&L','D16',target_formula)]*3
  elif fam=='fm01':
   wsrc=load_workbook(src,data_only=False,read_only=True); target_formula=wsrc['Consolidated P&L']['F52'].value; wsrc.close()
   picks=[('Consolidated P&L','F52',target_formula)]*3
  elif fam=='dbg11': picks=[('DCF','C9','=WACC!C22')]*3
  elif fam=='fm12': picks=[('Valuation','C22','=WACC!C15')]*3
  elif fam=='fm15': picks=[('Consol_annual','N20','=N19/N6')]*3
  elif fam=='fm02': picks=[('Ratios','C31',"='IS,BS,CF'!E31/'IS,BS,CF'!E19")]*3
  healthy=root/'families'/fam/'gold.xlsx'; healthy.parent.mkdir(parents=True,exist_ok=True); _refresh(src,healthy,seed,'s2_shared',list(numeric_cells(src).values())); shift_seeded_calendar(healthy,30)
  # Restore audited discrete scenario selectors to legal source branches after numeric resampling.
  if fam=='dbg02':
   sw=load_workbook(healthy); sw['Ex 1 - LBO']['C9']='=MATCH("Case 3",{"Case 1","Case 2","Case 3"},0)'; sw.save(healthy); sw.close()
  if fam=='fm01':
   sw=load_workbook(healthy); sw['DCF Valuation']['P1']='=ROW(A1)'; sw['DCF Valuation']['P2']='=ROW(A2)'; sw['DCF Valuation']['P3']='=ROW(A3)'; sw['DCF Valuation']['E1']='=MATCH("Management",$Q$1:$Q$3,0)'; sw.save(healthy); sw.close()
  overlap={norm(v) for v in numeric_cells(src).values()} & {norm(v) for v in numeric_cells(healthy).values()}
  if overlap: raise AssertionError(f'{fam} numeric literal overlap: {sorted(map(str,overlap))[:5]}')
  healthy_value=lo_cached_value(healthy,picks[0][0],picks[0][1])
  wfmt=load_workbook(healthy,data_only=False,read_only=True); fmt=wfmt[picks[0][0]][picks[0][1]].number_format; wfmt.close()
  hard_value=round(healthy_value,shown_precision(fmt))
  rel=abs(hard_value-healthy_value)/abs(healthy_value) if healthy_value else 0
  if not (hard_value!=healthy_value and hard_value*healthy_value>0 and rel<.01): raise AssertionError(f'{fam} hardcode precision gate failed {hard_value} vs {healthy_value} ({rel})')
  for kind,(sheet,addr,formula) in zip(('double','crossref','hardcode'),picks):
   case=root/f'{fam}_{kind}'; inp=case/'public/input/model.xlsx'; inp.parent.mkdir(parents=True,exist_ok=True)
   shutil.copy2(healthy,inp); w=load_workbook(inp,data_only=False); c=w[sheet][addr]
   if kind=='double': c.value=f'=({formula.lstrip("=")})+({formula.lstrip("=")})'
   elif kind=='crossref':
    other=next((k for k,v in by.items() if k!=sheet and v),None)
    if other is None: w.close(); continue
    if fam=='dbg02': other,ra='Ex 4 - Organic Operating Model','D25'
    elif fam=='fm01': other,ra='P&L - Segment 2','F36'
    elif fam=='dbg11': other,ra='WACC','C14'
    elif fam=='fm12': other,ra='WACC','C11'
    elif fam=='fm15': other,ra='IS_BS_CF','B8'
    elif fam=='fm02': other,ra='IS,BS,CF','E25'
    else: other,ra,rf=by[other][0]
    c.value=("='IS,BS,CF'!E25/'IS,BS,CF'!E19" if fam=='fm02' else f"='{other}'!{ra}")
   else:
    c.value=hard_value
   w.save(inp); w.close(); assert_zero_xml_overlap(src,inp)
   (case/'public').mkdir(exist_ok=True); (case/'public/TASK.md').write_text('Repair the single intentionally changed formula in the supplied workbook. Save as output/model.xlsx.\n')
   meta={'family':fam,'kind':kind,'sheet':sheet,'cell':addr,'expected':formula,'source_sha256':sha(src)}
   (case/'private').mkdir(exist_ok=True); (case/'private/target.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n')
   records.append({'family':fam,'kind':kind,'input':str(inp),'input_sha256':sha(inp),'gold':str(healthy),'gold_sha256':sha(healthy),'target':f'{sheet}!{addr}'})
  assert_zero_xml_overlap(src,healthy)
  hardcode_rows.append({'family':fam,'target':f'{picks[0][0]}!{picks[0][1]}','lo_gold_value':healthy_value,'hardcode_actual':hard_value,'relative_difference':rel,'display_precision':shown_precision(fmt),'gold_sha256':sha(healthy),'hardcode_input_sha256':sha(root/f'{fam}_hardcode/public/input/model.xlsx')})
  manifest.append({'family':fam,'source':str(src),'source_sha256':sha(src),'formula_count':len(fs)})
 (root/'hardcode_evidence.json').write_text(json.dumps(hardcode_rows,ensure_ascii=False,indent=2)+'\n')
 (root/'manifest.json').write_text(json.dumps({'seed':seed,'families':manifest,'cases':records},ensure_ascii=False,indent=2)+'\n')
 return root
if __name__=='__main__': print(build())

def unquote_simple_sheet(value):
    """Only unquote simple Excel sheet identifiers outside string literals."""
    if not isinstance(value, str) or not value.startswith("=") or "'" not in value:
        return value
    tokens = re.compile(r'''"(?:[^"]|"")*"|'(?:[^']|'')*'!''')
    def replace(match):
        token = match.group()
        if re.fullmatch(r"'[A-Za-z_][A-Za-z_0-9.]*'!", token):
            return token[1:-2] + "!"
        return token
    return tokens.sub(replace, value)


def fixed_address(value):
    # A single direct reference is evaluated at the submitted coordinate.
    value = unquote_simple_sheet(value)
    if isinstance(value, str) and re.fullmatch(r"=(?:[A-Za-z_][A-Za-z_0-9.]*!)?\$?[A-Za-z]{1,3}\$?[1-9][0-9]*", value):
        return value.replace("$", "")
    return value


def score(case_dir, workbook_path):
    """Score one target repair and reject any collateral cell/value/style change."""
    case=Path(case_dir); meta=json.loads((case/'private/target.json').read_text())
    source=load_workbook(case/'public/input/model.xlsx',data_only=False)
    actual=load_workbook(workbook_path,data_only=False)
    gold=load_workbook(case.parent/'families'/meta['family']/'gold.xlsx',data_only=False)
    key=(meta['sheet'],meta['cell'])
    if source.sheetnames!=actual.sheetnames: return 'PROTECTED'
    for sn in source.sheetnames:
      for ri,ci in set(source[sn]._cells)|set(actual[sn]._cells):
        c=source[sn].cell(ri,ci); a=actual[sn].cell(ri,ci)
        if (sn,c.coordinate)==key: continue
        if cellkey(fixed_address(c.value))!=cellkey(fixed_address(a.value)) or c.style_id!=a.style_id: return 'PROTECTED'
    expected=gold[meta['sheet']][meta['cell']].value; got=actual[meta['sheet']][meta['cell']].value
    if cellkey(fixed_address(got))==cellkey(fixed_address(expected)): return 'PASS'
    kind=classify_s2_error(got,expected)
    if kind=='unknown' and meta.get('kind')=='crossref' and isinstance(got,str) and got.startswith('='): kind='crossref'
    return {'double':'DOUBLE','crossref':'CROSSREF','hardcode':'HARDCODE'}.get(kind,'TARGET')

def randomized_schedule(root=ROOT, seed=SEED):
    data=json.loads((Path(root)/'manifest.json').read_text()); cases=data['cases']; fams=[f[0] for f in FAMILIES]
    if len(cases)!=18: raise AssertionError(f'expected 18 cases, got {len(cases)}')
    rng=random.Random(seed); order=fams.copy(); rng.shuffle(order); kinds=['double','crossref','hardcode']; rng.shuffle(kinds)
    slots=[]
    for b in range(6):
      selected=[order[(b+j)%6] for j in range(3)]
      for j,fam in enumerate(selected):
       family_index=order.index(fam); kind=kinds[(b+family_index)%3]
       rec=next(x for x in cases if x['family']==fam and x['kind']==kind)
       slots.append({'slot':len(slots)+1,'block':b+1,'family':fam,'kind':kind,'case':Path(rec['input']).parent.parent.parent.name})
    assert len({x['case'] for x in slots})==18
    for b in range(6): assert {x['kind'] for x in slots[3*b:3*b+3]}==set(kinds)
    p=Path(root)/'randomized_schedule.json';raw=(json.dumps(slots,ensure_ascii=False,indent=2)+'\n').encode();p.write_bytes(raw)
    (Path(root)/'randomized_schedule.sha256').write_text(hashlib.sha256(raw).hexdigest()+'  randomized_schedule.json\n')
    return slots

def normalize_range_formula(value):
    if not isinstance(value,str): return value
    v=fixed_address(value).replace(' ','')
    if v.startswith('=+'): v='='+v[2:]
    v=re.sub(r'\b([A-Z]{1,3}\d+):\1\b',r'\1',v,flags=re.I)
    return v.upper()

def equivalent_single_cell_formula(actual,expected):
    return normalize_range_formula(actual)==normalize_range_formula(expected)
