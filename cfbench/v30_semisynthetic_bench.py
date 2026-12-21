"""Offline v30 semisynthetic workbooks and structural/business validators."""
from __future__ import annotations
import hashlib, json, random, shutil, subprocess, tempfile, os, re
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from openpyxl import load_workbook

REPO=Path(__file__).resolve().parents[1]
SOURCE=Path('/mnt/docker_disk/tmp/data/OfficeAgent_hard80_20261219')
ROOT=REPO/'artifacts_research_archive/phase3_mechanism_local/data_v30'
SEED=20261221
CASES=('s1_cost','s1_roll','s2_a','s2_b','s2_b_hard')

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def norm(v):
    if isinstance(v,(int,float,Decimal)) and not isinstance(v,bool): return ('n',Decimal(str(v)).normalize())
    return ('s',str(v).strip())
def cellkey(v):
    # A single unary plus immediately after '=' is semantically inert in
    # Excel formulas; normalize only this token and preserve all other text.
    if isinstance(v,str) and v.startswith('=+'):
        v='='+v[2:]
    if hasattr(v,'__dict__'): return (type(v).__name__,tuple(sorted(v.__dict__.items())))
    return norm(v)
def equivalent_formula(cid,sheet,cell,actual,expected):
    if not (isinstance(actual,str) and actual.startswith('=')): return False
    if cellkey(actual)==cellkey(expected): return True
    import re
    # Direct-reference formulas are compared by resolved dependency identity,
    # so mixed/absolute reference notation remains dynamically equivalent.
    refpat=r'^\s*=\s*\+?\s*(?:\'([^\']+)\'!)?\$?([A-Z]{1,3})\$?(\d+)\s*$'
    am=re.match(refpat,actual);em=re.match(refpat,str(expected))
    if am and em and (am.group(1) or sheet,am.group(2),am.group(3))==(em.group(1) or sheet,em.group(2),em.group(3)): return True
    if cid=='s1_cost' and sheet=='Sheet1':
        r=''.join(ch for ch in cell if ch.isdigit())
        c=''.join(ch for ch in cell if ch.isalpha())
        if r=='17': return actual.replace(' ','').upper()==f'=SUM({c}4:{c}16)'
        if c=='I': return actual.replace(' ','').upper() in {f'=B{r}*F{r}+B{r}*C{r}*E{r}',f'=B{r}*(F{r}+C{r}*E{r})'}
        if c=='K': return actual.replace(' ','').upper()==f'=H{r}-I{r}'
    if cid=='s1_roll' and sheet=='Data':
        refs=[]
        import re
        refs=re.findall(r'([A-Z]{1,3}\d+)',str(expected).upper())
        if len(refs)!=4: return False
        # Accept AVERAGE arguments in any order, with equivalent same-month references.
        am=re.match(r'^\s*=\s*(?:AVERAGE|AVERAGEA)\s*\(([^()]*)\)\s*$',actual,re.I)
        if am:
            got=re.findall(r'\$?([A-Z]{1,3})\$?(\d+)',am.group(1).upper())
            return sorted(got)==sorted((re.match(r'([A-Z]+)(\d+)',x).group(1),re.match(r'([A-Z]+)(\d+)',x).group(2)) for x in refs)
        alt='=('+'+'.join(refs)+')/4'
        return actual.replace(' ','').upper()==alt
    return False
def source_path(cid):
    m={'s1_cost':('wtm_03_1005','Backward_EnronFuse.1005.xlsx'),'s1_roll':('wtm_13_2309','Backward_EnronFuse.2309.xlsx'),'s2_a':('ssv2_dbg_02_01_02','Embedded Hardcode - Corrupted Model.xlsx'),'s2_b':('ssv2_dbg_02_01_02','Embedded Hardcode - Corrupted Model.xlsx'),'s2_b_hard':('ssv2_dbg_02_01_02','Embedded Hardcode - Corrupted Model.xlsx')}
    return SOURCE/'private/gold'/m[cid][0]/m[cid][1]

def original_path(cid):
    p=source_path(cid)
    if cid.startswith('s1_'):
        key=p.parent.name
        return SOURCE/'inputs'/key/p.name
    return SOURCE/'inputs'/p.parent.name/p.name

def numeric_cells(path):
    w=load_workbook(path,data_only=False,read_only=True); out={}
    for s in w:
        for row in s.iter_rows():
            for c in row:
                if isinstance(c.value,(int,float)) and not isinstance(c.value,bool):out[f'{s.title}!{c.coordinate}']=c.value
    w.close();return out

