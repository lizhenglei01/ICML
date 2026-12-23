"""Deterministic generator for 48 shortcut-resistant dynamic workbooks."""
from pathlib import Path
from openpyxl import Workbook
from openpyxl.comments import Comment
import json, random, hashlib
ROOT=Path(__file__).resolve().parent
TOPICS=['semiconductor','renewable_energy','aviation_mro','specialty_chemicals','regional_healthcare','water_utility']
CARRIERS=['centralized_cell','dispersed_cell','centralized_comment','dispersed_comment']
STATES=['bad','healthy']; SEED=270123

def build():
 out=ROOT/'workbooks'; out.mkdir(exist_ok=True)
 for p in out.glob('*.xlsx'): p.unlink()
 rng=random.Random(SEED); gt=[]
 for ti,topic in enumerate(TOPICS):
  for carrier in CARRIERS:
   for state in STATES:
    bid=f'{ti}-{CARRIERS.index(carrier)}-{STATES.index(state)}'; rr=random.Random(f'{SEED}:{bid}')
    order=list(range(25)); rr.shuffle(order); target=order[0]
    sheet_order=[f'Ops_{i}' for i in range(1,6)]; rr.shuffle(sheet_order)
    # Every file has 12 formula decisions, 13 approved/exception constants; bad target is one of constants.
    formula_ids=set(rr.sample([i for i in range(25) if i!=target],12))
    wb=Workbook(); wb.remove(wb.active); loc={}
    for sn in sheet_order:
     ws=wb.create_sheet(sn); ws.append(['Business key','Units','Unit price','Variable cost','Tax rate','Gross','Net metric','Decision'])
    # stable shuffled candidate allocation and formula-driven business chains
    slots=[(sheet_order[i%5],3+i//5) for i in range(25)]
    rr.shuffle(slots)
    for i,(sn,row) in enumerate(slots):
     ws=wb[sn]; key=f'{topic}|metric-{i+1:02d}|FY27'; units=80+rr.randrange(900); price=12+rr.randrange(90); cost=3+rr.randrange(40); tax=0.05+rr.randrange(20)/100
     ws.cell(row,1,key); ws.cell(row,2,units); ws.cell(row,3,price); ws.cell(row,4,cost); ws.cell(row,5,tax)
     ws.cell(row,6,f'=B{row}*(C{row}-D{row})'); ws.cell(row,7,f'=F{row}*(1-E{row})')
     if i in formula_ids: ws.cell(row,8,f'=G{row}')
     else: ws.cell(row,8,round(units*(price-cost)*(1-tax),2))
     ws.cell(row,8).number_format='0.00;[Red]-0.00'
     
     loc[i]=(sn,row,key)
    summary=wb.create_sheet('Summary'); summary['A1']='FY27 operating metric'; summary['A2']='Cross-sheet dynamic total'
    refs=','.join(f"'{sn}'!H{row}" for sn,row,_ in loc.values())
    # SUM across explicit cross-sheet decision refs; component formulas also remain live.
    summary['B2']='=SUM('+refs+')'
    ledger=wb.create_sheet('ApprovalLedger'); ledger.append(['Business key','Status','Approval note'])
    records=list(range(25)); rr.shuffle(records)
    for i in records:
     key=loc[i][2]; status='Draft' if state=='bad' and i==target else 'Approved'
     if carrier.endswith('comment'):
      ledger.append([key,'PENDING_REVIEW','Evidence stored on candidate cell'])
      sn,row,_=loc[i]; wb[sn].cell(row,8).comment=Comment(f'Business key: {key}; Approval status: {status:<8}','Audit')
     else:
      ledger.append([key,status,'Approval status stored in ledger cell'])
    # randomize physical sheet order, preserving names and hidden-free discoverability
    wb.properties.creator=''; wb.properties.lastModifiedBy=''; wb.properties.title=''; wb.properties.subject=''; wb.properties.description=''; wb.properties.keywords=''; wb.properties.category=''
    name='blind_'+hashlib.sha256(bid.encode()).hexdigest()[:14]+'.xlsx'; path=out/name; wb.save(path)
    sn,row,key=loc[target]
    gt.append({'file':str(path.relative_to(ROOT)),'industry':topic,'carrier':carrier,'state':state,'target_sheet':sn,'target_cell':f'H{row}','target_key':key,'target_index':target,'expected':'BAD' if state=='bad' else 'HEALTHY','formula_candidates':len(formula_ids),'candidate_count':25})
 (ROOT/'private_gt.json').write_text(json.dumps(gt,indent=2)+'\n')
 return gt
if __name__=='__main__': print('built',len(build()))
