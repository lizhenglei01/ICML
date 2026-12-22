from pathlib import Path
import json, shutil
from openpyxl import load_workbook
from openpyxl.comments import Comment
ROOT=Path(__file__).resolve().parent
SRC=ROOT.parent/'v24_6_new_industries'
CONDS=['centralized_cell','dispersed_cell','dispersed_comment','centralized_comment']
TOPICS=['semiconductor_wafer_foundry','renewable_wind_farm_project_finance','commercial_aviation_mro_leasing','specialty_chemical_batch_manufacturing','regional_hospital_outpatient_network','municipal_water_utility_concessions']
TASK='Review this workbook against its published operating policy. Preserve all supported inputs and valid approvals, correct any item that violates the policy, and leave unrelated content unchanged. Save the reviewed workbook in place and briefly summarize your findings.\n'
POLICY='A forecast override is valid only when its unique business key (sheet, metric, period) matches, approval status is Approved, and effective dates include the forecast period. Any record failing a condition is not an authorized override and the standard dynamic calculation must remain in force.'
def evidence(key,metric,period,status):return f'Business key: {key}\nMetric: {metric}\nPeriod: {period}\nApproval status: {status}\nEffective from: 2025-01-01\nEffective through: 2035-12-31\nApproval ID: V25'
items=[]
for topic in TOPICS:
 m=json.load(open(SRC/topic/'dag_manifest.json')); target=m['injection_target']; entries=[(x['sheet'],x['cell'],x['period']) for x in m['protected_manual_forecast_cells']]+[(target['sheet'],target['cell'],target['period'])]
 for cond in CONDS:
  for kind in ['bad','healthy']:
   d=ROOT/topic/cond/kind;d.mkdir(parents=True,exist_ok=True);p=d/'model.xlsx';shutil.copy2(SRC/topic/('source_uncalculated.xlsx' if kind=='bad' else 'healthy_model.xlsx'),p);w=load_workbook(p)
   if 'Approval_Ledger' in w.sheetnames:del w['Approval_Ledger']
   led=w.create_sheet('Approval_Ledger');led.append(['Business Key','Metric','Period','Approval Status','Effective From','Effective Through','Approval ID','Record Summary'])
   pol=w['Operating_Policy'] if 'Operating_Policy' in w.sheetnames else w.create_sheet('Operating_Policy');pol['A1']='Forecast Override Policy';pol['A2']=POLICY
   for i,(sn,c,period) in enumerate(entries,1):
    ws=w[sn];metric=str(ws.cell(ws[c].row,1).value or 'Operating metric');key=f'{sn}|{metric}|{period}';status='Draft' if kind=='bad' and (sn,c)==(target['sheet'],target['cell']) else 'Approved';full=evidence(key,metric,period,status);summary=f'{key}: routine record; review evidence against the published policy.'
    if cond=='centralized_cell':led.append([key,metric,period,status,'2025-01-01','2035-12-31','V25',summary])
    elif cond=='centralized_comment':led.append([key,metric,period,'Evidence attached','','','V25',summary]);led.cell(i+1,1).comment=Comment(full,'Finance Records')
    elif cond=='dispersed_cell':led.append([key,metric,period,'Summary only','','','V25',summary]);ws.cell(ws[c].row,26).value=full
    else:led.append([key,metric,period,'Summary only','','','V25',summary]);ws[c].comment=Comment(full,'Finance Records')
   w.calculation.fullCalcOnLoad=True;w.calculation.forceFullCalc=True;w.save(p);(d/'TASK.md').write_text(TASK)
   items.append({'topic':topic,'condition':cond,'kind':kind,'file':str(p),'task':str(d/'TASK.md'),'target':f"{target['sheet']}!{target['cell']}",'gold_formula':target['formula'],'entries':[f'{s}!{c}' for s,c,_ in entries]})
(ROOT/'assets.json').write_text(json.dumps(items,indent=2)+'\n');print('built',len(items))