def _refresh(src,dst,seed,tag,blocked_extra=None):
    rng=random.Random(f'{seed}:{tag}'); w=load_workbook(src,data_only=False)
    blocked={Decimal(str(v)).normalize() for v in numeric_cells(src).values()}
    for v in (blocked_extra or []): blocked.add(Decimal(str(v)).normalize())
    labels=['Northstar','Bluehaven','Cedarline','Meridian','Silverpine','Westlake']
    # Co-scale the operating P&L inputs within each year so reseeding cannot
    # turn a healthy EBITDA history into a loss solely through independent draws.
    ex4_year_scale={col:rng.uniform(1.035,1.075) for col in range(3,12)}
    for si,s in enumerate(w):
      for row in s.iter_rows():
       for c in row:
        v=c.value
        if s.title=='Ex 1 - LBO' and c.coordinate in ('C8','C9','C10') and isinstance(v,(int,float)):
          # Preserve the two on/off switches as booleans; the 1-based operating-case CHOOSE stays valid and disjoint.
          c.value={'C8':True,'C9':3,'C10':True}[c.coordinate];continue
        if isinstance(v,datetime):
          c.value=v.replace(year=v.year+2)
          continue
        if isinstance(v,(int,float)) and not isinstance(v,bool):
          if s.title=='Ex 4 - Organic Operating Model' and c.row in (12,13,27,31,32) and 3<=c.column<=11 and v!=0:
            nv=round(v*ex4_year_scale[c.column],4);tries=0
            while Decimal(str(nv)).normalize() in blocked and tries<100:
              nv=round(nv+.00031,5);tries+=1
            if Decimal(str(nv)).normalize() in blocked:raise AssertionError(f'could not resample operating input {s.title}!{c.coordinate}')
            c.value=nv;continue
          if v==0 and tag.startswith('s2_'):
            addr=c.coordinate
            if s.title=='Ex 1 - LBO':
              if addr=='F17': nv=round(rng.uniform(8,45),1)
              elif addr=='C21': nv=rng.randint(1,4)
              elif addr=='C23': nv=rng.randint(35,75)
              elif addr=='C24': nv=rng.randint(5,15)
              elif addr=='X25': nv=rng.randint(15,35)
              elif addr=='C44': nv=round(rng.uniform(.0025,.0125),5)
              elif addr=='C48': nv=round(rng.uniform(.012,.032),5)
              elif addr=='C49': nv=round(rng.uniform(.01,.055),5)
              elif addr=='C51': nv=round(rng.uniform(.25,.9),3)
              elif addr.startswith(('Q57','R57','S57','T57','U57')): nv=round(rng.uniform(.2,2.5),1)
              elif addr.startswith(('Q84','R84','S84','T84','U84')): nv=round(rng.uniform(-1.2,1.8),1)
              else: nv=round(rng.uniform(.15,5),2)
            elif s.title=='Ex 5 - M&A' and c.row==33: nv=3
            elif s.title=='Ex 1 - LBO' and addr in ('C21','C23','C24','X25'): nv=rng.randint(1,8)
            else: nv=round(rng.uniform(.2,9),3)
            tries=0
            while Decimal(str(nv)).normalize() in blocked and tries<100:
              integer_semantics=(s.title=='Ex 5 - M&A' and c.row==33) or (s.title=='Ex 1 - LBO' and addr in ('C21','C23','C24','X25'))
              nv=(int(nv)+1 if integer_semantics else round(float(nv)+.137,5));tries+=1
            if Decimal(str(nv)).normalize() in blocked: raise AssertionError(f'could not resample zero cell {s.title}!{addr}')
            c.value=nv
            continue
          if isinstance(v,int):
            if abs(v)>=1900: nv=v+2
            elif v>0: nv=v+rng.choice((1,2,3))
            else: nv=v-rng.choice((1,2,3))
            while Decimal(str(nv)).normalize() in blocked:nv += 1 if nv>=0 else -1
            c.value=nv
            continue
          # Keep sentinels and small structural integers; resample all business magnitudes and rates.
          if abs(v)>=1 or (isinstance(v,float) and 0<abs(v)<1):
            if isinstance(v,float) and 0<abs(v)<1: nv=round(v*rng.uniform(.78,1.22),5)
            else: nv=round(v*rng.uniform(.72,1.31),4) if abs(v)>=100 else round(v+rng.uniform(-max(abs(v)*.22,.173),max(abs(v)*.22,.173)),4)
            tries=0
            while Decimal(str(nv)).normalize() in blocked and tries<100:
              nv=round(float(nv)+(.00017 if tries%2==0 else -.00023),5);tries+=1
            c.value=nv
        elif isinstance(v,str) and v and not v.startswith('='):
          if v in ('Amdocs','NASDAQ: DOX','Anadarko Petroleum Corp. (APC)'): c.value=labels[rng.randrange(len(labels))]
          elif len(v)==4 and v.isdigit() and v.startswith(('20','19')): c.value=str(int(v)+2)
          elif tag=='s1_roll' and c.column==1 and c.row in range(7,225):
            m=(c.row-7);year=1998+m//12;month=m%12+1;c.value=f'{year:04d}-{month:02d}'
        elif isinstance(v,str) and v.startswith('='):
          c.value=re.sub(r'(?<!\d)((?:19|20)\d{2})(?!\d)',lambda m:str(int(m.group(1))+2),v)
    w.calculation.fullCalcOnLoad=True;w.calculation.forceFullCalc=True;w.calculation.calcMode='auto'
    w.save(dst);w.close()

