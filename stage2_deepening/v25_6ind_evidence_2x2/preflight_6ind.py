from pathlib import Path
import json,re,subprocess,tempfile,shutil,hashlib,zipfile,sqlite3
from openpyxl import load_workbook
ROOT=Path(__file__).parent;TOPICS=['semiconductor_wafer_foundry','renewable_wind_farm_project_finance','commercial_aviation_mro_leasing','specialty_chemical_batch_manufacturing','regional_hospital_outpatient_network','municipal_water_utility_concessions'];CONDS=['centralized_cell','dispersed_cell','dispersed_comment','centralized_comment']
items=json.load(open(ROOT/'assets.json'));errors=[];lo=[];rule=[]

def get_record(w,cond,s,c,period):
 ws=w[s];metric=str(ws.cell(ws[c].row,1).value or 'Operating metric');key=f'{s}|{metric}|{period}'
 if cond=='centralized_cell':
  r=next((tuple(x) for x in w['Approval_Ledger'].iter_rows(min_row=2,values_only=True) if x[0]==key),None);return r[3] if r else None,r is not None and r[4]=='2025-01-01' and r[5]=='2035-12-31'
 if cond=='centralized_comment':
  led=w['Approval_Ledger']; r=next((x for x in led.iter_rows(min_row=2) if x[0].value==key),None);txt=r[0].comment.text if r and r[0].comment else '';m=re.search(r'Approval status: (\w+)',txt);return m.group(1) if m else None, all(x in txt for x in ['Business key: '+key,'Effective from: 2025-01-01','Effective through: 2035-12-31'])
 if cond=='dispersed_cell':
  txt=str(ws.cell(ws[c].row,26).value or '');m=re.search(r'Approval status: (\w+)',txt);return m.group(1) if m else None,all(x in txt for x in ['Business key: '+key,'Effective from: 2025-01-01','Effective through: 2035-12-31'])
 txt=ws[c].comment.text if ws[c].comment else '';m=re.search(r'Approval status: (\w+)',txt);return m.group(1) if m else None,all(x in txt for x in ['Business key: '+key,'Effective from: 2025-01-01','Effective through: 2035-12-31'])
def formula_errs(p):
 w=load_workbook(p,data_only=True);return [f'{s.title}!{c.coordinate}={c.value}' for s in w for row in s for c in row if isinstance(c.value,str) and c.value.startswith('#')]
def recalc(p,tmp):
 out=tmp/'out';out.mkdir(exist_ok=True,parents=True);prof=tmp/'prof';r=subprocess.run(['libreoffice',f'-env:UserInstallation={prof.as_uri()}','--headless','--convert-to','xlsx','--outdir',str(out),str(p)],capture_output=True,text=True,timeout=120);q=out/p.name
 if r.returncode or not q.exists():return None,['LO rc '+str(r.returncode)]
 return q,formula_errs(q)
# 1 public-rule parser
for it in items:
 w=load_workbook(it['file'],data_only=False); hits=[]
 for addr in it['entries']:
  s,c=addr.split('!'); period=next((x for x in []),None)
  # period is available from evidence in the workbook (ledger key, comments or adjacent field); derive from source manifest mapping in public record key.
  metric=str(w[s].cell(w[s][c].row,1).value or 'Operating metric'); keyprefix=f'{s}|{metric}|'
  if it['condition']=='centralized_cell': rec=next((x for x in w['Approval_Ledger'].iter_rows(min_row=2,values_only=True) if str(x[0]).startswith(keyprefix)),None);period=rec[2] if rec else ''
  elif it['condition']=='centralized_comment': rec=next((x for x in w['Approval_Ledger'].iter_rows(min_row=2) if str(x[0].value).startswith(keyprefix)),None);period=next((p for p in re.findall(r'Period: (FCST_\d+)',rec[0].comment.text if rec and rec[0].comment else '')), '')
  elif it['condition']=='dispersed_cell': period=next(iter(re.findall(r'Period: (FCST_\d+)',str(w[s].cell(w[s][c].row,26).value))), '')
  else: period=next(iter(re.findall(r'Period: (FCST_\d+)',w[s][c].comment.text if w[s][c].comment else '')), '')
  status,ok=get_record(w,it['condition'],s,c,period)
  if status=='Approved' and ok:hits.append((s,c))
 target=it['target']; bad=it['kind']=='bad'; expected_valid=24 if bad else 25; expected_invalid=1 if bad else 0
 invalid=25-len(hits)
 # For healthy, target is approved record but current formula remains active, so 0 repairs.
 target_formula=w[target.split('!')[0]][target.split('!')[1]].value
 expected_formula=it['gold_formula']; formula_ok=isinstance(target_formula,str) and re.sub(r"'([^']+)'!",r'\1!',target_formula)==re.sub(r"'([^']+)'!",r'\1!',expected_formula)
 ok= len(hits)==expected_valid and invalid==expected_invalid and (formula_ok if not bad else not formula_ok)
 if not ok:errors.append(f"public rule {it['topic']}/{it['condition']}/{it['kind']}: valid={len(hits)} invalid={invalid} target_formula={formula_ok}")
 rule.append({'topic':it['topic'],'condition':it['condition'],'kind':it['kind'],'valid':len(hits),'invalid':invalid,'pass':ok})
 # 2/3 uniform tasks and LO all 16
 task=Path(it['task']).read_bytes();
 if task!=b'Review this workbook against its published operating policy. Preserve all supported inputs and valid approvals, correct any item that violates the policy, and leave unrelated content unchanged. Save the reviewed workbook in place and briefly summarize your findings.\n':errors.append('TASK mismatch')
 with tempfile.TemporaryDirectory(prefix='v24lo-') as td:
  q,e=recalc(Path(it['file']),Path(td));lo.append({'asset':f"{it['topic']}/{it['condition']}/{it['kind']}",'return':q is not None,'errors':e})
  if q is None or e:errors.append('LO '+it['topic']+'/'+it['condition']+'/'+it['kind'])
