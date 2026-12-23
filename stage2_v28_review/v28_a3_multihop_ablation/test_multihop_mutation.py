from multihop_selectors import *
from openpyxl import Workbook
import json
from pathlib import Path
def main():
 assert set(refs('=B2-C2'))==set(refs('=B2-MIN(C2,75)'))=={'B2','C2'}
 assert bounds('=B2-MIN(C2,75)')==[('C2',75,1)]
 w=Workbook();w.active.title='Inputs'
 for i in range(2,20):w.active[f'B{i}']=i
 c=w.create_sheet('Calc');s=w.create_sheet('Summary')
 c['B2']='=Inputs!B4';c['C2']='=Inputs!B8';c['D2']='=B2-MIN(C2,75)'
 s['B2']='=Calc!D2+Inputs!B9'; t='Summary!B2'
 assert trace(w,t)==['B4','B8','B9']
 def first():
  p=select(w,t,2,True,True)[0];return p['cell'],p['to']
 assert first()==('B8',76)
 c['C2']='=Inputs!B14';assert first()==('B14',76)
 c['D2']='=B2-MIN(C2,450)';assert first()==('B14',451)
 c['D2']='=C2-MIN(B2,450)';assert first()==('B4',451)
 from run_multihop_ablation import evaluate,D
 a=json.loads((D/'suite.json').read_text())[0]
 good,bad=evaluate([dict(case=a),dict(case=a,zero=True)])
 assert not good['mismatch'] and bad['mismatch'] and bad['observed']==0
 (D/'multihop_mutation_selftest.json').write_text(json.dumps(dict(passed=True,checks=['refs','recursive','link','threshold','swap','zero'],zero_test=[good,bad]),indent=2))
 print('PASS refs, recursion, link, threshold, swap')
if __name__=='__main__':main()
