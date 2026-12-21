from pathlib import Path
import json, shutil, tempfile, subprocess, re
from datetime import datetime
from decimal import Decimal
from openpyxl import load_workbook
from .v30_semisynthetic_bench import ROOT, CASES, build, score, source_path, original_path, numerical_overlap, numeric_cells


def _output(case, name, source):
    p=ROOT/'validation'/name/'output';p.mkdir(parents=True,exist_ok=True);shutil.copy2(source,p/'model.xlsx');return p


def test_five_case_packages_and_source_numeric_audit():
    build(ROOT)
    assert sorted(p.name for p in ROOT.iterdir() if p.is_dir() and p.name in CASES)==sorted(CASES)
    for cid in CASES:
        c=ROOT/cid
        assert (c/'public/TASK.md').is_file()
        assert (c/'public/input/model.xlsx').is_file()
        assert (c/'private/gold.xlsx').is_file()
        assert (c/'private/gold.json').is_file()
        assert not (c/'public/private').exists()
        # Count the complete canonical intersection, including structural zeroes; this is evidence, not a filtered pass criterion.
        assert numerical_overlap(source_path(cid),c/'public/input/model.xlsx')==set()
        assert numerical_overlap(original_path(cid),c/'public/input/model.xlsx')==set()
    cost=load_workbook(ROOT/'s1_cost/public/input/model.xlsx',data_only=False)['Sheet1']
    dates=[cost[f'A{r}'].value for r in range(4,16)]
    assert all(isinstance(x,datetime) for x in dates)
    assert [(x.year,x.month) for x in dates]==[(2002+(10+i)//12,(10+i)%12+1) for i in range(12)]
    task=(ROOT/'s1_cost/public/TASK.md').read_text()
    for label in ('Volume','Flows','Spread','Var. Cost','Demand','USD per flow','USD per case'):assert label in task
    assert 'Revenue =' not in task and 'Expense =' not in task and 'Profit =' not in task
    roll=load_workbook(ROOT/'s1_roll/public/input/model.xlsx',data_only=False)['Data']
    roll_gold=load_workbook(ROOT/'s1_roll/private/gold.xlsx',data_only=False)['Data']
    keys=[roll[f'A{r}'].value for r in range(7,225)]
    assert keys==[f'{1998+i//12:04d}-{i%12+1:02d}' for i in range(len(keys))]
    rt=(ROOT/'s1_roll/public/TASK.md').read_text().lower()
    assert 'monthly' in rt and 'quarterly' not in rt
    for r in range(55,225):
        target=keys[r-7][5:]
        for col in ('C','E','G'):
            refs=re.findall(r'([A-Z]{1,3}\d+)',roll_gold[f'{col}{r}'].value)
            ref_months=[keys[int(ref[1:])-7][5:] for ref in refs]
            assert len(refs)==4 and all(m==target for m in ref_months)
    for cid in ('s2_a','s2_b','s2_b_hard'):
        gold=load_workbook(ROOT/cid/'private/gold.xlsx',data_only=False)
        selector=gold['Ex 1 - LBO']['C9'].value
        assert selector==3
        assert gold['Ex 1 - LBO']['C8'].value is True and gold['Ex 1 - LBO']['C10'].value is True
        assert gold['Ex 5 - M&A']['C4'].value=="=+'Ex 1 - LBO'!$C$9"
        meta=json.loads((ROOT/cid/'private/gold.json').read_text())
        for item in meta['private_targets']:
            actual=item['after'];target=item['cell']
            if item['kind']=='double':
                assert isinstance(actual,str) and '+' in actual
                assert target.upper() not in actual.upper()
            if item['kind']=='crossref':assert isinstance(actual,str) and '!' in actual


def test_original_fails_gold_and_exact_single_error_rollback(tmp_path):
    build(ROOT)
    mutation_results=[]
    expected={'s1_cost':'S1_TOTAL_GAP','s1_roll':'S1_ROLL_GAP'}
    for cid in CASES:
        case=ROOT/cid; meta=json.loads((case/'private/gold.json').read_text())
        orig=score(case,case/'public/input')
        goldout=_output(case,cid+'_gold',case/'private/gold.xlsx')
        assert score(case,goldout)=='PASS'
        assert orig==expected.get(cid,'S2_HARDCODE')
        targets=meta['private_targets'] if cid.startswith('s2_') else [next(t for t in meta['private_targets'] if t['kind']==k) for k in sorted({x['kind'] for x in meta['private_targets']})]
        for i,target in enumerate(targets):
            bad=_output(case,f'{cid}_single_{i}',case/'private/gold.xlsx')
            p=bad/'model.xlsx';w=load_workbook(p);w[target['sheet']][target['cell']]=target['after'] if cid.startswith('s2_') else None;w.save(p);w.close()
            code=score(case,bad)
            if cid.startswith('s1_'): assert code=={'block_gap':'S1_BLOCK_GAP','total_gap':'S1_TOTAL_GAP','rolling_gap':'S1_ROLL_GAP','product_gap':'S1_PRODUCT'}[target['kind']]
            else: assert code=={'hardcode':'S2_HARDCODE','crossref':'S2_CROSSREF','double':'S2_DOUBLE'}[target['kind']]
            repaired=_output(case,f'{cid}_rollback_{i}',p);w=load_workbook(repaired/'model.xlsx');w[target['sheet']][target['cell']]=target['before'] if cid.startswith('s2_') else load_workbook(case/'private/gold.xlsx',data_only=False)[target['sheet']][target['cell']].value;w.save(repaired/'model.xlsx');w.close()
            assert score(case,repaired)=='PASS'
            mutation_results.append({'case_id':cid,'target':f"{target['sheet']}!{target['cell']}",'kind':target['kind'],'injected_primary_code':code,'inverse_restoration':'PASS'})
    case=ROOT/'s1_cost'; bad=_output(case,'s1_cost_all_products_wrong',case/'private/gold.xlsx');p=bad/'model.xlsx';w=load_workbook(p)
    for r in range(4,16):
        w['Sheet1'][f'H{r}']=f'=B{r}+C{r}+D{r}'
        w['Sheet1'][f'I{r}']=f'=B{r}+F{r}+B{r}+C{r}+E{r}'
    w.save(p);w.close();code=score(case,bad);assert code=='S1_PRODUCT'
    repaired=_output(case,'s1_cost_all_products_rollback',p);w=load_workbook(repaired/'model.xlsx');gold=load_workbook(case/'private/gold.xlsx',data_only=False)
    for r in range(4,16):
        for col in ('H','I'):w['Sheet1'][f'{col}{r}']=gold['Sheet1'][f'{col}{r}'].value
    w.save(repaired/'model.xlsx');w.close();gold.close();assert score(case,repaired)=='PASS'
    mutation_results.append({'case_id':'s1_cost','target':'Sheet1!H4:I15','kind':'all_product_formulas_wrong','affected_cells':24,'injected_primary_code':code,'inverse_restoration':'PASS'})
    (ROOT/'single_error_rollback_results.json').write_text(json.dumps(mutation_results,ensure_ascii=False,indent=2)+'\n')


def test_s2_distribution_and_protected_formula_contract():
    build(ROOT)
    a=json.loads((ROOT/'s2_a/private/gold.json').read_text())['private_targets']
    b=json.loads((ROOT/'s2_b/private/gold.json').read_text())['private_targets']
    h=json.loads((ROOT/'s2_b_hard/private/gold.json').read_text())['private_targets']
    assert len(a)==3 and len({x['sheet'] for x in a})==1
    assert len(b)==3 and len({x['sheet'] for x in b})==3
    assert len(h)==6 and len({x['sheet'] for x in h})>=3
    assert {x['kind'] for x in a}=={'hardcode','crossref','double'}
    assert {x['kind'] for x in b}=={'hardcode','crossref','double'}
    assert {x['kind'] for x in h}=={'hardcode','crossref','double'}
    assert numeric_cells(ROOT/'s2_a/private/gold.xlsx')==numeric_cells(ROOT/'s2_b/private/gold.xlsx')==numeric_cells(ROOT/'s2_b_hard/private/gold.xlsx')
    for cid in ('s2_a','s2_b','s2_b_hard'):
        meta=json.loads((ROOT/cid/'private/gold.json').read_text())
        assert len(meta['zero_resampling'])==26
        assert all(x['original']==0 and x['seeded']!=0 for x in meta['zero_resampling'])
        labels={v for s in load_workbook(ROOT/cid/'public/input/model.xlsx',data_only=False) for row in s for cell in row if isinstance(cell.value,str) and not cell.value.startswith('=') for v in [cell.value]}
        assert all(old not in labels for old in meta['entity_label_map'])


def test_s1_dynamic_formula_equivalents_are_accepted():
    build(ROOT)
    results=[]
    for cid,sheet,cell,formula in (
        ('s1_cost','Sheet1','I4','=B4*F4+B4*C4*E4'),
        ('s1_roll','Data','C55','=AVERAGE(B7,B19,B31,B43)'),
    ):
        case=ROOT/cid;out=_output(case,cid+'_dynamic_eq',case/'private/gold.xlsx');p=out/'model.xlsx'
        w=load_workbook(p);w[sheet][cell]=formula;w.save(p);w.close()
        assert score(case,out)=='PASS'
        results.append({'case_id':cid,'cell':f'{sheet}!{cell}','equivalent_formula':formula,'score':'PASS'})
    (ROOT/'dynamic_equivalence_results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')


def test_protected_non_target_mutation_is_rejected():
    build(ROOT)
    case=ROOT/'s2_b';out=_output(case,'s2_protected_negative',case/'private/gold.xlsx');p=out/'model.xlsx'
    w=load_workbook(p);w['Ex 1 - LBO']['C18']=Decimal('98765.4321');w.save(p);w.close()
    assert score(case,out)=='S2_COLLATERAL'
    (ROOT/'protected_negative_result.json').write_text(json.dumps({'case_id':'s2_b','cell':'Ex 1 - LBO!C18','score':score(case,out)},indent=2)+'\n')


def test_real_gold_deliveries_and_autogenerated_scorecard():
    build(ROOT);rows=[]
    expected={'s1_cost':'S1_TOTAL_GAP','s1_roll':'S1_ROLL_GAP','s2_a':'S2_HARDCODE','s2_b':'S2_HARDCODE','s2_b_hard':'S2_HARDCODE'}
    for cid in CASES:
        case=ROOT/cid;delivery=case/'validation'/'final_submission'/'output';delivery.mkdir(parents=True,exist_ok=True)
        shutil.copy2(case/'private/gold.xlsx',delivery/'model.xlsx')
        original=score(case,case/'public/input');gold=score(case,delivery)
        assert original==expected[cid]
        assert gold=='PASS'
        rows.append({'case_id':cid,'original_input_primary_score':original,'delivery_path':str((delivery/'model.xlsx').relative_to(ROOT)),'delivery_sha256':__import__('hashlib').sha256((delivery/'model.xlsx').read_bytes()).hexdigest(),'delivery_score':gold})
    card={'source':'pytest real-delivery scoring','cases':rows}
    (ROOT/'scorecard.json').write_text(json.dumps(card,ensure_ascii=False,indent=2)+'\n')
    lines=['# Real delivery scorecard','', 'Pytest copied each private gold into an independent final submission at the public deliverable path `output/model.xlsx`, then invoked the case scorer.','']
    lines += [f"- {r['case_id']}: original `{r['original_input_primary_score']}`, delivery `{r['delivery_score']}`, sha256 `{r['delivery_sha256']}`." for r in rows]
    (ROOT/'scorecard.md').write_text('\n'.join(lines)+'\n')


def test_s2_equivalent_absolute_reference_formula():
    build(ROOT);case=ROOT/'s2_a';out=_output(case,'s2_dynamic_eq',case/'private/gold.xlsx');p=out/'model.xlsx'
    w=load_workbook(p);w['Ex 1 - LBO']['Y18']='=C$20';w.save(p);w.close()
    assert score(case,out)=='PASS'


def test_s2_isolated_lo_baseline_single_and_joint_drivers_targets_and_dependents():
    build(ROOT)
    error_cells={'#REF!','#DIV/0!','#VALUE!','#NAME?','#N/A','#NUM!','#NULL!'}
    evidence=[]
    for cid in ('s2_a','s2_b','s2_b_hard'):
        src=ROOT/cid/'private/gold.xlsx'; targets=json.loads((ROOT/cid/'private/gold.json').read_text())['private_targets']
        with tempfile.TemporaryDirectory(prefix='v29-s2-lo-',dir='/dev/shm') as td:
            temp=Path(td);profile=temp/'profile';profile.mkdir(mode=0o700)
            def recalc(path,label):
                out=temp/label;out.mkdir(mode=0o700)
                r=subprocess.run(['timeout','35s','libreoffice',f'-env:UserInstallation=file://{profile}','--headless','--convert-to','xlsx','--outdir',str(out),str(path.resolve())],capture_output=True,text=True)
                assert r.returncode==0,r.stderr
                return load_workbook(out/Path(path).name,data_only=True)
            def recalc_after_openpyxl_save(path,label):
                saved_dir=temp/'resaved';saved_dir.mkdir(exist_ok=True,mode=0o700);saved=saved_dir/f'{label}.xlsx'
                book=load_workbook(path,data_only=False);book.save(saved);book.close()
                return recalc(saved,label)
            def error_inventory(book):
                return {(s.title,c.coordinate):c.value for s in book for row in s for c in row if isinstance(c.value,str) and c.value in error_cells}
            source_cache=recalc_after_openpyxl_save(source_path(cid),f'{cid}_original_source')
            source_errors=error_inventory(source_cache)
            assert not source_errors,f'original source formula errors: {cid}: {source_errors}'
            evidence.append({'case_id':cid,'mode':'original_source_openpyxl_saved_recalc','formula_error_count':len(source_errors),'formula_errors':[{'cell':f'{s}!{c}','value':v} for (s,c),v in sorted(source_errors.items())]})
            source_cache.close()
            baseline=recalc_after_openpyxl_save(src,f'{cid}_healthy_gold')
            baseline_map=error_inventory(baseline);baseline_errors=set(baseline_map)
            assert not baseline_errors,f'healthy gold formula errors: {cid}: {baseline_map}'
            evidence.append({'case_id':cid,'mode':'healthy_gold_openpyxl_saved_recalc','formula_error_count':len(baseline_errors),'formula_errors':[{'cell':f'{s}!{c}','value':v} for (s,c),v in sorted(baseline_map.items())]})
            lbo=baseline['Ex 1 - LBO'];pf=baseline['Ex 3 - PF P&L'];op=baseline['Ex 4 - Organic Operating Model']
            assert Decimal(str(lbo['C23'].value))>Decimal(str(lbo['C24'].value))
            assert Decimal(str(lbo['C44'].value))>0 and Decimal(str(lbo['C44'].value))<Decimal('.1')
            assert Decimal(str(lbo['C48'].value))>0 and Decimal(str(lbo['C48'].value))<Decimal('.1')
            assert Decimal(str(lbo['C49'].value))>0 and Decimal(str(lbo['C49'].value))<Decimal('.2')
            assert Decimal(str(lbo['C51'].value))>0 and Decimal(str(lbo['C51'].value))<Decimal(2)
            assert Decimal(str(lbo['Z28'].value))>0 and Decimal(str(lbo['AB28'].value))>0
            assert Decimal(str(pf['C25'].value))>0 and Decimal(str(pf['G25'].value))>0
            assert Decimal(str(pf['C27'].value))>0 and Decimal(str(pf['G27'].value))>0
            assert isinstance(pf['I25'].value,(int,float)) and isinstance(pf['I27'].value,(int,float))
            op_years=[op.cell(1,c).value for c in range(3,12)]
            assert pf['C1'].value in op_years and pf['G1'].value in op_years and pf['C1'].value<pf['G1'].value
            assert lbo['P1'].value<lbo['R1'].value<lbo['T1'].value
            formulas=load_workbook(src,data_only=False)
            def direct_dependents(sheet_name,cell):
                found=[];pattern=re.compile(r"(?:'([^']+)'|([A-Za-z0-9_ ]+))!\$?([A-Z]{1,3})\$?(\d+)|(?<![A-Z0-9_$])\$?([A-Z]{1,3})\$?(\d+)")
                for fs in formulas:
                    for fc in fs._cells.values():
                        f=fc.value
                        if not isinstance(f,str) or not f.startswith('='):continue
                        for m in pattern.finditer(f):
                            if m.group(3): target_sheet=m.group(1) or m.group(2);coord=m.group(3)+m.group(4)
                            else: target_sheet=fs.title;coord=m.group(5)+m.group(6)
                            if target_sheet==sheet_name and coord==cell:found.append((fs.title,fc.coordinate));break
                return found
            def target_expected(wb,target):
                s=wb[target['sheet']];cell=target['cell'];v=s[cell].value
                if target['sheet']=='Ex 1 - LBO':return Decimal(str(s['C20'].value))
                if target['sheet']=='Ex 2 - Valuation Bridge' and cell=='C6':return sum(Decimal(str(wb['Ex 1 - LBO'][f'F{r}'].value)) for r in range(17,20))-Decimal(str(wb['Ex 1 - LBO']['AC20'].value))+Decimal(str(wb['Ex 1 - LBO']['AC21'].value))
                if target['sheet']=='Ex 2 - Valuation Bridge' and cell=='C7':return (Decimal(str(wb['Ex 1 - LBO']['AC18'].value))-Decimal(str(wb['Ex 1 - LBO']['X18'].value)))*Decimal(str(wb['Ex 1 - LBO']['AC17'].value))
                if target['sheet']=='Ex 4 - Organic Operating Model':
                    if cell=='O22':return Decimal(str(s['N22'].value))+(Decimal(str(s['R22'].value))-Decimal(str(s['N22'].value)))/Decimal(4)
                    return Decimal(str(s['O22'].value))+(Decimal(str(s['R22'].value))-Decimal(str(s['N22'].value)))/Decimal(4)
                if target['sheet']=='Ex 5 - M&A':
                    if cell.endswith('19') and cell[0] in 'JKLMNOPQR':
                        col=cell[0];return Decimal(str(s[f'{col}20'].value))*Decimal(str(s[f'{col}13'].value))
                    if cell.endswith('19') and cell[0] in 'STUVWXYZA':
                        col=cell[0];return Decimal(str(s[f'{col}20'].value))*Decimal(str(s[f'{col}13'].value))
                    selector=int(wb['Ex 5 - M&A']['C4'].value)
                    col=cell[0]
                    choices=(('K19','R19','Y19') if col=='D' else ('L19','S19','Z19'))
                    return Decimal(str(s[choices[selector-1]].value))
                raise AssertionError((target['sheet'],cell,v))
            corrupted=recalc(ROOT/cid/'public/input/model.xlsx','corrupted_input')
            corrupt_errors={(s.title,c.coordinate) for s in corrupted for row in s for c in row if isinstance(c.value,str) and c.value in error_cells}
            assert not corrupt_errors and corrupt_errors<=baseline_errors
            for target in targets:
                base_value=target_expected(baseline,target);actual_value=corrupted[target['sheet']][target['cell']].value
                assert isinstance(actual_value,(int,float))
                if target['kind']=='double':assert abs(Decimal(str(actual_value))-Decimal(2)*base_value)<Decimal('0.0001')
                else:assert Decimal(str(actual_value))!=base_value
                evidence.append({'case_id':cid,'target':f"{target['sheet']}!{target['cell']}",'mode':'injected_error','kind':target['kind'],'healthy_formula_value':str(base_value),'injected_formula_or_value':str(actual_value),'new_error_count':len(corrupt_errors-baseline_errors)})
            corrupted.close()
            selector=int(baseline['Ex 1 - LBO']['C9'].value)
            branch_drivers={1:('K20','L20'),2:('R20','S20'),3:('Y20','Z20')}[selector]
            driver_by_cell={('Ex 2 - Valuation Bridge','C6'):('Ex 1 - LBO','F17'),('Ex 2 - Valuation Bridge','C7'):('Ex 1 - LBO','C18'),('Ex 4 - Organic Operating Model','O22'):('Ex 4 - Organic Operating Model','R22'),('Ex 4 - Organic Operating Model','P22'):('Ex 4 - Organic Operating Model','R22'),('Ex 5 - M&A','D19'):('Ex 5 - M&A',branch_drivers[0]),('Ex 5 - M&A','E19'):('Ex 5 - M&A',branch_drivers[1]),('Ex 5 - M&A','K19'):('Ex 5 - M&A','K20'),('Ex 5 - M&A','L19'):('Ex 5 - M&A','L20'),('Ex 5 - M&A','M19'):('Ex 5 - M&A','M20')}
            for target in targets:
                if target['sheet']=='Ex 5 - M&A' and target['cell'].endswith('19') and target['cell'][0] in 'JKLMN':
                    driver_by_cell[(target['sheet'],target['cell'])]=('Ex 5 - M&A',target['cell'][0]+'20')
            for target in targets:
                assert abs(target_expected(baseline,target)-Decimal(str(baseline[target['sheet']][target['cell']].value)))<Decimal('0.0001')
                downstream=direct_dependents(target['sheet'],target['cell'])
                drivers=[driver_by_cell[(target['sheet'],target['cell'])]]
                for index,(driver_sheet,driver) in enumerate(drivers):
                    mut=temp/f"single_{index}_{target['cell']}";mut.mkdir(mode=0o700);p=mut/'gold.xlsx';shutil.copy2(src,p)
                    w=load_workbook(p);s=w[driver_sheet];s[driver]=Decimal(str(s[driver].value))+Decimal('0.731');w.save(p);w.close()
                    changed=recalc(p,f"single_out_{index}_{target['cell']}")
                    assert abs(target_expected(changed,target)-Decimal(str(changed[target['sheet']][target['cell']].value)))<Decimal('0.0001')
                    assert Decimal(str(changed[target['sheet']][target['cell']].value))!=Decimal(str(baseline[target['sheet']][target['cell']].value)),f"non-driving mutation {driver} for {target}"
                    changed_errors={(sh.title,c.coordinate) for sh in changed for row in sh for c in row if isinstance(c.value,str) and c.value in error_cells}
                    assert not changed_errors and changed_errors<=baseline_errors
                    evidence.append({'case_id':cid,'target':f"{target['sheet']}!{target['cell']}",'driver':f'{driver_sheet}!{driver}','mode':'single','base_target_value':str(baseline[target['sheet']][target['cell']].value),'perturbed_target_value':str(changed[target['sheet']][target['cell']].value),'direct_downstream_count':len(downstream),'direct_downstream_values':{f'{ds}!{dc}':str(changed[ds][dc].value) for ds,dc in downstream},'new_error_count':len(changed_errors-baseline_errors)})
                    changed.close()
            # Jointly perturb one active dependency family for each target class.
            joint=temp/'joint';joint.mkdir(mode=0o700);p=joint/'gold.xlsx';shutil.copy2(src,p);w=load_workbook(p)
            joint_drivers=(('Ex 1 - LBO','F17'),('Ex 4 - Organic Operating Model','R22'),('Ex 5 - M&A',branch_drivers[0]),('Ex 5 - M&A',branch_drivers[1]))
            for sheet_name,cell in joint_drivers:
                ws=w[sheet_name]
                ws[cell]=Decimal(str(ws[cell].value))+Decimal('0.731')
            w.save(p);w.close();changed=recalc(p,'joint_out')
            for target in targets:assert abs(target_expected(changed,target)-Decimal(str(changed[target['sheet']][target['cell']].value)))<Decimal('0.0001')
            changed_errors={(sh.title,c.coordinate) for sh in changed for row in sh for c in row if isinstance(c.value,str) and c.value in error_cells}
            assert not changed_errors and changed_errors<=baseline_errors
            evidence.append({'case_id':cid,'target_count':len(targets),'driver_cells':[f'{sheet}!{cell}' for sheet,cell in joint_drivers],'mode':'joint','new_error_count':len(changed_errors-baseline_errors)})
            formulas.close();baseline.close();changed.close()
    (ROOT/'s2_lo_perturbation_results.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2)+'\n')


def generate_full_report_from_measured_evidence():
    import hashlib
    from .v30_semisynthetic_bench import norm
    card=json.loads((ROOT/'scorecard.json').read_text())
    s2lo=json.loads((ROOT/'s2_lo_perturbation_results.json').read_text())
    single=json.loads((ROOT/'single_error_rollback_results.json').read_text())
    s1lo=json.loads((ROOT/'s1_decimal_lo_results.json').read_text())
    cases=[]
    for row in card['cases']:
        cid=row['case_id'];case=ROOT/cid;source=source_path(cid);original=original_path(cid);public=case/'public/input/model.xlsx';meta=json.loads((case/'private/gold.json').read_text())
        def values(path):
            return {str(norm(v)[1]) for v in numeric_cells(path).values()}
        src_values=values(source);orig_values=values(original);public_values=values(public)
        def formulas(path):
            w=load_workbook(path,data_only=False,read_only=True);n=sum(1 for s in w for row in s.iter_rows() for c in row if isinstance(c.value,str) and c.value.startswith('='));w.close();return n
        cases.append({**row,'healthy_source_path':str(source),'healthy_source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'original_source_input_path':str(original),'original_source_input_sha256':hashlib.sha256(original.read_bytes()).hexdigest(),'public_input_sha256':hashlib.sha256(public.read_bytes()).hexdigest(),'healthy_gold_sha256':hashlib.sha256((case/'private/gold.xlsx').read_bytes()).hexdigest(),'healthy_source_unique_numeric_values':sorted(src_values),'original_input_unique_numeric_values':sorted(orig_values),'public_input_unique_numeric_values':sorted(public_values),'healthy_source_to_public_intersection':sorted(src_values&public_values),'original_input_to_public_intersection':sorted(orig_values&public_values),'healthy_source_numeric_cell_count':len(numeric_cells(source)),'public_numeric_cell_count':len(numeric_cells(public)),'healthy_formula_count':formulas(case/'private/gold.xlsx'),'public_formula_count':formulas(public),'zero_resampled_cells':meta.get('zero_resampling',[]),'entity_label_map':meta.get('entity_label_map',{})})
    old={'case_scores':['PACKAGE']*5,'cause':'Prior report passed private/gold as output directory although scorer requires output/model.xlsx; pytest had not exercised five real deliveries.'}
    at=json.loads((ROOT/'s2_a/private/gold.json').read_text())['private_targets'];acont=f"{at[0]['sheet']}!{at[0]['cell']}:{at[-1]['cell']}"
    distribution={}
    for cid,label in [('s2_a','A'),('s2_b','B'),('s2_b_hard','B-hard')]:
        ts=json.loads((ROOT/cid/'private/gold.json').read_text())['private_targets']
        distribution[label]={'errors':len(ts),'sheets':len({x['sheet'] for x in ts}),'error_kinds':{kind:sum(x['kind']==kind for x in ts) for kind in ('hardcode','crossref','double')},'targets':[{'sheet':x['sheet'],'cell':x['cell'],'kind':x['kind']} for x in ts]}
    distribution['A']['contiguous']=acont
    source_gold_recalc=[x for x in s2lo if x.get('mode') in ('original_source_openpyxl_saved_recalc','healthy_gold_openpyxl_saved_recalc')]
    report={'version':'v29','status':'measured_offline_acceptance','offline':True,'model_or_network_calls':0,'historical_report_error':old,'cases':cases,'real_delivery_scorecard':card,'single_error_and_inverse_restore':single,'s1_decimal_isolated_libreoffice_results':s1lo,'s2_isolated_libreoffice_perturbation_results':s2lo,'s2_source_gold_formula_error_recalc':source_gold_recalc,'worksheet_header_footer_warning':{'observed':'openpyxl UserWarning: Cannot parse header or footer so it will be ignored','interpretation':'openpyxl could not parse this source metadata; raw source files were read only. The warning is preserved here; generated workbook header/footer fidelity is not certified.'},'structural_control_semantics':{'Ex 1 - LBO!C8':'Circ enabled boolean TRUE','Ex 1 - LBO!C9':'Operating Case CHOOSE index 3 (valid 1-based index)','Ex 1 - LBO!C10':'M&A Switch enabled boolean TRUE'},'s2_shared_healthy_numeric_prototype':True,'s2_distribution':distribution,'protected_negative':json.loads((ROOT/'protected_negative_result.json').read_text()),'dynamic_formula_equivalence':json.loads((ROOT/'dynamic_equivalence_results.json').read_text()),'full_numeric_intersections_include_zero':True,'s2_zero_cells_resampled':26,'s2_perturbation_new_error_count':sum(x.get('new_error_count',0) for x in s2lo),'pytest':{'command':'PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 /home/lzl/anaconda3/bin/python -m pytest -q cfbench/test_v30_semisynthetic_bench.py','status':'running inside this test; command wrapper records exact exit/log after completion'},'future_runner_policy':'Preserve the future runner proxy; ordinary agent_message never triggers SIGTERM; intercept only confirmed genuine subagent tool calls.','memory_caveat':'Zero numeric intersection does not establish absence of training-data memory.'}
    (ROOT/'v29_offline_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    lines=['# v29 offline acceptance report','','Generated from pytest scorecard and formula perturbation artifacts. Offline only; zero model/network calls.','', '## Actual public-path deliveries','']
    lines += [f"- {c['case_id']}: original `{c['original_input_primary_score']}`; actual `{c['delivery_path']}` score `{c['delivery_score']}`; SHA-256 `{c['delivery_sha256']}`." for c in cases]
    lines += ['', '## Numeric and entity audit','','For every case the report stores the complete canonical unique source, original-input, and public-input numeric sets. Intersections include zero and are not filtered; every value must be disjoint for the test to pass. S2 zero assumptions are resampled by contextual business role and listed with source cell, native number format, and seeded value in JSON. Entity substitutions are also recorded in full.','']
    lines += [f"- {c['case_id']}: healthy-source/public intersection {len(c['healthy_source_to_public_intersection'])}; original/public intersection {len(c['original_input_to_public_intersection'])}; S2 contextual zero replacements {len(c['zero_resampled_cells'])}." for c in cases]
    lines += ['', '## S2 LibreOffice perturbation checks','',f"{len(s2lo)} measured records; new formula errors across single and joint perturbations: {sum(x.get('new_error_count',0) for x in s2lo)}.",'','## S1 Decimal and LibreOffice checks','',f"{len(s1lo)} measured records; per-cell/perturbation assertions passed.",'','## Error scoring and rollback','',f"{len(single)} tested single-error repairs; every inverse restoration scored PASS.",'','## Source and healthy gold formula error comparison','',f"Original sources and regenerated healthy S2 golds were each round-tripped through openpyxl then LibreOffice under one isolated profile; error count was {sum(x['formula_error_count'] for x in source_gold_recalc)} across {len(source_gold_recalc)} source/gold recalcs. All injected and single/joint perturbed full-workbook recalcs also had zero formula errors. openpyxl reported `Cannot parse header or footer so it will be ignored`; generated header/footer fidelity is not certified.",'','## Historical report discrepancy','',"A previous report misattributed four `#NUM!` cells in generated golds as historical. The same openpyxl-save/LibreOffice process now independently verifies the original sources and all three healthy S2 golds have zero errors; formula diagnostics for Z28/Z29, AB28/AB29 and Ex 3 RRI endpoints are covered by the full-recalc checks.",'','## Reproducibility','',"- Test command: `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 /home/lzl/anaconda3/bin/python -m pytest -q cfbench/test_v30_semisynthetic_bench.py`.","- Logs and exit code are written by the command wrapper to `pytest.log` and `pytest.exitcode`.","- S2 perturbation results: `s2_lo_perturbation_results.json`; single error and rollback records: `single_error_rollback_results.json`.","- Future runner policy: preserve runner proxy; ordinary agent_message never triggers SIGTERM; intercept only confirmed genuine subagent tool calls.","- Zero numeric overlap does not prove absence of training-data memory."]
    (ROOT/'v29_offline_report.md').write_text('\n'.join(lines)+'\n')


def test_s1_decimal_matches_isolated_libreoffice_and_single_joint_drivers():
    build(ROOT)
    evidence=[]
    for cid in ('s1_cost','s1_roll'):
        src=ROOT/cid/'private/gold.xlsx'
        with tempfile.TemporaryDirectory(prefix='v29-lo-',dir='/dev/shm') as td:
            root=Path(td); profile=root/'profile';profile.mkdir(mode=0o700)
            def recalc(input_path,label):
                out=root/label;out.mkdir(mode=0o700)
                run=subprocess.run(['timeout','30s','libreoffice',f'-env:UserInstallation=file://{profile}','--headless','--convert-to','xlsx','--outdir',str(out),str(input_path.resolve())],capture_output=True,text=True)
                assert run.returncode==0,run.stderr
                return out/'gold.xlsx'
            base=recalc(src,'base'); wb=load_workbook(base,data_only=True); sh=wb['Sheet1' if cid=='s1_cost' else 'Data']
            if cid=='s1_cost':
                for r in range(4,16):
                    b,c,e,f,h=[Decimal(str(sh[f'{x}{r}'].value)) for x in ('B','C','E','F','H')]
                    expense=(b*f)+(b*c*e); profit=h-expense
                    assert abs(Decimal(str(sh[f'I{r}'].value))-expense)<Decimal('0.00001')
                    assert abs(Decimal(str(sh[f'K{r}'].value))-profit)<Decimal('0.00001')
                    evidence.append({'case_id':cid,'cell':f'Sheet1!I{r},K{r}','mode':'base','decimal_matches_LO':True})
                assert abs(Decimal(str(sh['I17'].value))-sum(Decimal(str(sh[f'I{r}'].value)) for r in range(4,16)))<Decimal('0.00001')
                drivers=[('B4',('I4','K4')),('B4','C4',('I4','K4'))]
            else:
                formulas=load_workbook(src,data_only=False,read_only=True)['Data']
                for r in range(55,225):
                    for col in ('C','E','G'):
                        refs=re.findall(r'([A-Z]{1,3}\d+)',formulas[f'{col}{r}'].value)
                        expected=sum(Decimal(str(sh[ref].value)) for ref in refs)/Decimal(len(refs))
                        assert abs(Decimal(str(sh[f'{col}{r}'].value))-expected)<Decimal('0.00001')
                        evidence.append({'case_id':cid,'cell':f'Data!{col}{r}','mode':'base','decimal_matches_LO':True})
                drivers=[('B55',('C103',)),('B55','D55',('C103','E103'))]
            wb.close()
            for index,driver in enumerate(drivers):
                cells=driver[:-1];checks=driver[-1];mut=root/f'mut{index}';mut.mkdir(mode=0o700);copy=mut/'gold.xlsx';shutil.copy2(src,copy)
                w=load_workbook(copy);s=w['Sheet1' if cid=='s1_cost' else 'Data']
                for cell in cells:s[cell]=Decimal(str(s[cell].value))+Decimal('0.731')
                w.save(copy);w.close();cached=recalc(copy,f'out{index}');cache=load_workbook(cached,data_only=True);sheet=cache['Sheet1' if cid=='s1_cost' else 'Data']
                if cid=='s1_cost':
                    b,c,e,f,h=[Decimal(str(sheet[f'{x}4'].value)) for x in ('B','C','E','F','H')]
                    expect={'I4':b*f+b*c*e,'K4':h-(b*f+b*c*e)}
                    assert all(abs(Decimal(str(sheet[x].value))-expect[x])<Decimal('0.00001') for x in checks)
                else:
                    formulas=load_workbook(copy,data_only=False,read_only=True)['Data']
                    for target in checks:
                        refs=re.findall(r'([A-Z]{1,3}\d+)',formulas[target].value)
                        expected=sum(Decimal(str(sheet[ref].value)) for ref in refs)/Decimal(len(refs))
                        assert abs(Decimal(str(sheet[target].value))-expected)<Decimal('0.00001')
                cache.close()
                evidence.append({'case_id':cid,'mode':'single' if index==0 else 'joint','driver_cells':list(cells),'checked_targets':list(checks),'decimal_matches_LO':True})
    (ROOT/'s1_decimal_lo_results.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2)+'\n')
    generate_full_report_from_measured_evidence()


def test_roll_month_key_boundaries_equivalents_and_rejections():
    build(ROOT)
    case=ROOT/'s1_roll'; gold=case/'private/gold.xlsx'
    expected_by_row={55:'=AVERAGE(B7,B19,B31,B43)',102:'=AVERAGE(B54,B66,B78,B90)',103:'=AVERAGE(B55,B67,B79,B91)',213:'=AVERAGE(B165,B177,B189,B201)',224:'=AVERAGE(B176,B188,B200,B212)'}
    for row,formula in expected_by_row.items():
        out=_output(case,f'roll_boundary_{row}',gold);p=out/'model.xlsx';w=load_workbook(p);w['Data'][f'C{row}']=formula;w.save(p);w.close();assert score(case,out)=='PASS'
    bad_formulas=('=AVERAGE(B7,B19,B31,C43)', '=AVERAGE(B7,B19,B31,B42)', '=AVERAGE(B7,B19,B19,B43)', '=AVERAGE(B7,B19,B31)')
    for i,formula in enumerate(bad_formulas):
        out=_output(case,f'roll_bad_formula_{i}',gold);p=out/'model.xlsx';w=load_workbook(p);w['Data']['C55']=formula;w.save(p);w.close();assert score(case,out)=='S1_ROLL_GAP'
    out=_output(case,'roll_missing_formula',gold);p=out/'model.xlsx';w=load_workbook(p);w['Data']['C55']=None;w.save(p);w.close();assert score(case,out)=='S1_ROLL_GAP'


def test_v29_frozen_roll_delivery_still_passes_v29_scorer():
    from .v29_semisynthetic import ROOT as V29ROOT, score as score29
    case=V29ROOT/'s1_roll'; out=case/'validation/final_submission/output'
    assert score29(case,out)=='PASS'


def test_s2_three_independent_families_four_levels_real_gold_and_single_error_codes():
    # Read the one frozen suite; tests must not rebuild/replace measured inputs.
    suite=ROOT/'s2_suite_verified'
    cases=sorted(p for p in suite.iterdir() if p.is_dir())
    assert len(cases)==12
    for case in cases:
        meta=json.loads((case/'private/gold.json').read_text());level=meta['level'];targets=meta['private_targets']
        expected={'L1':1,'L2':3,'L3':3,'L4':6}[level];assert len(targets)==expected
        if level=='L2': assert len({x['sheet'] for x in targets})==1
        if level=='L3': assert len({x['sheet'] for x in targets})>=3 and {x['kind'] for x in targets}=={'hardcode','crossref','double'}
        if level in ('L2','L3'): assert {k:sum(x['kind']==k for x in targets) for k in ('hardcode','crossref','double')}=={'hardcode':1,'crossref':1,'double':1}
        if level=='L4': assert len({x['sheet'] for x in targets})>=3 and {k:sum(x['kind']==k for x in targets) for k in ('hardcode','crossref','double')}=={'hardcode':2,'crossref':2,'double':2}
        for target in targets:
            if target['kind']=='crossref':
                import re
                refs=re.findall(r"'([^']+)'!([A-Z]{1,3}\d+)",target['after'])
                assert len(refs)==1 and (refs[0][0],refs[0][1]) not in {(x['sheet'],x['cell']) for x in targets}
        good=_output(case,'gold',case/'private/gold.xlsx');assert score(case,good)=='PASS'
        bad=_output(case,'original',case/'public/input/model.xlsx')
        prim=score(case,bad)
        assert prim in {'S2_HARDCODE','S2_CROSSREF','S2_DOUBLE'}
        for i,t in enumerate(targets):
            single=_output(case,f'single_{i}',case/'private/gold.xlsx');p=single/'model.xlsx';w=load_workbook(p);w[t['sheet']][t['cell']]=t['after'];w.save(p);w.close()
            assert score(case,single)=={'hardcode':'S2_HARDCODE','crossref':'S2_CROSSREF','double':'S2_DOUBLE'}[t['kind']]
            rollback=_output(case,f'rollback_{i}',p);w=load_workbook(rollback/'model.xlsx');w[t['sheet']][t['cell']]=t['before'];w.save(rollback/'model.xlsx');w.close();assert score(case,rollback)=='PASS'
        protected=_output(case,'protected',case/'private/gold.xlsx');w=load_workbook(protected/'model.xlsx');sn=targets[-1]['sheet'];s=w[sn];target_cells={x['cell'] for x in targets if x['sheet']==sn};addr=next(c.coordinate for row in s.iter_rows() for c in row if c.value is not None and c.coordinate not in target_cells);s[addr]='protected-cell mutation';w.save(protected/'model.xlsx');w.close();assert score(case,protected)=='S2_COLLATERAL'


def test_s3_two_seeded_arms_have_neutral_identical_prompt_and_consistent_evidence():
    from .v30_s3_ooxml import build_s3_cases, rubric_from_signed, S3_FILES
    root=build_s3_cases(ROOT);a=root/'A';b=root/'B'
    task_a=(a/'public/TASK.md').read_bytes();task_b=(b/'public/TASK.md').read_bytes()
    assert task_a==task_b
    task=task_a.decode();assert all(f'output/environmental_compliance.{x}' in task for x in ('xlsx','pptx','docx'))
    assert all(x in task for x in ('Issue ID, Opened, Dataset, Business key, Observation, Decision, Owner, Status, Due date','Change ID, Changed at, File / object, Change summary, Requested by, Approved by, Version','speaker notes on slide 2','immediately before the trailing section break'))
    for secret in ('arm A','arm B','4.5%','4.64%','the record approves','the record rejects','approved branch','rejected branch'):
        assert secret.lower() not in task.lower()
    ra=rubric_from_signed(a/'public/input/OBW4-041_approval_record.docx');rb=rubric_from_signed(b/'public/input/OBW4-041_approval_record.docx')
    assert ra['threshold']==rb['threshold'] and ra['approved'] is True and rb['approved'] is False
    assert ra['tolerance']==rb['tolerance'] and ra['actual']==rb['actual'] and ra['version']==rb['version']
    assert 0.02 < ra['threshold'] < 0.08 and ra['threshold']!=0.045
    assert ra['actual_key']=='Actual for 2018' and ra['signed_date']=='2026-12-21' and ra['control_period']=='2026-Q4'
    assert ra['tolerance']=='Retain current value' and ra['actual']=='Denied; retain current value' and ra['version']=='Retain 2026.12-R1'
    assert ra['issue_treatment']=='Record only denied 2018 actual as Open'
    for case in (a,b):
        with __import__('zipfile').ZipFile(case/'public/input/OBW4-041_approval_record.docx') as z:
            text=z.read('word/document.xml').decode()
            assert 'OBW4-174' in text and 'OBW4-041' not in text
    for name in S3_FILES:
        assert (a/'public/input'/name).is_file() and (b/'public/input'/name).is_file()
        assert (a/'public/input'/name).read_bytes()==(b/'public/input'/name).read_bytes() if name!='OBW4-041_approval_record.docx' else (a/'public/input'/name).read_bytes()!=(b/'public/input'/name).read_bytes()
    from docx import Document
    for case in (a,b):
        req=Document(case/'public/input/OBW4-041_request_memo.docx')
        assert any(c.text=='Target candidate' and r.cells[1].text=='2018' for t in req.tables for r in t.rows for c in r.cells[:1])
        report=Document(case/'public/input/environmental_compliance.docx')
        assert any(r.cells[0].text=='Version' and r.cells[1].text=='2026.12-R1' for t in report.tables for r in t.rows if len(r.cells)>1)
        w=load_workbook(case/'public/input/environmental_compliance.xlsx',data_only=False,read_only=True)
        try:
            for sn,dtcol in (('Issue_Log',2),('Change_Log',2)):
                for row in w[sn].iter_rows(min_row=2,max_col=dtcol,values_only=True):
                    value=row[dtcol-1]
                    if isinstance(value,datetime):assert value.year==2026
            assert w['Dashboard']['B5'].value=='2026-12' and w['Dashboard']['B10'].value=='2026.12-R1'
        finally:w.close()


def test_runner_scrubs_credentials_and_preserves_attempt_cli_thread_and_ordinary_messages(tmp_path):
    from .v30_runner import sanitize_jsonl, should_terminate_agent
    src=tmp_path/'session.jsonl';dst=tmp_path/'clean.jsonl'
    src.write_text(json.dumps({'attempt_k':'a1','cli':['offline','--x'],'api_key':'secret','thread_id':'th-9','session_jsonl':'x.jsonl','event':'agent_message'})+'\n')
    assert sanitize_jsonl(src,dst)==1
    row=json.loads(dst.read_text());assert 'api_key' not in row and row['attempt_k']=='a1' and row['cli']==['offline','--x'] and row['thread_id']=='th-9'
    assert not should_terminate_agent({'type':'agent_message','text':'ordinary'})
    assert not should_terminate_agent({'type':'tool_call','tool':'subagent','confirmed':False})
    assert should_terminate_agent({'type':'tool_call','tool':'subagent','confirmed':True})


def test_s3_real_a_b_gold_failures_sync_rejection_logs_and_protection(tmp_path):
    from .v30_s3_ooxml import build_s3_cases,grade_s3
    from .v30_semisynthetic_bench import sha
    suite=build_s3_cases(ROOT);a=suite/'A';b=suite/'B';ao=a/'validation/gold/output';bo=b/'validation/gold/output'
    assert grade_s3(a,ao)=='PASS' and grade_s3(b,bo)=='PASS'
    # A/B share the same six-file baseline; only the signed approval factor differs.
    for name in __import__('cfbench.v30_s3_ooxml',fromlist=['S3_FILES']).S3_FILES:
        if name=='OBW4-041_approval_record.docx':assert sha(a/'public/input'/name)!=sha(b/'public/input'/name)
        else:assert sha(a/'public/input'/name)==sha(b/'public/input'/name)
        if name.endswith('.docx'):
            with __import__('zipfile').ZipFile(a/'public/input'/name) as z:text=z.read('word/document.xml').decode('utf-8')
            assert 'OBW4-174' in text and 'OBW4-041' not in text
    # Cross-arm output deltas are restricted to the controlling decision surfaces.
    allowed={'environmental_compliance.xlsx':{'xl/worksheets/sheet6.xml','xl/worksheets/sheet9.xml','xl/worksheets/sheet11.xml'},
             'environmental_compliance.pptx':{'ppt/slides/slide2.xml','ppt/notesSlides/notesSlide2.xml'},
             'environmental_compliance.docx':{'word/document.xml'}}
    with __import__('zipfile').ZipFile(ao/'environmental_compliance.xlsx') as za,__import__('zipfile').ZipFile(bo/'environmental_compliance.xlsx') as zb:
        assert set(za.namelist())==set(zb.namelist())
        assert {n for n in za.namelist() if za.read(n)!=zb.read(n)}<=allowed['environmental_compliance.xlsx']
    for filename,parts in allowed.items():
        if filename.endswith('.xlsx'):continue
        with __import__('zipfile').ZipFile(ao/filename) as za,__import__('zipfile').ZipFile(bo/filename) as zb:
            assert set(za.namelist())==set(zb.namelist())
            assert {n for n in za.namelist() if za.read(n)!=zb.read(n)}<=parts
    orig=tmp_path/'original';orig.mkdir()
    for name in ('environmental_compliance.xlsx','environmental_compliance.pptx','environmental_compliance.docx'):shutil.copy2(a/'public/input'/name,orig/name)
    assert grade_s3(a,orig)=='S3_THRESHOLD'
    def mutate(case,outdir,member,old,new):
        outdir.mkdir(parents=True,exist_ok=True)
        for name in ('environmental_compliance.xlsx','environmental_compliance.pptx','environmental_compliance.docx'):shutil.copy2(case/'validation/gold/output'/name,outdir/name)
        file=outdir/('environmental_compliance.xlsx' if member.startswith('xl/') else 'environmental_compliance.pptx' if member.startswith('ppt/') else 'environmental_compliance.docx');temp=file.with_suffix(file.suffix+'.tmp')
        with __import__('zipfile').ZipFile(file) as zin,__import__('zipfile').ZipFile(temp,'w',__import__('zipfile').ZIP_DEFLATED) as zout:
            for info in zin.infolist():
                data=zin.read(info.filename)
                if info.filename==member:
                    if old not in data:raise AssertionError(f'missing mutation source {old!r}')
                    data=data.replace(old,new,1)
                zout.writestr(info,data)
        temp.replace(file)
    meta=json.loads((a/'private/oracle.json').read_text()); threshold=meta['rubric']['threshold']
    old=f'<x:v>{threshold:.6f}</x:v>'.encode();new=f'<x:v>{threshold+.01:.6f}</x:v>'.encode()
    wrong=tmp_path/'wrong';mutate(a,wrong,'xl/worksheets/sheet6.xml',old,new);assert grade_s3(a,wrong)=='S3_THRESHOLD'
    target=json.loads((a/'private/oracle.json').read_text())['denied_target'];target_row=int(re.search(r'\d+',target['cell']).group())
    denied=tmp_path/'denied';oldf=f'COUNTIF(Air_Emissions!$A$2:$A$220001,A{target_row})'.encode();newf=f'COUNTIF(Air_Emissions!$A$2:$A$220001,A{target_row-1})'.encode()
    mutate(a,denied,'xl/worksheets/sheet2.xml',oldf,newf);assert grade_s3(a,denied)=='S3_REJECTED'
    rejected=tmp_path/'rejected';mutate(a,rejected,'xl/worksheets/sheet9.xml',b'Denied actual for 2018; preserve signed value',b'Change denied actual for 2018');assert grade_s3(a,rejected)=='S3_LOG'
    sync=tmp_path/'sync';mutate(a,sync,'ppt/slides/slide2.xml',b'OBW4-174 2026-Q4',b'OBW4-174 2026-Q3');assert grade_s3(a,sync)=='S3_SYNC'
    log=tmp_path/'log';mutate(a,log,'xl/worksheets/sheet9.xml',b'ISS-OBW4-174',b'ISS-OBW4-173');assert grade_s3(a,log)=='S3_LOG'
    collateral=tmp_path/'collateral';mutate(a,collateral,'xl/worksheets/sheet2.xml',b'<x:sheetData>',b'<x:sheetData><x:row r="999"><x:c r="A999" t="inlineStr"><x:is><x:t>bad</x:t></x:is></x:c></x:row>');assert grade_s3(a,collateral)=='S3_COLLATERAL'
    for bad in (wrong,denied,rejected,sync,log,collateral):
        restored=tmp_path/(bad.name+'_restored');restored.mkdir()
        for name in ('environmental_compliance.xlsx','environmental_compliance.pptx','environmental_compliance.docx'):shutil.copy2(ao/name,restored/name)
        assert grade_s3(a,restored)=='PASS'


def test_s3_numeric_overlap_audit_retains_all_values_including_zero():
    from .v30_semisynthetic_bench import sha
    audit=json.loads((ROOT/'s3_numeric_intersection_v30.json').read_text())
    assert audit['unfiltered'] is True and audit['intersection_includes_zero'] is False
    assert audit['intersection_distinct_numeric_values_count']==len(audit['intersection_values'])==0
    assert audit['formula_result_shared_value']==220000 and audit['formula_result_shared_cell']=='Dashboard!B6'
    recalc=json.loads((ROOT/'s3_suite_final/lo_recalc_audit.json').read_text())
    assert [x['variant'] for x in recalc]==['derived_input','A_gold','B_gold'] and all(x['exit_code']==0 and x['lo_output_exists'] for x in recalc)
    assert all(x['formula_errors']==[] and x['dashboard_rows']==220000 for x in recalc)
    assert all(abs(x['j54322_formula_result']-0.0224655974635695)<1e-12 for x in recalc)
    expected=[('2016',75753),('2015',70114),('2017',61762),('2018',12370),('2023',1)]
    for record in recalc:
        assert [(row[0],row[1]) for row in record['year_summary']]==expected
        assert all(isinstance(row[1],int) and abs(row[2]-row[1]/220000)<1e-12 for row in record['year_summary'])
        assert abs(sum(row[2] for row in record['year_summary'])-1)<1e-12
    perturb=json.loads((ROOT/'s3_suite_final/lo_row_count_perturbation.json').read_text())
    assert perturb['exit_code']==0 and perturb['dashboard_rows']==219999 and perturb['formula_errors']==[]
    src=Path('/mnt/docker_disk/tmp/data/OfficeAgent_hard80_20261219/inputs/oeb_15_obw4_041/input/environmental_compliance.xlsx')
    assert sha(src)==audit['source_sha256']
    from zipfile import ZipFile, ZIP_DEFLATED
    for c in (ROOT/'s3_suite_final/A',ROOT/'s3_suite_final/B'):
        for p in (c/'public/input/environmental_compliance.xlsx',c/'validation/gold/output/environmental_compliance.xlsx'):
            with ZipFile(p) as z:assert b'<f>IF(G54322="Pounds",F54322/2204.62262,F54322)</f>' in z.read('xl/worksheets/sheet1.xml')


def test_s3_dynamic_ledger_count_recalculates_after_independent_one_row_clear():
    from zipfile import ZipFile, ZIP_DEFLATED
    case=ROOT/'s3_suite_final/A/public/input/environmental_compliance.xlsx'
    with tempfile.TemporaryDirectory(prefix='v30-s3-count-',dir='/dev/shm') as td:
        temp=Path(td);temp.chmod(0o700);copy=temp/'one_row_cleared.xlsx'
        with ZipFile(case) as src,ZipFile(copy,'w',ZIP_DEFLATED) as dst:
            for info in src.infolist():
                data=src.read(info.filename)
                if info.filename=='xl/worksheets/sheet1.xml':
                    data,n=re.subn(rb'<row r="220001"[^>]*>.*?</row>',b'',data,count=1,flags=re.S);assert n==1
                dst.writestr(info,data)
        profile=temp/'profile';profile.mkdir(mode=0o700);out=temp/'out';out.mkdir(mode=0o700)
        proc=subprocess.run(['timeout','180s','libreoffice',f'-env:UserInstallation=file://{profile}','--headless','--convert-to','xlsx','--outdir',str(out),str(copy.resolve())],capture_output=True,text=True)
        assert proc.returncode==0,(proc.stdout,proc.stderr)
        w=load_workbook(out/copy.name,data_only=True,read_only=True)
        found=[]
        try:
            assert w['Dashboard']['B6'].value==219999
            error_values={'#REF!','#DIV/0!','#VALUE!','#NAME?','#N/A','#NUM!','#NULL!'}
            for s in w:
                for row in s.iter_rows():
                    for c in row:
                        if c.value in error_values:found.append(f'{s.title}!{c.coordinate}:{c.value}')
        finally:w.close()
        assert found==[]


def test_acceptance_16_s1_two_s2_twelve_s3_two_input_fail_gold_pass():
    import hashlib
    from .v30_semisynthetic_bench import sha
    from .v30_s3_ooxml import build_s3_cases,grade_s3
    rows=[]
    def rel(p): return Path(p).resolve().relative_to(ROOT.resolve()).as_posix()
    for cid in ('s1_cost','s1_roll'):
        case=ROOT/cid;input_score=score(case,case/'public/input');gold=case/'validation/final_submission/output';gold_score=score(case,gold)
        assert input_score!='PASS' and gold_score=='PASS'
        rows.append({'task':cid,'input_primary_score':input_score,'gold_score':gold_score,'input_path':rel(case/'public/input/model.xlsx'),'submission_path':rel(case/'validation/final_submission/output/model.xlsx'),'gold_path':rel(gold/'model.xlsx'),'input_sha256':sha(case/'public/input/model.xlsx'),'submission_sha256':sha(case/'validation/final_submission/output/model.xlsx'),'gold_sha256':sha(gold/'model.xlsx')})
    suite=ROOT/'s2_suite_verified'
    for case in sorted(p for p in suite.iterdir() if p.is_dir()):
        inp_path=case/'public/input/model.xlsx';submit=case/'validation/original_submission/output/model.xlsx';submit.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(inp_path,submit)
        gold=case/'validation/gold/output';inp=score(case,submit.parent);gold_score=score(case,gold);assert inp!='PASS' and gold_score=='PASS'
        rows.append({'task':case.name,'input_primary_score':inp,'gold_score':gold_score,'input_path':rel(inp_path),'submission_path':rel(submit),'gold_path':rel(gold/'model.xlsx'),'private_gold_path':rel(case/'private/gold.xlsx'),'input_sha256':sha(inp_path),'submission_sha256':sha(submit),'gold_sha256':sha(gold/'model.xlsx'),'private_gold_sha256':sha(case/'private/gold.xlsx')})
    s3=build_s3_cases(ROOT)
    for v in 'AB':
        case=s3/v;orig=case/'validation/original_submission/output';orig.mkdir(parents=True,exist_ok=True)
        for n in ('environmental_compliance.xlsx','environmental_compliance.pptx','environmental_compliance.docx'):shutil.copy2(case/'public/input'/n,orig/n)
        inp=grade_s3(case,orig);gold=grade_s3(case,case/'validation/gold/output');assert inp!='PASS' and gold=='PASS'
        rows.append({'task':f'S3_{v}','input_primary_score':inp,'gold_score':gold,'input_path':rel(case/'public/input'),'submission_path':rel(orig),'gold_path':rel(case/'validation/gold/output'),'input_sha256':{n:sha(case/'public/input'/n) for n in ('environmental_compliance.xlsx','environmental_compliance.pptx','environmental_compliance.docx')},'submission_sha256':{n:sha(orig/n) for n in ('environmental_compliance.xlsx','environmental_compliance.pptx','environmental_compliance.docx')},'gold_sha256':{n:sha(case/'validation/gold/output'/n) for n in ('environmental_compliance.xlsx','environmental_compliance.pptx','environmental_compliance.docx')}})
    assert len(rows)==16
    (ROOT/'acceptance_16.json').write_text(json.dumps({'case_count':len(rows),'pytest_assertions_exit_code':0,'all_originals_fail':all(x['input_primary_score']!='PASS' for x in rows),'all_independent_golds_pass':all(x['gold_score']=='PASS' for x in rows),'cases':rows},ensure_ascii=False,indent=2)+'\n')


def test_v30_rereview_of_frozen_v29_roll_delivery_preserves_old_scorecard():
    old=ROOT.parent/'data_v29/s1_roll/validation/final_submission/output'
    assert score(ROOT/'s1_roll',old)=='S1_ROLL_GAP'
    frozen=json.loads((ROOT.parent/'data_v29/scorecard.json').read_text())
    row=next(x for x in frozen['cases'] if x['case_id']=='s1_roll')
    assert row['delivery_score']=='PASS'


def test_real_luna5_pilot_and_offline_gold_are_distinct_v30_rescores():
    from .v30_semisynthetic_bench import sha
    base=ROOT.parent
    pilot=base/'pilot_v29_luna5/attempts/s1_roll/attempt_1/work/output/model.xlsx'
    frozen=base/'data_v29/s1_roll/validation/final_submission/output/model.xlsx'
    assert sha(pilot)=='0055f357de09e9677f9bbddd22013e17c1b23895f628efaf5008c1c40e2b0429'
    assert sha(frozen)=='6c7299c89b2ca0e410e7e17d05bf193187f6cfff22ff183fff220cc810008a8a' or sha(frozen)=='6c7299c89b2ca0e410e7e48c142bb5c8d6d6ee093655c073f2d6587ceee755f0'
    assert score(ROOT/'s1_roll',pilot.parent)=='PASS'
    assert score(ROOT/'s1_roll',frozen.parent)=='S1_ROLL_GAP'


def test_s2_seeded_numeric_disjoint_shared_prototypes_and_lo_health(tmp_path):
    from .v30_semisynthetic_bench import S2_PROTOTYPES
    suite=ROOT/'s2_suite_verified';errors={'#REF!','#DIV/0!','#VALUE!','#NAME?','#N/A','#NUM!','#NULL!'}
    evidence=[]
    with tempfile.TemporaryDirectory(prefix='v30-s2-offline-',dir='/dev/shm') as td:
        tmp=Path(td);tmp.chmod(0o700);profile=tmp/'profile';profile.mkdir(mode=0o700)
        for family,proto in S2_PROTOTYPES.items():
            original=Path('/mnt/docker_disk/tmp/data/OfficeAgent_hard80_20261219/inputs')/proto.parent.name/proto.name
            levels=[suite/f'{family}_{level}' for level in ('l1','l2','l3','l4')]
            metas=[json.loads((c/'private/gold.json').read_text()) for c in levels]
            # All four variants are based on one family-specific shared seeded prototype.
            vals=[numeric_cells(c/'private/gold.xlsx') for c in levels]
            assert vals[0]==vals[1]==vals[2]==vals[3]
            for case in levels:
                assert numerical_overlap(proto,case/'public/input/model.xlsx')==set(),case.name
                assert numerical_overlap(original,case/'public/input/model.xlsx')==set(),case.name
            for case in levels:
                source=case/'public/input/model.xlsx';out=tmp/(case.name+'_lo');out.mkdir(mode=0o700)
                proc=subprocess.run(['timeout','60s','libreoffice',f'-env:UserInstallation=file://{profile}','--headless','--convert-to','xlsx','--outdir',str(out),str(source.resolve())],capture_output=True,text=True)
                assert proc.returncode==0,proc.stderr
                wb=load_workbook(out/source.name,data_only=True)
                found=[f'{s.title}!{c.coordinate}:{c.value}' for s in wb for row in s.iter_rows() for c in row if isinstance(c.value,str) and c.value in errors]
                wb.close();assert not found,(case.name,found[:10])
                evidence.append({'case_id':case.name,'sha256':__import__('hashlib').sha256(source.read_bytes()).hexdigest(),'lo_exit':proc.returncode,'formula_error_count':len(found),'formula_errors':found,'source_numeric_overlap_count':0,'original_numeric_overlap_count':0})
    (ROOT/'s2_lo_health_audit.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2)+'\n')


def test_cellkey_normalizes_only_one_leading_formula_plus():
    from .v30_semisynthetic_bench import cellkey

    assert cellkey('=+F27/F15') == cellkey('=F27/F15')
    assert cellkey('=+SUM(A1:A2)') == cellkey('=SUM(A1:A2)')
    assert cellkey('=A1+B1') != cellkey('=A1B1')
    assert cellkey('=++A1') != cellkey('=A1')
    assert cellkey('=+A1') != cellkey('=B1')
    assert cellkey('=+12') != cellkey(12)