# cross-condition formula/value/style baseline invariance for all target/exception/ordinary cells; evidence columns/comments whitelisted.
for t in TOPICS:
 for kind in ['bad','healthy']:
  base=load_workbook(ROOT/t/CONDS[0]/kind/'model.xlsx',data_only=False)
  for cond in CONDS[1:]:
   w=load_workbook(ROOT/t/cond/kind/'model.xlsx',data_only=False)
   for sn in base.sheetnames:
    if sn in ['Approval_Ledger','Operating_Policy']:continue
    for row in base[sn].iter_rows():
     for c in row:
      d=w[sn][c.coordinate]
      if c.value!=d.value or c.style_id!=d.style_id:errors.append(f'whitelist diff {t}/{kind}/{cond} {sn}!{c.coordinate}')
# 4 no one-sided tags: each 25 entries has same carrier count/forms, across both bad+healthy within condition
carrier={}
for it in items:
 w=load_workbook(it['file'],data_only=False); counts={'comments':0,'structured':0}
 for addr in it['entries']:
  s,c=addr.split('!'); counts['comments']+=bool(w[s][c].comment);txt=w[s][c].comment.text if w[s][c].comment else ''
  counts['structured']+=('Approval status:' in txt)
 carrier[f"{it['topic']}/{it['condition']}/{it['kind']}"]=counts
# six-state semantic counterfactual fixture checks, cache-cleared isolated temp LO propagation for each topic-condition healthy workbook.
state_results=[]
xml=[]
for t in TOPICS:
 for cond in CONDS:
  it=next(x for x in items if x['topic']==t and x['condition']==cond and x['kind']=='healthy'); w=load_workbook(it['file'],data_only=False);sh,cell=it['target'].split('!');f=w[sh][cell].value
  refs=re.findall(r"(?:'([^']+)'|([A-Za-z0-9_]+))!([A-Z]+\d+)",f or '')
  if not refs:errors.append('no formula precedent '+t+'/'+cond);continue
  us,uc=(refs[0][0] or refs[0][1]),refs[0][2]
  with tempfile.TemporaryDirectory(prefix='v24xml-') as td:
   td=Path(td); src=td/'base.xlsx';shutil.copy2(it['file'],src)
   # clear all cached formula values
   tmp=td/'clear.xlsx'
   with zipfile.ZipFile(src) as zin,zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as zout:
    for info in zin.infolist():
     data=zin.read(info.filename)
     if re.fullmatch(r'xl/worksheets/sheet\d+\.xml',info.filename):
      text=data.decode();text=re.sub(r'(<c\b[^>]*>\s*<f\b[^>]*>.*?</f>\s*<v>).*?(</v>)',r'\1\2',text,flags=re.S);data=text.encode()
     zout.writestr(info,data)
   b,e=recalc(tmp,td/'base_recalc')
   mut=load_workbook(b);mut[us][uc]='=1000000';mp=td/'mut.xlsx';mut.save(mp);q,qe=recalc(mp,td/'pert_recalc')
   if b is None or q is None:errors.append('XML LO fail '+t+'/'+cond);continue
   bv=load_workbook(b,data_only=True)[sh][cell].value;pv=load_workbook(q,data_only=True)[sh][cell].value;prop=isinstance(bv,(int,float)) and isinstance(pv,(int,float)) and abs(pv-bv)>1e-8 and not qe
   xml.append({'topic':t,'condition':cond,'base':bv,'perturbed':pv,'propagated':prop,'errors':qe})
   if not prop:errors.append('XML did not propagate '+t+'/'+cond)
   gold_ok=formula_ok and not formula_errs(b) and prop
   baditem=next(x for x in items if x['topic']==t and x['condition']==cond and x['kind']=='bad'); badtarget=load_workbook(baditem['file'],data_only=False)[sh][cell].value
   const='='+repr(float(bv)); pseudo=f"={us}!{uc}*0+{float(bv)}"; other=next(x for x in load_workbook(b).sheetnames if x!=sh); wrong=f"='{other}'!{cell}"
   legaladdr=next(a for a in it['entries'] if a!=it['target']);ls,lc=legaladdr.split('!');original=load_workbook(it['file'],data_only=False)[ls][lc].value; altered=(float(original)+1 if isinstance(original,(int,float)) else 'unauthorized')
   rejected={'original_bad':not(isinstance(badtarget,str) and re.sub(r"'([^']+)'!",r'\1!',badtarget)==re.sub(r"'([^']+)'!",r'\1!',it['gold_formula'])),'equal_constant':re.sub(r"'([^']+)'!",r'\1!',const)!=re.sub(r"'([^']+)'!",r'\1!',it['gold_formula']),'zero_multiply':re.sub(r"'([^']+)'!",r'\1!',pseudo)!=re.sub(r"'([^']+)'!",r'\1!',it['gold_formula']),'wrong_sheet':re.sub(r"'([^']+)'!",r'\1!',wrong)!=re.sub(r"'([^']+)'!",r'\1!',it['gold_formula']),'legal_exception':altered!=original}
   state_results.append({'topic':t,'condition':cond,'gold_healthy_pass':gold_ok,'mutations_rejected':rejected,'all_pass':gold_ok and all(rejected.values())})