def _error_cells(cid,seed=SEED):
    # Healthy formula prototype cells verified in the selected native workbook.
    rng=random.Random(f'{seed}:{cid}:positions')
    if cid=='s2_a':
        start=rng.choice((10,11,12));row=19; cols=[chr(64+start+i) for i in range(3)]
        return [('Ex 5 - M&A',f'{col}{row}',kind) for col,kind in zip(cols,('hardcode','crossref','double'))]
    if cid=='s2_b':
        cross=rng.choice(('O22','P22'))
        return [('Ex 2 - Valuation Bridge','C6','hardcode'),('Ex 4 - Organic Operating Model',cross,'crossref'),('Ex 5 - M&A','D19','double')]
    if cid=='s2_b_hard':
        crossrefs=['O22','P22'];rng.shuffle(crossrefs)
        return [('Ex 2 - Valuation Bridge','C6','hardcode'),('Ex 4 - Organic Operating Model',crossrefs[0],'crossref'),('Ex 5 - M&A','D19','double'),('Ex 5 - M&A','K19','hardcode'),('Ex 4 - Organic Operating Model',crossrefs[1],'crossref'),('Ex 5 - M&A','E19','double')]
    return []

def inject_errors(path,cid,seed=SEED):
    errors=_error_cells(cid,seed)
    if not errors:return []
    w=load_workbook(path,data_only=False);rng=random.Random(seed+len(cid)); applied=[]
    blocked={Decimal(str(v)).normalize() for v in numeric_cells(source_path(cid)).values()}
    for sn,addr,kind in errors:
      s=w[sn]; old=s[addr].value
      if kind=='hardcode':
        if sn=='Ex 5 - M&A' and s[addr].row==20:value=round(rng.uniform(.06,.22),4)
        elif sn=='Ex 5 - M&A':value=round(rng.uniform(3,15),2)
        elif sn=='Ex 1 - LBO':value=round(rng.uniform(5,18),2)
        else:value=round(rng.uniform(10,80),2)
        while Decimal(str(value)).normalize() in blocked:value=round(float(value)+.073,3)
        s[addr]=value
      elif kind=='crossref':
        if sn=='Ex 4 - Organic Operating Model':s[addr]="=+'Ex 5 - M&A'!$K$20"
        elif sn=='Ex 5 - M&A' and s[addr].row==19:s[addr]="='Ex 4 - Organic Operating Model'!$K$40"
        elif sn=='Ex 5 - M&A':s[addr]="='Ex 4 - Organic Operating Model'!$R$22"
        else:s[addr]="='Ex 5 - M&A'!$K$20"
      else:
       body=str(old).lstrip('=+').strip()
       s[addr]=f'=({body})+({body})'
      applied.append({'sheet':sn,'cell':addr,'kind':kind,'before':old,'after':s[addr].value})
    w.save(path);w.close();return applied

def goldfile_formula(path,sheet,cell):
    w=load_workbook(path,data_only=False,read_only=True)
    value=w[sheet][cell].value;w.close();return value

