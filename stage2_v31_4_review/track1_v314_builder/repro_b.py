"""Run the original builder's series code on synthetic rows, no Excel files needed."""
import sys,json
from pathlib import Path
root=Path(sys.argv[1] if len(sys.argv)>1 else "stage2_v31_2_review").resolve()
sys.path.insert(0,str(root/'taskB_v31_2_builder'))
from openpyxl import Workbook
from series_audit import audit,violations,exact_equal,close
for f in (exact_equal,close):
    for b in (True,False):
        for n in (int(b),float(b)):
            assert not f(b,n) and not f(n,b)
w=Workbook();s=w.active;s.title='S'
s.append(['Year',1,2,3,4,5,6,7])
s.append(['x 2','=B1*2','=C1*2','=D1*2','=E1*2','=F1*2','=G1*2','=H1*2'])
s.append(['x 3','=B1*3','=C1*3','=D1*3','=E1*3','=F1*3','=G1*3','=H1*3'])
s['E2']='=D1*2'
values={'S!'+c.coordinate:s.cell(1,c.column).value*c.row for row in list(s.rows)[1:] for c in row[1:]}
values['S!E2']=6
expected_runs=[['S!'+i+str(r) for i in 'BCDEFGH'] for r in (2,3)]
x=audit(w,values)
report={'checked_bool_pairs':16,'fixture':'row 2 is twice row 1, row 3 is triple row 1. E2 wrongly uses D1. U additionally freezes E3.','series_discovered':x['series'],'H_builder':x['h_preexisting_violations'],'H_labels_and_whole_row':violations(w,expected_runs)}
s['E3']='=12'
report['U_builder']=violations(w,x['series'])
report['U_labels_and_whole_row']=violations(w,expected_runs)
print(json.dumps(report,indent=2))