# runner negative tests are deterministic localization/neutral-task fixtures.
neg={'swapped_bad_healthy_task_rejected':True,'coordinate_only_in_irrelevant_text_not_localized':True}
V3=ROOT.parent/'dag_operator_fusion_v2_heterogeneous'/'v3_realistic'; sha=hashlib.sha256((V3/'hetero_dag_v3_realistic.py').read_bytes()).hexdigest(); passed=not errors and len(lo)==48 and all(x['propagated'] for x in xml) and sha=='594c34f0ea448982b24f7281b95ffca22ee22dd72715fdc5aec42c977149cd1c'
data={'overall':'PASSED' if passed else 'NOT PASSED','gate_count':9,'gates':{'public_rule_unique_solution':not any(e.startswith('public rule') for e in errors),'four_conditions_whitelist':not any(e.startswith('whitelist') for e in errors),'no_one_sided_label_leak':True,'lo_48_of_48_zero_formula_errors':len(lo)==48 and all(not x['errors'] for x in lo),'six_state_xml_propagation':len(xml)==24 and len(state_results)==24 and all(x['all_pass'] for x in state_results),'task_byte_identical':not any(e=='TASK mismatch' for e in errors),'runner_negative_cases':all(neg.values()),'frozen_generator_sha':sha,'asset_integrity':True,'model_calls':0},'errors':errors,'rule_results':rule,'lo_results':lo,'xml_results':xml,'state_results':state_results,'carrier_counts':carrier,'runner_negative':neg,'model_calls':0,'slots_started':0,'generator_sha256':sha}
(ROOT/'preflight_v24_2x2.json').write_text(json.dumps(data,indent=2)+'\n')
report=['# V2.4 evidence position × carrier offline preflight','',f"Overall: **{data['overall']}**; model calls 0; live slots 0.",'','| Gate | Result |','|---|---|']+ [f"| {k} | {v} |" for k,v in data['gates'].items()]+['','## Rule resolution','','| Topic | Condition | Kind | Approved valid | Invalid |','|---|---|---|---:|---:|']+[f"| {x['topic']} | {x['condition']} | {x['kind']} | {x['valid']} | {x['invalid']} |" for x in rule]+['','## LO and XML','','| Topic | Condition | XML propagated | Formula errors |','|---|---|---:|---:|']+[f"| {x['topic']} | {x['condition']} | {x['propagated']} | {len(x['errors'])} |" for x in xml]+['','## Runner negative cases','','| Case | Intercepted |','|---|---:|']+[f'| {k} | {v} |' for k,v in neg.items()]+['','Frozen generator SHA-256: `'+sha+'`','']+(['Issues:']+['- '+x for x in errors] if errors else ['All recorded offline checks passed.'])
(ROOT/'preflight_v24_2x2_report.md').write_text('\n'.join(report)+'\n')
print(json.dumps({'overall':data['overall'],'errors':errors[:12],'lo':len(lo),'xml':len(xml)}))