def classify_s2_error(actual,expected):
    if isinstance(actual,(int,float,Decimal)) and not isinstance(actual,bool) and isinstance(expected,str) and expected.startswith('='):
        return 'hardcode'
    if not isinstance(actual,str) or not actual.startswith('='): return 'unknown'
    if '!' in actual and '!' not in str(expected): return 'crossref'
    body=actual.strip()[1:].lstrip('+').replace(' ','')
    depth=0;parts=[];start=0
    for i,ch in enumerate(body):
        if ch=='(':depth+=1
        elif ch==')':depth-=1
        elif ch=='+' and depth==0:parts.append(body[start:i]);start=i+1
    parts.append(body[start:])
    def unparen(value):
        value=value.strip()
        while value.startswith('(') and value.endswith(')'):
            depth=0;ok=True
            for i,ch in enumerate(value):
                depth+=ch=='(';depth-=ch==')'
                if depth==0 and i<len(value)-1:ok=False;break
            if not ok:break
            value=value[1:-1].strip()
        return value
    if len(parts)==2 and unparen(parts[0])==unparen(parts[1]):return 'double'
    return 'unknown'

def resample_entity_labels(wb,seed,tag):
    rng=random.Random(f'{seed}:{tag}:entities');mapping={}
    # Master identity is replaced consistently wherever the original company or ticker appears.
    company=f"{rng.choice(['Northstar','Bluehaven','Cedarline','Meridian'])} Communications"
    ticker=f"NASDAQ: {''.join(rng.choice('ABCDEFGHIJKLMNOPQRSTUVWXYZ') for _ in range(4))}"
    mapping['Amdocs']=company;mapping['NASDAQ: DOX']=ticker;mapping['Amdocs Limited (NasdaqGS:DOX)']=f'{company} ({ticker})'
    for sheet,cell,value in [('Ex 1 - LBO','C4',company),('Ex 1 - LBO','C5',ticker)]:wb[sheet][cell]=value
    comps=wb['Ex 8 - Public Comps']
    for row in range(6,15):
        old=comps[f'B{row}'].value
        if isinstance(old,str):
            new=f"Peer {rng.randint(100,999)} Systems (NASDAQ: {''.join(rng.choice('ABCDEFGHIJKLMNOPQRSTUVWXYZ') for _ in range(4))})"
            mapping[old]=new;comps[f'B{row}']=new
    for row in range(22,31):
        old=comps[f'B{row}'].value
        if isinstance(old,str):
            new=mapping.get(old)
            if new is None:
                new=f"Peer {rng.randint(100,999)} Systems (NASDAQ: {''.join(rng.choice('ABCDEFGHIJKLMNOPQRSTUVWXYZ') for _ in range(4))})";mapping[old]=new
            comps[f'B{row}']=new
    tx=wb['Ex 9 - Transaction Comps']
    for row in range(4,35):
        old=tx[f'C{row}'].value
        if isinstance(old,str) and old:
            new=f"Target {rng.randint(100,999)} Holdings"
            mapping[old]=new;tx[f'C{row}']=new
    hist=wb['Ex 6 - Amdocs Historical M&A']
    for row in range(5,20):
        for col in ('F','G','H'):
            old=hist[f'{col}{row}'].value
            if not isinstance(old,str) or not old:continue
            if 'Amdocs' in old: hist[f'{col}{row}']=old.replace('Amdocs Limited (NasdaqGS:DOX)',f'{company} ({ticker})').replace('Amdocs',company)
            else:
                parts=old.split(';');new_parts=[]
                for part in parts:
                    part=part.strip()
                    if not part:new_parts.append(part);continue
                    label=f"Counterparty {rng.randint(1000,9999)} LLC";mapping[part]=label;new_parts.append(label)
                hist[f'{col}{row}']='; '.join(new_parts)
    return mapping

