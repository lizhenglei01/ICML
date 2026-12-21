import json
from pathlib import Path
from cfbench.v31_confirmatory_6x3 import ROOT, build

def test_builds_six_by_three_offline_cases(tmp_path):
    out=build(tmp_path/'suite')
    data=json.loads((out/'manifest.json').read_text())
    assert len(data['families'])==6
    assert len(data['cases'])==18
    hard=json.loads((out/'hardcode_evidence.json').read_text())
    assert len(hard)==6
    assert all(r['relative_difference']<0.01 and r['hardcode_actual']*r['lo_gold_value']>0 and r['hardcode_actual']!=r['lo_gold_value'] for r in hard)
    assert {(x['family'],x['kind']) for x in data['cases']} == {(f,k) for f in ('dbg02','fm02','fm12','dbg11','fm01','fm15') for k in ('double','crossref','hardcode')}
    for row in data['cases']:
        assert Path(row['input']).is_file()
        assert row['input_sha256']

def test_initial_gold_inverse_and_protected_for_all_cases(tmp_path):
    from openpyxl import load_workbook
    from cfbench.v31_confirmatory_6x3 import score
    out=build(tmp_path/'suite'); manifest=json.loads((out/'manifest.json').read_text())
    for n,row in enumerate(manifest['cases']):
        case=Path(row['input']).parents[2]
        gold=out/'families'/row['family']/'gold.xlsx'
        assert score(case,Path(row['input'])) in {'DOUBLE','CROSSREF','HARDCODE'}
        assert score(case,gold)=='PASS'
        meta=json.loads((case/'private/target.json').read_text())
        wb=load_workbook(gold); wb[meta['sheet']][meta['cell']]=meta['expected']; p=tmp_path/f'{n}.xlsx';wb.save(p);wb.close()
        assert score(case,p)=='PASS'
        wb=load_workbook(gold); ws=wb[meta['sheet']]; ws['A1']='protected mutation'; q=tmp_path/f'p{n}.xlsx';wb.save(q);wb.close()
        assert score(case,q)=='PROTECTED'

def test_xml_dates_and_seeded_block_schedule(tmp_path):
    from cfbench.v31_confirmatory_6x3 import FAMILIES, SOURCE, assert_zero_xml_overlap, randomized_schedule
    out=build(tmp_path/'suite'); manifest=json.loads((out/'manifest.json').read_text())
    assert len(manifest['cases'])==18
    for fam,folder,name in FAMILIES:
        source=SOURCE/folder/name
        assert_zero_xml_overlap(source,out/'families'/fam/'gold.xlsx')
        for row in [x for x in manifest['cases'] if x['family']==fam]: assert_zero_xml_overlap(source,Path(row['input']))
    slots=randomized_schedule(out)
    assert len({x['case'] for x in slots})==18
    for b in range(1,7):
        group=[x for x in slots if x['block']==b]
        assert len(group)==3 and {x['kind'] for x in group}=={'double','crossref','hardcode'}

def test_single_cell_range_and_array_formula_equivalence():
    from cfbench.v31_confirmatory_6x3 import equivalent_single_cell_formula
    assert equivalent_single_cell_formula('=SUM(D8:D8)','=SUM(D8)')
    assert equivalent_single_cell_formula('=+D8:D8','=D8')
    assert not equivalent_single_cell_formula('=SUM(D8:D9)','=SUM(D8)')
    from openpyxl.worksheet.formula import ArrayFormula
    good=ArrayFormula(ref='D8:D8',text='=SUM(D8:D8)')
    bad=ArrayFormula(ref='D8:D9',text='=SUM(D8:D9)')
    assert good.ref=='D8:D8' and not (bad.ref=='D8:D8')

def test_existing_discrete_selectors_change_branch(tmp_path):
    import subprocess,tempfile
    from openpyxl import load_workbook
    from cfbench.v31_confirmatory_6x3 import ROOT
    build(tmp_path/'suite')
    cases=[('dbg02','Ex 1 - LBO','C9','formula'),('fm01','DCF Valuation','E1','label')]
    observed=[]
    for fam,sheet,cell,mode in cases:
        src=(tmp_path/'suite'/'families'/fam/'gold.xlsx'); w=load_workbook(src,data_only=False)
        if mode=='formula': w[sheet][cell]=w[sheet][cell].value.replace('Case 3','Case 1')
        else:
            ws=w[sheet]; q1,q2=ws['Q1'].value,ws['Q2'].value; ws['Q1']=q2; ws['Q2']=q1
        changed=tmp_path/f'{fam}.xlsx';w.save(changed);w.close()
        with tempfile.TemporaryDirectory(prefix='v31-switch-',dir='/dev/shm') as td:
            t=Path(td);(t/'profile').mkdir(mode=0o700);(t/'out').mkdir(mode=0o700)
            p=subprocess.run(['timeout','120s','libreoffice',f'-env:UserInstallation=file://{t/"profile"}','--headless','--convert-to','xlsx','--outdir',str(t/'out'),str(changed.resolve())],capture_output=True,text=True)
            assert p.returncode==0
            calc=load_workbook(t/'out'/changed.name,data_only=True,read_only=True); value=calc[sheet][cell].value;calc.close()
            assert value==1, (fam,value)
            observed.append({'family':fam,'selector':f'{sheet}!{cell}','changed_branch_value':value,'lo_exit':p.returncode})
    (tmp_path/'suite'/'selector_switch_evidence.json').write_text(json.dumps(observed,indent=2)+'\n')

def test_sheet_quotes():
    from cfbench.v31_confirmatory_6x3 import unquote_simple_sheet, equivalent_single_cell_formula
    assert equivalent_single_cell_formula("='WACC'!C15", "=WACC!C15")
    assert not equivalent_single_cell_formula("='WACC'!C11", "=WACC!C15")
    for expr in ["='Cost Center'!A1", "='O''Brien'!A1", """="'WACC'!C15" """]:
        assert unquote_simple_sheet(expr) == expr

def test_fixed_direct_address():
    from cfbench.v31_confirmatory_6x3 import equivalent_single_cell_formula as eq
    assert eq("='WACC'!$C$15", "=WACC!C15")
    assert not eq("=WACC!$C$11", "=WACC!C15")
    assert not eq('="$C$15"', '="C15"')
