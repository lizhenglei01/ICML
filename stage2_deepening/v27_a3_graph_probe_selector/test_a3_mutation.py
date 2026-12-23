from pathlib import Path
import json, tempfile
from openpyxl import Workbook, load_workbook
from graph_probe_selector import graph_probe_selector
from run_a3_ablation import evaluate_probe, run

ROOT=Path(__file__).resolve().parent

def workbook(path, formula):
    w=Workbook(); s=w.active; s.title='Forecast'; s['B2']=160; s['C2']=60; s['D2']=formula; w.save(path); w.close()

def main():
    report=run()
    results={}
    with tempfile.TemporaryDirectory(prefix='a3_mutation_') as td:
        root=Path(td); p=root/'mutation.xlsx'
        workbook(p,'=MIN(B2,220)-C2')
        probes=graph_probe_selector(p,'Forecast','D2',['B2','C2'],2)
        assert any(v>350 for item in probes for c,v in item['changes'].items() if c=='B2') is False
        w=load_workbook(p); w['Forecast']['D2']='=MIN(B2,350)-C2'; w.save(p); w.close()
        changed=graph_probe_selector(p,'Forecast','D2',['B2','C2'],2)
        crossed=[v for item in changed for c,v in item['changes'].items() if c=='B2' and v>350]
        assert crossed, changed
        results['threshold_mutation']={'old_threshold':220,'new_threshold':350,'selected_inputs':changed,'crossed_350':True}
        workbook(p,'=B2-C2')
        good=evaluate_probe(p,{'B2':170,'C2':60},root,0)
        w=load_workbook(p); w['Forecast']['D2']='=0'; w.save(p); w.close()
        bad=evaluate_probe(p,{'B2':170,'C2':60},root,1)
        assert not good['detected'] and bad['detected'],(good,bad)
        results['formula_mutation']={'correct_verdict':'PASS','mutated_verdict':'FAIL','pass_to_fail':True}
        # Workbook filenames are irrelevant: selector accepts only workbook content and target coordinates.
        workbook(root/'alpha.xlsx','=B2-C2')
        a=graph_probe_selector(root/'alpha.xlsx','Forecast','D2',['B2','C2'],3)
        for i in range(100):
            renamed=root/f'random_name_{i:03d}.xlsx'; workbook(renamed,'=B2-C2')
            b=graph_probe_selector(renamed,'Forecast','D2',['B2','C2'],3)
            assert a==b, (i,a,b)
        results['rename_invariance']={'random_rename_trials':100,'decision_invariant':True,'selector_signals_equal':True}
    (ROOT/'a3_mutation_selftest.json').write_text(json.dumps({'passed':True,'checks':results},indent=2),encoding='utf8')
    print('A3 mutation self-test: PASS')

if __name__=='__main__': main()