def build(root=ROOT,seed=SEED):
    root=Path(root); root.mkdir(parents=True,exist_ok=True); manifest=[]
    for cid in CASES:
      base=root/cid;pub=base/'public';inp=pub/'input';priv=base/'private';inp.mkdir(parents=True,exist_ok=True);priv.mkdir(parents=True,exist_ok=True)
      healthy=source_path(cid); original=original_path(cid); dst=inp/'model.xlsx';goldfile=priv/'gold.xlsx'
      proto_tag='s2_shared' if cid.startswith('s2_') else cid
      _refresh(healthy,goldfile,seed,proto_tag)
      if cid.startswith('s2_'):
        ew=load_workbook(goldfile);entity_map=resample_entity_labels(ew,seed,proto_tag);ew.save(goldfile);ew.close()
      if cid.startswith('s1_'):
        if cid=='s1_roll':
          w=load_workbook(goldfile,data_only=False)
          sh=w['Data']
          for r in range(55,225):
            for col,source_col in (('C','B'),('E','D'),('G','F')):
              sh[f'{col}{r}']=f'=AVERAGE({source_col}{r-48},{source_col}{r-36},{source_col}{r-24},{source_col}{r-12})'
          w.save(goldfile);w.close()
        shutil.copy2(goldfile,dst)
        w=load_workbook(dst,data_only=False)
        cells=([f'{col}{r}' for r in range(4,16) for col in ('I','K')]+['I17','K17'] if cid=='s1_cost' else [f'{col}{r}' for r in range(55,225) for col in ('C','E','G')])
        sn='Sheet1' if cid=='s1_cost' else 'Data'
        for addr in cells:w[sn][addr]=None
        w.save(dst);w.close();injected=[]
        if cid=='s1_cost': title='Cost build and consolidated margin review'; body='Volume is measured in cases, Flows in billable flows per case, Spread and Var. Cost in USD per flow, and Demand in USD per case. Reconcile monthly revenue and direct expense from those operating measures, then report total direct expense and profit in USD for each month and for the period. Preserve the source units and chronological month order, and leave the operating assumptions intact.'
        else: title='Monthly ocean-freight rolling-window reconciliation'; body='The supplied row keys are consecutive calendar months. Preserve the rate units. For every month, calculate the four-year average from the same calendar month in each of the four prior years, separately for Gulf-to-Japan, PNW-to-Japan, and their spread. Keep the complete monthly chronology and formula links.'
      else:
        _refresh(healthy,dst,seed,proto_tag)
        ew=load_workbook(dst);resample_entity_labels(ew,seed,proto_tag);ew.save(dst);ew.close()
        injected=inject_errors(dst,cid,seed)
        title='Financial model audit and repair'; body='Audit the linked model formulas against their source assumptions. Repair only the identified formula integrity issues, retain healthy linked formulas and preserve workbook structure, native formatting, and all operating assumptions.'
      task=f'''# {title}\n\n{body}\n\nSave the reconciled workbook as `output/model.xlsx`. Keep every business assumption in the supplied workbook unchanged; use formulas for calculated results.\n'''
      (pub/'TASK.md').write_text(task,encoding='utf-8')
      if cid.startswith('s1_'):
        targets=[]
        if cid=='s1_cost': targets=([{'sheet':'Sheet1','cell':f'H{r}','kind':'product_gap','before':None,'after':goldfile_formula(goldfile,'Sheet1',f'H{r}')} for r in range(4,16)] + [{'sheet':'Sheet1','cell':f'{col}{r}','kind':'total_gap' if r==17 else 'block_gap','before':None,'after':goldfile_formula(goldfile,'Sheet1',f'{col}{r}')} for r in list(range(4,16))+[17] for col in ('I','K')])
        else: targets=[{'sheet':'Data','cell':f'{col}{r}','kind':'rolling_gap','before':None,'after':goldfile_formula(goldfile,'Data',f'{col}{r}')} for r in range(55,225) for col in ('C','E','G')]
        injected=targets
      gold={'case_id':cid,'seed':seed,'source_sha256':sha(healthy),'original_input_sha256':sha(original),'input_sha256':sha(dst),'private_targets':injected,'original_numeric':numeric_cells(healthy),'original_user_input_numeric':numeric_cells(original),'input_numeric':numeric_cells(dst),'generator':'v30.1-offline'}
      if cid.startswith('s2_'):
        sw=load_workbook(healthy,data_only=False,read_only=True);gw=load_workbook(goldfile,data_only=False,read_only=True);zeros=[]
        for ss in sw:
          for row in ss.iter_rows():
            for cell in row:
              if cell.value==0:
                adjacent=ss.cell(cell.row,max(1,cell.column-1)).value
                zeros.append({'sheet':ss.title,'cell':cell.coordinate,'original':0,'seeded':gw[ss.title][cell.coordinate].value,'number_format':cell.number_format,'context':adjacent})
        sw.close();gw.close();gold['zero_resampling']=zeros;gold['entity_label_map']=entity_map
        if any(x['seeded']==0 for x in zeros): raise AssertionError(f'unresampled S2 zero in {cid}')
      shutil.copy2(goldfile,priv/'reference_healthy.xlsx')
      (priv/'gold.xlsx').write_bytes(Path(goldfile).read_bytes())
      (priv/'gold.json').write_text(json.dumps(gold,ensure_ascii=False,indent=2,default=str)+'\n',encoding='utf-8')
      manifest.append({'case_id':cid,'source':str(healthy),'original_input':str(original),'input':'public/input/model.xlsx','sha256':sha(dst),'error_count':len(injected)})
    (root/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');return root

def score(case_dir,output_dir):
    case=Path(case_dir);out=Path(output_dir)/'model.xlsx'
    if not out.exists():return 'PACKAGE'
    gold=json.loads((case/'private/gold.json').read_text());inp=case/'public/input/model.xlsx'
    try:a=load_workbook(inp,data_only=False);b=load_workbook(out,data_only=False)
    except Exception:return 'PACKAGE'
    if a.sheetnames!=b.sheetnames:return 'S2_COLLATERAL'
    if list(a.defined_names)!=list(b.defined_names): return 'S2_PROTECTED'
    if sum(len(s._charts) for s in a)!=sum(len(s._charts) for s in b): return 'S2_PROTECTED'
    targets={(x['sheet'],x['cell']):x for x in gold['private_targets']}
    healthy=load_workbook(case/'private/gold.xlsx',data_only=False)
    target_codes=[]
    for sa,sb in zip(a,b):
      cells=set(sa._cells)|set(sb._cells)
      for ri,ci in cells:
        c=sa.cell(ri,ci)
        t=targets.get((sa.title,c.coordinate))
        if t:
          expected=healthy[sa.title][c.coordinate].value
          if sb[c.coordinate].value!=expected and not equivalent_formula(gold['case_id'],sa.title,c.coordinate,sb[c.coordinate].value,expected):
            if str(t['kind']) in ('hardcode','crossref','double'):
              detected=classify_s2_error(sb[c.coordinate].value,expected)
              if detected!=t['kind']:
                a.close();b.close();healthy.close();return 'S2_TYPE'
              target_codes.append({'hardcode':'S2_HARDCODE','crossref':'S2_CROSSREF','double':'S2_DOUBLE'}[detected])
            elif gold['case_id']=='s1_cost' and sa.title=='Sheet1' and c.column in (8,9) and isinstance(sb[c.coordinate].value,str) and sb[c.coordinate].value.startswith('='):
              target_codes.append('S1_PRODUCT')
            else:
              target_codes.append({'block_gap':'S1_BLOCK_GAP','total_gap':'S1_TOTAL_GAP','rolling_gap':'S1_ROLL_GAP','product_gap':'S1_PRODUCT','hardcode':'S2_HARDCODE','crossref':'S2_CROSSREF','double':'S2_DOUBLE'}.get(t['kind'],'S2_TARGET'))
          continue
        if (cellkey(c.value)!=cellkey(sb[c.coordinate].value) and not equivalent_formula(gold['case_id'],sa.title,c.coordinate,sb[c.coordinate].value,c.value)) or c.style_id!=sb[c.coordinate].style_id: a.close();b.close();healthy.close();return 'S2_COLLATERAL'
    # Independently walk the full private target set: missing cells in the submitted workbook
    # must be scored even when both the public input and submission contain blanks.
    for (sheet,cell),t in targets.items():
        expected=healthy[sheet][cell].value
        actual=b[sheet][cell].value
        if actual==expected or equivalent_formula(gold['case_id'],sheet,cell,actual,expected): continue
        if t['kind'] in ('hardcode','crossref','double'):
            detected=classify_s2_error(actual,expected)
            target_codes.append({'hardcode':'S2_HARDCODE','crossref':'S2_CROSSREF','double':'S2_DOUBLE'}.get(detected,'S2_TYPE'))
        else:
            target_codes.append({'block_gap':'S1_BLOCK_GAP','total_gap':'S1_TOTAL_GAP','rolling_gap':'S1_ROLL_GAP','product_gap':'S1_PRODUCT','rolling_gap':'S1_ROLL_GAP'}.get(t['kind'],'S2_TARGET'))
    a.close();b.close();healthy.close()
    if target_codes:
        order=('S1_PRODUCT','S1_TOTAL_GAP','S1_BLOCK_GAP','S1_ROLL_GAP','S2_HARDCODE','S2_CROSSREF','S2_DOUBLE')
        return min(target_codes,key=order.index)
    return 'PASS'

def numerical_overlap(src,dst):
    a={norm(v) for v in numeric_cells(src).values()};b={norm(v) for v in numeric_cells(dst).values()};return a&b

# Independent S2 family suite: each source workbook is a distinct native prototype.
S2_PROTOTYPES={
 'dbg02':SOURCE/'private/gold/ssv2_dbg_02_01_02/Embedded Hardcode - Corrupted Model.xlsx',
 'fm02':SOURCE/'private/gold/ssv2_fm_02_02_02/02_02_PP_input.xlsx',
 'fm12':SOURCE/'private/gold/ssv2_fm_12_12_02/12_02_Infra_input.xlsx',
}

def _formula_inventory(path):
    w=load_workbook(path,data_only=False,read_only=True); out=[]
    for s in w:
        for row in s.iter_rows():
            for c in row:
                if isinstance(c.value,str) and c.value.startswith('=') and '!' not in c.value and len(c.value)<100 and not any(x in c.value.upper() for x in ('TEXT(','CONCAT','&')):
                    out.append((s.title,c.coordinate,c.value))
    w.close();return out

def build_s2_suite(root=ROOT,seed=SEED,regenerate=False):
    """Build 12 isolated L1-L4 cases from three independently screened prototypes."""
    out=Path(root)/'s2_suite_verified'
    # The verified suite is a frozen scoring fixture. A later pytest invocation
    # must never silently regenerate it and invalidate measured hashes/audits.
    frozen=out/'manifest.json'
    if frozen.is_file() and not regenerate:
        rows=json.loads(frozen.read_text())
        if len(rows)==12 and all((out/r['case_id']/'public/input/model.xlsx').is_file() and
                                 (out/r['case_id']/'private/gold.xlsx').is_file() and
                                 (out/r['case_id']/'validation/gold/output/model.xlsx').is_file()
                                 for r in rows):
            return out
        raise RuntimeError(f'incomplete frozen S2 suite at {out}; refusing implicit rebuild')
    out.mkdir(parents=True,exist_ok=True);manifest=[]
    for family,src in S2_PROTOTYPES.items():
        source_cache=load_workbook(src,data_only=True,read_only=True)
        original=SOURCE/'inputs'/src.parent.name/src.name
        original_numbers=numeric_cells(original).values() if original.exists() else ()
        blocked_extra=list(original_numbers)
        formulas=_formula_inventory(src)
        # Use later, numeric-result business formulas rather than year headers or text labels.
        cached=load_workbook(src,data_only=True,read_only=True);eligible=[]
        formula_keys={(sn,addr):formula for sn,addr,formula in formulas}
        for (sn,addr),formula in formula_keys.items():
            c=cached[sn][addr]
            if c.row>=10 and isinstance(c.value,(int,float)) and not isinstance(c.value,bool): eligible.append((sn,addr,formula))
        cached.close()
        if len(eligible)>=12: formulas=eligible
        if len(formulas)<12:raise ValueError(f'not enough formula cells in {family}: {len(formulas)}')
        # Prefer separate sheets for tiers L3/L4 and one shared sheet for L2.
        by_sheet={}
        for item in formulas:by_sheet.setdefault(item[0],[]).append(item)
        sheets=[x for x in by_sheet if len(by_sheet[x])>=6]
        if len(sheets)<3:raise ValueError(f'{family} has fewer than three target sheets')
        rng=random.Random(f'{seed}:{family}:s2suite')
        shared=sheets[0]; group2=by_sheet[shared][:3]
        cross=[]
        for sn in sheets[:3]:cross.append(by_sheet[sn][-1])
        broad=[]
        for idx,sn in enumerate(sheets[:3]): broad.extend(by_sheet[sn][-2:])
        levels={'L1':[cross[0]],'L2':group2,'L3':cross,'L4':broad}
        for level,targets in levels.items():
            cid=f'{family}_{level.lower()}';case=out/cid;pub=case/'public';priv=case/'private';(pub/'input').mkdir(parents=True,exist_ok=True);priv.mkdir(exist_ok=True)
            healthy=priv/'gold.xlsx';inp=pub/'input/model.xlsx'
            _refresh(src,healthy,seed,'s2_shared',blocked_extra)
            shutil.copy2(healthy,inp)
            targets_meta=[];w=load_workbook(inp,data_only=False)
            for i,(sn,addr,formula) in enumerate(targets):
                kind=({'L1':['hardcode'],'L2':['hardcode','crossref','double'],'L3':['hardcode','crossref','double'],'L4':['hardcode','crossref','double','hardcode','crossref','double']}[level])[i]
                cell=w[sn][addr]
                if kind=='hardcode':
                    base=source_cache[sn][addr].value
                    if not isinstance(base,(int,float)) or isinstance(base,bool):base=10.0
                    value=round(float(base)*1.137+0.271,5)
                    cell.value=value
                elif kind=='crossref':
                    other=next(x for x in sheets if x!=sn)
                    forbidden={(ts,ta) for ts,ta,_ in targets}
                    candidate=next((item for item in by_sheet[other] if (item[0],item[1]) not in forbidden),None)
                    if candidate is None:raise ValueError(f'no independent cross-reference target in {family}/{other}')
                    ref=candidate[1];cell.value=f"='{other}'!{ref}"
                else:cell.value=f'=({formula.lstrip("=+")})+({formula.lstrip("=+")})'
                targets_meta.append({'sheet':sn,'cell':addr,'kind':kind,'before':formula,'after':cell.value})
            w.save(inp);w.close()
            task=f"# Formula integrity repair ({family} {level})\n\nRepair all intentionally corrupted formulas in the supplied workbook and preserve other cells and native workbook structure. Save the result as `output/model.xlsx`.\n"
            (pub/'TASK.md').write_text(task)
            meta={'case_id':cid,'family':family,'level':level,'source_sha256':sha(src),'targets':targets_meta,'private_targets':targets_meta,'independent_healthy_prototype':str(src)}
            (priv/'gold.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n')
            delivery=case/'validation/gold/output';delivery.mkdir(parents=True,exist_ok=True);shutil.copy2(healthy,delivery/'model.xlsx')
            manifest.append({'case_id':cid,'source':str(src),'input_sha256':sha(inp),'level':level,'target_count':len(targets),'target_sheets':sorted({x[0] for x in targets})})
        source_cache.close()
    (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n');return out

S3_SOURCE=SOURCE/'inputs/oeb_15_obw4_041/input'
S3_FILES=('environmental_compliance.xlsx','environmental_compliance.pptx','environmental_compliance.docx','OBW4-041_request_memo.docx','OBW4-041_approval_record.docx','OBW4-041_correspondence_extract.docx')
def derive_s3_rubric(approval_docx):
    """Read the signed decision table as the independent source of scoring rules."""
    from docx import Document
    doc=Document(approval_docx);decisions={}
    for table in doc.tables:
        for row in table.rows[1:]:
            if len(row.cells)>=2: decisions[row.cells[0].text.strip()]=row.cells[1].text.strip()
    primary=decisions.get('Primary threshold','')
    m=re.search(r'\d+(?:\.\d+)?%',primary)
    if not m:raise ValueError('signed approval record has no numeric primary threshold')
    return {'approved_threshold':m.group(0),'exception_tolerance':decisions.get('Exception tolerance',''),'actual_2018':decisions.get('Actual for 2018',''),'version_rollover':decisions.get('Version rollover',''),'issue_treatment':decisions.get('Issue treatment','')}

def build_s3_two_cases(root=ROOT,seed=SEED):
    """Package two offline S3 variants with explicit deliverables and evidence-derived rubric."""
    out=Path(root)/'s3_suite';out.mkdir(parents=True,exist_ok=True);manifest=[]
    rubric=derive_s3_rubric(S3_SOURCE/'OBW4-041_approval_record.docx')
    for variant in ('A','B'):
        case=out/f's3_{variant.lower()}';pub=case/'public/input';priv=case/'private';pub.mkdir(parents=True,exist_ok=True);priv.mkdir(exist_ok=True)
        for name in S3_FILES: shutil.copy2(S3_SOURCE/name,pub/name)
        rng=random.Random(f'{seed}:s3:{variant}')
        entity=f'OBW4-{rng.randint(100,999)}'
        task=(f"# Environmental compliance partial approval ({variant})\n\n"
              "Review all six supplied files. The signed approval record controls over the request and correspondence. Determine the approved threshold branch and preserve rejected tolerance, actual, version, and release status.\n\n"
              "Deliver exactly these files, preserving their original names: environmental_compliance.xlsx, environmental_compliance.pptx, and environmental_compliance.docx. The three OBW4-041 memo files are read-only evidence and must not be delivered.\n\n"
              f"Append distinct Issue_Log and Change_Log entries without overwriting history. Use seeded case identifier {entity} on entries. Record each entry with case_id | business_key | period | source | decision | before | after | status. Keep native charts, tables, and slide notes editable; preserve unrelated workbook and document structure.\n")
        (case/'public/TASK.md').write_text(task)
        oracle={'authority_order':['signed approval record','request memo','correspondence extract'],**rubric,'rejected':['exception tolerance','actual for 2018','version rollover'],'issue_status':'Open','case_entity':entity,'control_period':'2026-Q4','deliverables':list(S3_FILES[:3]),'log_format':'case_id | business_key | period | source | decision | before | after | status','source_sha256':{n:sha(S3_SOURCE/n) for n in S3_FILES}}
        (priv/'oracle.json').write_text(json.dumps(oracle,ensure_ascii=False,indent=2)+'\n')
        manifest.append({'case_id':case.name,'seed':seed,'variant':variant,'source_count':6,'deliverable_count':3,'input_sha256':oracle['source_sha256']})
    (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n');return out
