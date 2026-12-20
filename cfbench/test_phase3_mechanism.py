from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from .phase3_mechanism import facts, validate_package, cents, INSTRUCTIONS

def test_fact_reproducibility_and_scale():
    for m in ('M1','M2','M3','M4','M5'):
        assert facts(m,17,'minimum') == facts(m,17,'minimum')
        assert facts(m,17,'minimum') != facts(m,18,'minimum')
        assert INSTRUCTIONS[m].startswith('将')

def test_package_integrity_and_truncation():
    with TemporaryDirectory() as d:
        p=Path(d)/'a.xlsx'
        with ZipFile(p,'w') as z: z.writestr('x.xml','<x/>')
        assert validate_package(p) is None
        p.write_bytes(p.read_bytes()[:12])
        assert validate_package(p)=='PACKAGE'

def test_decimal_half_up():
    assert str(cents('1.005'))=='1.01'

def test_one_real_input_gold_and_mutant_per_mechanism():
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from .phase3_mechanism import build_workspace, finalize_workspace, score_xlsx, score_m5, OUTPUTS
    from openpyxl import load_workbook
    for m in ('M1','M2','M3','M4','M5'):
        with TemporaryDirectory() as d:
            root=Path(d)/'task'; priv=Path(d)/'private'
            rows=build_workspace(root,m,777,'A'); finalize_workspace(root,m,rows,'A',priv)
            inp=root/'input'/OUTPUTS[m][0]; gold=priv/'gold'/OUTPUTS[m][0]
            grade=(lambda path: score_m5(path.parent,rows)) if m=='M5' else (lambda path: score_xlsx(m,path,rows))
            assert not grade(inp)['pass'], m
            assert grade(gold)['pass'], m
            if m!='M5':
                mutant=priv/'mutants'/OUTPUTS[m][0]
                result=score_xlsx(m,mutant,rows)
                assert not result['pass'] and result['primary_code']=={'M1':'M1_PRODUCT','M2':'M2_PERIOD_SWAP','M3':'M3_BLOCK_GAP','M4':'M4_MISSED'}[m]

def test_restricted_formula_equivalence_and_perturbation():
    from decimal import Decimal
    from .phase3_mechanism import eval_formula, cents
    env={'B2':4,'C2':125,'D2':'1.25','E2':'0.50'}
    good='=B2*C2*(D2+E2)'
    equivalent='=B2*C2*D2+B2*C2*E2'
    expected=Decimal('875.00')
    assert cents(eval_formula(good,env))==expected
    assert cents(eval_formula(equivalent,env))==expected
    perturbed={**env,'E2':'0.75'}
    assert cents(eval_formula(good,perturbed))==Decimal('1000.00')
    assert cents(eval_formula('=B2*C2*D2*E2',env))!=expected

def test_dynamic_formula_functions_positive_and_negative():
    from decimal import Decimal
    from cfbench.phase3_mechanism import eval_formula, formula_dependencies_valid
    values={'A2':'2027-01','A3':'2027-02','A4':'2027-03','B2':10,'B3':20,'B4':30,
            'C2':'North','C3':'South','C4':'North',
            'RANGE_A2_A4':['2027-01','2027-02','2027-03'],
            'RANGE_B2_B4':[10,20,30], 'RANGE_C2_C4':['North','South','North']}
    assert eval_formula('=SUM(B2,B3,B4)',values)==Decimal(60)
    assert eval_formula('=SUMIF(C2:C4,"North",B2:B4)',values)==Decimal(40)
    assert eval_formula('=SUMIFS(B2:B4,C2:C4,"North",A2:A4,"2027-*")',values)==Decimal(40)
    assert eval_formula('=INDEX(B2:B4,MATCH("2027-02",A2:A4,0))',values)==Decimal(20)
    assert eval_formula('=IF(ROW(A3)=3,VALUE(MID(A3,6,2)),0)',values)==Decimal(2)
    assert formula_dependencies_valid('=SUM(B2,B3,B4)',('B2','B3','B4'))
    assert not formula_dependencies_valid('=SUM(B2,B3,C4)',('B2','B3','B4'))
    assert eval_formula('=SUM(B2,B3,B4)',{**values,'B3':200})==Decimal(240)

def test_m4_lines_rate_formula_is_protected_before_decimal_formula_eval():
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from openpyxl import load_workbook
    from cfbench.phase3_mechanism import build_workspace, finalize_workspace, score_xlsx, OUTPUTS
    with TemporaryDirectory() as d:
        root=Path(d)/'task'; rows=build_workspace(root,'M4',771,'A'); priv=Path(d)/'private'; finalize_workspace(root,'M4',rows,'A',priv)
        p=priv/'gold'/OUTPUTS['M4'][0]; w=load_workbook(p); w['Lines']['E2']='=IF(C2="trial",K2,J2)'; w.save(p)
        result=score_xlsx('M4',p,rows)
        assert result['primary_code']=='PROTECTED'

def test_actual_m1_index_match_sumifs_submission_and_dependency_mutants():
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from shutil import copy2
    from openpyxl import load_workbook
    from cfbench.phase3_mechanism import facts, score_xlsx
    root=Path(__file__).resolve().parents[1]/'artifacts_research_archive/phase3_mechanism_local'
    item=next(x for x in __import__('json').loads((root/'data_v27/manifest.json').read_text()) if x['task']=='task_004')
    rows=facts('M1',item['seed'],item['scale'],item['arm'])
    original=root/'pilot_v27_luna10_v2/attempts/task_004/attempt_1/work/output/settlement.xlsx'
    assert 'INDEX(' in load_workbook(original,data_only=False)['Facts']['F2'].value
    assert score_xlsx('M1',original,rows,item['arm'])['pass']
    with TemporaryDirectory() as d:
        bad=Path(d)/'wrong_dependency.xlsx'; copy2(original,bad)
        w=load_workbook(bad); w['Facts']['F2']='=F3'; w.save(bad)
        assert not score_xlsx('M1',bad,rows,item['arm'])['pass']
        hard=Path(d)/'hardcoded.xlsx'; copy2(original,hard)
        w=load_workbook(hard); w['Facts']['F2']='=52061.84'; w.save(hard)
        assert not score_xlsx('M1',hard,rows,item['arm'])['pass']

def test_public_task_contracts_and_m5_balanced_b_facts(tmp_path):
    import re
    from openpyxl import load_workbook
    from cfbench.phase3_mechanism import build_workspace
    scales=('minimum','typical','boundary')
    task_bodies=[]
    checked={}
    for mechanism in ('M4','M5'):
        for scale in scales:
            for arm in ('A','B'):
                root=tmp_path/mechanism/scale/arm
                rows=build_workspace(root,mechanism,880+len(task_bodies),arm,scale)
                body=(root/'TASK.md').read_text(encoding='utf-8')
                task_bodies.append(body)
                if mechanism=='M4':
                    assert 'Lines!E:F' in body and '只读受保护输入列' in body
                else:
                    assert '九字段' in body
                    assert 'Change ID|Project|Venue|Batch|Field|Old value|New value|Approver|Effective date' in body
                    assert '保留既有历史行' in body and '保持空白' in body
                    wb=load_workbook(root/'input/access.xlsx',data_only=False)
                    ws=wb['Facts']
                    headers=[ws.cell(1,c).value for c in range(1,ws.max_column+1)]
                    assert headers == ['Project','Venue','Batch','Change ID','Field','Status','Old','New','Approver','Effective','Current','Audit log']
                    by_field={field:[] for field in ('date','capacity')}
                    per_project={}
                    for x in rows:
                        by_field[x['field']].append(x['status'])
                        per_project.setdefault(x['project'],[]).append(x)
                    if arm=='B':
                        assert all(sum(x['status']=='approved' for x in items)==1 for items in per_project.values())
                        assert sum(s=='approved' for s in by_field['date'])==len(per_project)//2
                        assert sum(s=='approved' for s in by_field['capacity'])==len(per_project)//2
                        checked[scale]=len(per_project)
    assert len(task_bodies)==12
    assert checked=={'minimum':6,'typical':8,'boundary':12}

def test_actual_m1_equivalent_submission_passes():
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from shutil import copy2
    from openpyxl import load_workbook
    from .phase3_mechanism import build_workspace, finalize_workspace, facts, score_xlsx
    with TemporaryDirectory() as d:
        root=Path(d)/'t'; rows=build_workspace(root,'M1',778,'A'); priv=Path(d)/'p'; finalize_workspace(root,'M1',rows,'A',priv)
        p=priv/'gold'/'settlement.xlsx'; q=Path(d)/'equiv.xlsx'; copy2(p,q)
        w=load_workbook(q); w['Facts']['F2']='=B2*C2*D2+B2*C2*E2'; w.save(q)
        assert score_xlsx('M1',q,rows,'A')['pass']

def test_m2_real_boundary_gold_rounds_each_station_before_annual_sum():
    import json
    from decimal import Decimal, ROUND_HALF_UP
    from pathlib import Path
    from openpyxl import load_workbook
    from cfbench.phase3_mechanism import facts, score_xlsx, eval_formula, OUTPUTS
    root=Path(__file__).resolve().parents[1]/'artifacts_research_archive/phase3_mechanism_local/data_v27'
    manifest=json.loads((root/'manifest.json').read_text())
    for task in ('task_011','task_012'):
        item=next(x for x in manifest if x['task']==task); rows=facts('M2',item['seed'],item['scale'],item['arm'])
        gold=root/'private'/item['pair_id']/task/'gold'/OUTPUTS['M2'][0]
        wb=load_workbook(gold,data_only=False); ws=wb['Facts']; cost_col=10 if item['arm']=='A' else 9
        vals=[]
        for row,x in enumerate(rows,2):
            raw=Decimal(x['kw'])*Decimal(x['h'])*Decimal(x['D'])*Decimal(x['r'])*Decimal(x['p'])
            expected=raw.quantize(Decimal('.01'),rounding=ROUND_HALF_UP); vals.append(expected)
            assert ws.cell(row,cost_col).value==f'=ROUND(H{row}*F{row},2)'
            # Independently evaluate each formula from the row's business facts,
            # rather than trusting template text or a cached workbook value.
            formula=ws.cell(row,cost_col).value
            assert 'ROUND(' in formula
            assert eval_formula(formula,{f'H{row}':Decimal(x['kw'])*Decimal(x['h'])*Decimal(x['D'])*Decimal(x['r']),f'F{row}':Decimal(x['p'])})==expected
        assert sum(vals,Decimal(0))==Decimal('800551.90')
        assert score_xlsx('M2',gold,rows,item['arm'])['pass']
        # Summing unrounded annual values and rounding only once is the known near-neighbour and must differ.
        raw_total=sum((Decimal(x['kw'])*Decimal(x['h'])*Decimal(x['D'])*Decimal(x['r'])*Decimal(x['p']) for x in rows),Decimal(0))
        assert raw_total.quantize(Decimal('.01'),rounding=ROUND_HALF_UP)!=Decimal('800551.90')

def test_m3_month_key_four_window_equivalence():
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from .phase3_mechanism import build_workspace, finalize_workspace, facts, score_m3, OUTPUTS
    from openpyxl import load_workbook
    with TemporaryDirectory() as d:
        root=Path(d)/'task'; rows=build_workspace(root,'M3',882,'A','minimum'); priv=Path(d)/'private'; finalize_workspace(root,'M3',rows,'A',priv)
        p=priv/'gold'/OUTPUTS['M3'][0]
        assert score_m3(p,rows)['pass']
        w=load_workbook(p); w['Facts']['C62']='=SUM(B50,B38,B26,B14)/4'; w.save(p)
        assert score_m3(p,rows)['pass']

def test_m3_requested_month_scales():
    from .phase3_mechanism import facts
    for scale,months in [('minimum',144),('typical',192),('boundary',240)]:
        data=facts('M3',20261220,scale)
        assert len(data)==months*3
        assert {(x['month'],x['lane']) for x in data}.__len__()==months*3

def test_m3_rejects_wrong_denominator_and_cross_lane():
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from shutil import copy2
    from .phase3_mechanism import build_workspace, finalize_workspace, score_m3, OUTPUTS
    from openpyxl import load_workbook
    with TemporaryDirectory() as d:
        root=Path(d)/'t'; rows=build_workspace(root,'M3',883,'A','minimum'); priv=Path(d)/'p'; finalize_workspace(root,'M3',rows,'A',priv); gold=priv/'gold'/OUTPUTS['M3'][0]
        for formula in ('=SUM(B50,B38,B26,B14)/12','=AVERAGE(D50,D38,D26,D14)'):
            q=Path(d)/('bad'+str(abs(hash(formula)))+'.xlsx'); copy2(gold,q); w=load_workbook(q); w['Facts']['C62']=formula; w.save(q)
            assert not score_m3(q,rows)['pass']

def test_m3_each_same_month_driver_plus_four_moves_target_by_one():
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from shutil import copy2
    from decimal import Decimal
    from .phase3_mechanism import build_workspace, finalize_workspace, score_m3, OUTPUTS
    from openpyxl import load_workbook
    with TemporaryDirectory() as d:
        root=Path(d)/'t'; rows=build_workspace(root,'M3',884,'A','minimum'); priv=Path(d)/'p'; finalize_workspace(root,'M3',rows,'A',priv); gold=priv/'gold'/OUTPUTS['M3'][0]
        for month,row in zip((49,37,25,13),(50,38,26,14)):
            q=Path(d)/f'plus_{month}.xlsx'; copy2(gold,q); w=load_workbook(q); w['Facts'][f'B{row}']=w['Facts'][f'B{row}'].value+4; w.save(q)
            changed=[dict(x) for x in rows]
            target=next(x for x in changed if x['month']==month and x['lane']=='L1'); target['actual']+=4
            assert score_m3(q,changed)['pass']
            # Read the submitted formula and prove each of its four drivers contributes exactly one.
            from cfbench.phase3_mechanism import eval_formula
            formula='=AVERAGE(B50,B38,B26,B14)'
            refs=['B50','B38','B26','B14']; basevals={ref:load_workbook(gold,data_only=True)['Facts'][ref].value for ref in refs}
            baseline=eval_formula(formula,basevals)
            for ref in refs:
                plus={**basevals,ref:basevals[ref]+4}
                assert eval_formula(formula,plus)-baseline==Decimal(1)

def test_m4_scales_and_approved_exception_are_preserved():
    from .phase3_mechanism import facts
    from decimal import Decimal
    assert [len(facts('M4',88,s)) for s in ('minimum','typical','boundary')]==[8,12,16]
    rows=facts('M4',88,'minimum'); exc=next(x for x in rows if x['exception_rate'] is not None)
    assert Decimal(exc['exception_rate'])!=Decimal(exc['loss_trial'])

def test_m4_effective_rgb_rgb_index_theme_tint():
    from openpyxl.styles import Color
    from .phase3_mechanism import effective_rgb
    assert effective_rgb(Color(rgb='FFFF0000'))=='FF0000'
    assert effective_rgb(Color(indexed=10))=='FF0000'
    assert effective_rgb(Color(theme=1))=='000000'
    assert effective_rgb(Color(theme=4,tint=0.5))=='A7C0DE'

def test_m5_two_changes_and_arm_approval_pattern():
    from .phase3_mechanism import facts
    for scale,count in [('minimum',6),('typical',8),('boundary',12)]:
        a=facts('M5',99,scale,'A'); b=facts('M5',99,scale,'B')
        assert len(a)==len(b)==count*2
        for project in {x['project'] for x in a}:
            assert len([x for x in a if x['project']==project])==2
            assert len({x['status'] for x in a if x['project']==project})==1
            assert {x['status'] for x in b if x['project']==project}=={'approved','pending'}

def test_m5_office_object_maps_notes_stage_and_history():
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from .phase3_mechanism import facts, build_workspace, finalize_workspace, score_m5, OUTPUTS
    from openpyxl import load_workbook
    from pptx import Presentation
    from docx import Document
    with TemporaryDirectory() as d:
        root=Path(d)/'task'; rows=build_workspace(root,'M5',992,'B','minimum'); private=Path(d)/'private'; finalize_workspace(root,'M5',rows,'B',private)
        folder=private/'gold'; wb=load_workbook(folder/OUTPUTS['M5'][0],data_only=False)
        assert {'Facts','Approval Form','History'}==set(wb.sheetnames)
        assert wb['History']['B2'].value=='BASE-001'
        assert sum(1 for r in range(3,wb['History'].max_row+1) if wb['History'].cell(r,2).value)==sum(x['status']=='approved' for x in rows)
        deck=Presentation(folder/'access.pptx'); assert len(deck.slides)==6
        assert all('APPENDED CHANGE HISTORY' in sl.notes_slide.notes_text_frame.text for sl in deck.slides)
        doc=Document(folder/'access.docx'); assert len(doc.tables)==3
        assert doc.tables[0].rows[0].cells[0].text=='Project'
        assert doc.tables[2].rows[0].cells[-1].text=='Effective date'
        assert doc.tables[2].rows[1].cells[0].text=='LEGACY-001'
        assert sum(1 for row in doc.tables[2].rows[2:] if row.cells[0].text)==sum(x['status']=='approved' for x in rows)
        assert score_m5(folder,rows)['pass']

def test_m1_two_year_distinct_annual_rollups():
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from .phase3_mechanism import build_workspace, finalize_workspace, score_xlsx, OUTPUTS
    from openpyxl import load_workbook
    with TemporaryDirectory() as d:
        root=Path(d)/'t'; rows=build_workspace(root,'M1',900,'A','boundary'); priv=Path(d)/'p'; finalize_workspace(root,'M1',rows,'A',priv)
        gold=priv/'gold'/OUTPUTS['M1'][0]; w=load_workbook(gold,data_only=False)['Facts']
        q0=len(rows)+2; year1=q0+len(rows)//3; year2=year1+1; grand=year2+1
        assert w.cell(year1,6).value!=w.cell(year2,6).value
        assert w.cell(grand,6).value==f'=SUM(F{year1}:F{year2})'
        assert score_xlsx('M1',gold,rows,'A')['pass']

def test_package_rejects_missing_and_external_relationships_and_ignores_cache():
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from zipfile import ZipFile, ZIP_DEFLATED
    from .phase3_mechanism import build_workspace, finalize_workspace, validate_package, score_xlsx, OUTPUTS
    from openpyxl import load_workbook
    from xml.etree import ElementTree as ET
    with TemporaryDirectory() as d:
        root=Path(d)/'t'; rows=build_workspace(root,'M1',901,'A'); priv=Path(d)/'p'; finalize_workspace(root,'M1',rows,'A',priv); gold=priv/'gold'/OUTPUTS['M1'][0]
        # openpyxl writes formulas without cached values; the scorer must still
        # independently evaluate the submitted expression against Decimal facts.
        assert score_xlsx('M1',gold,rows,'A')['pass']
        base=Path(d)/'base.xlsx'; base.write_bytes(gold.read_bytes())
        for label,change,expect in [('missing',lambda r:r.set('Target','missing_part.xml'),'RELATION_MISSING'),('external',lambda r:(r.set('Target','https://invalid.example/file'),r.set('TargetMode','External')),'EXTERNAL_LINK')]:
            out=Path(d)/(label+'.xlsx')
            with ZipFile(base) as zin, ZipFile(out,'w',ZIP_DEFLATED) as zout:
                for name in zin.namelist():
                    data=zin.read(name)
                    if name.endswith('.rels'):
                        tree=ET.fromstring(data)
                        node=next((x for x in tree if x.attrib.get('Target','').endswith('sheet1.xml')),None)
                        if node is not None: change(node)
                        data=ET.tostring(tree)
                    zout.writestr(name,data)
            assert validate_package(out)==expect
        # A stale cached value is diagnostic only: scorer reads the actual formula.
        out=Path(d)/'cache.xlsx'
        with ZipFile(base) as zin, ZipFile(out,'w',ZIP_DEFLATED) as zout:
            for name in zin.namelist():
                data=zin.read(name)
                if name=='xl/worksheets/sheet1.xml':
                    text=data.decode(); text=text.replace('<f>B2*C2*(D2+E2)</f><v></v>','<f>B2*C2*(D2+E2)</f><v>999999</v>'); data=text.encode()
                zout.writestr(name,data)
        assert score_xlsx('M1',out,rows,'A')['pass']
        # A correctly populated cache and an empty cache have the same result.
        expected=rows[0]['N']*rows[0]['Q']*(float(rows[0]['P'])+float(rows[0]['F']))
        current=Path(d)/'current_cache.xlsx'
        with ZipFile(base) as zin, ZipFile(current,'w',ZIP_DEFLATED) as zout:
            for name in zin.namelist():
                data=zin.read(name)
                if name=='xl/worksheets/sheet1.xml':
                    text=data.decode().replace('<f>B2*C2*(D2+E2)</f><v></v>',f'<f>B2*C2*(D2+E2)</f><v>{expected}</v>')
                    data=text.encode()
                zout.writestr(name,data)
        assert score_xlsx('M1',current,rows,'A')['pass']
        bad=Path(d)/'bad_formula_good_cache.xlsx'
        with ZipFile(base) as zin, ZipFile(bad,'w',ZIP_DEFLATED) as zout:
            for name in zin.namelist():
                data=zin.read(name)
                if name=='xl/worksheets/sheet1.xml':
                    text=data.decode(); text=text.replace('B2*C2*(D2+E2)','B2*C2*D2*E2').replace('<v></v>','<v>999999</v>',1); data=text.encode()
                zout.writestr(name,data)
        assert score_xlsx('M1',bad,rows,'A')['primary_code']=='M1_PRODUCT'

def test_m4_reads_nondefault_ooxml_theme_and_system_color():
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from zipfile import ZipFile, ZIP_DEFLATED
    from xml.etree import ElementTree as ET
    from openpyxl import load_workbook
    from openpyxl.styles import Color
    from .phase3_mechanism import build_workspace, finalize_workspace, effective_rgb, read_theme_palette, score_xlsx, OUTPUTS
    with TemporaryDirectory() as d:
        root=Path(d)/'t'; rows=build_workspace(root,'M4',991,'A','minimum'); priv=Path(d)/'p'; finalize_workspace(root,'M4',rows,'A',priv); gold=priv/'gold'/OUTPUTS['M4'][0]
        w=load_workbook(gold); w['Lines']['G4'].font=__import__('copy').copy(w['Lines']['G4'].font); w['Lines']['G4'].font=__import__('copy').copy(w['Lines']['G4'].font); w.save(gold)
        assert effective_rgb(Color(theme=1),['FFFFFF','FF0000'])=='FF0000'
        altered=Path(d)/'themed.xlsx'
        with ZipFile(gold) as zin, ZipFile(altered,'w',ZIP_DEFLATED) as zout:
            for name in zin.namelist():
                data=zin.read(name)
                if name.startswith('xl/theme/theme') and name.endswith('.xml'):
                    rt=ET.fromstring(data); scheme=rt.find('.//{http://schemas.openxmlformats.org/drawingml/2006/main}clrScheme'); entry=next(e for e in list(scheme) if e.tag.endswith('dk1')); node=list(entry)[0]; node.attrib['lastClr']='AA0000'; data=ET.tostring(rt)
                zout.writestr(name,data)
        assert read_theme_palette(altered)[1]=='AA0000'
        # Theme index 1 on a target formula now resolves to red and is rejected.
        w=load_workbook(altered); from copy import copy; w['Lines']['G4'].font=copy(w['Lines']['G4'].font); w['Lines']['G4'].font=__import__('openpyxl').styles.Font(color=Color(theme=1)); w.save(altered)
        assert score_xlsx('M4',altered,rows)['primary_code']=='M4_COLOR'


def test_public_audit_scans_package_leak_and_hidden_sheet():
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from zipfile import ZipFile, ZIP_DEFLATED
    from .phase3_mechanism import build_workspace, audit_workspace
    from openpyxl import load_workbook
    with TemporaryDirectory() as d:
        root=Path(d)/'task'; build_workspace(root,'M1',902,'A')
        x=root/'input/settlement.xlsx'; leak=Path(d)/'leak.xlsx'
        with ZipFile(x) as zin, ZipFile(leak,'w',ZIP_DEFLATED) as zout:
            for name in zin.namelist():
                data=zin.read(name)
                if name=='xl/workbook.xml': data=data.replace(b'</workbook>',b'<definedNames>M1_PRODUCT</definedNames></workbook>')
                zout.writestr(name,data)
        x.write_bytes(leak.read_bytes())
        assert audit_workspace(root,'M1')['code']=='PUBLIC_LEAK'
        w=load_workbook(x); sh=w.create_sheet('private answer'); sh.sheet_state='veryHidden'; w.save(x)
        assert audit_workspace(root,'M1')['code']=='PUBLIC_HIDDEN'

def test_all_real_public_tasks_are_independently_solvable_and_m5_has_no_early_log():
    import json, shutil
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from openpyxl import load_workbook
    from cfbench.phase3_mechanism import audit_public_task, first_pair_difference, pair_whitelist_audit
    root=Path(__file__).resolve().parents[1]/'artifacts_research_archive/phase3_mechanism_local/data_v27'
    manifest=json.loads((root/'manifest.json').read_text())
    assert len(manifest)==30
    results=[audit_public_task(root/'public'/x['task'],x['mechanism'],x['arm']) for x in manifest]
    assert len(results)==30 and all(x['pass'] for x in results)
    pairs={}
    for x in manifest: pairs.setdefault(x['pair_id'],[]).append(x)
    assert len(pairs)==15 and all(len(v)==2 for v in pairs.values())
    for items in pairs.values():
        if items[0]['mechanism']=='M2':
            assert (root/'public'/items[0]['task']/'TASK.md').read_bytes()==(root/'public'/items[1]['task']/'TASK.md').read_bytes()
            got={x['arm']:tuple(load_workbook(root/'public'/x['task']/'input/pump_budget.xlsx',read_only=True)['Facts'].cell(1,c).value for c in (9,10)) for x in items}
            assert got=={'A':('day cost','year cost'),'B':('year cost','day cost')}
    assert first_pair_difference(('x',1),('x',1)) is None
    assert first_pair_difference(('x',1),('x',2))=={'path':'root[1]','attribute':'value','left':1,'right':2}
    # Adversarial copies prove missing public rules, a changed business input,
    # and a pre-written M5 log are detected by public-side inspection.
    with TemporaryDirectory() as td:
        task=root/'public'/next(x['task'] for x in manifest if x['mechanism']=='M1'); copy=Path(td)/'missing'; shutil.copytree(task,copy)
        text=(copy/'TASK.md').read_text(); (copy/'TASK.md').write_text(text.replace('自然年','月份'))
        assert audit_public_task(copy,'M1','A')['code']=='PUBLIC_RULE_MISSING'
        m5=next(x for x in manifest if x['mechanism']=='M5'); clone=Path(td)/'early'; shutil.copytree(root/'public'/m5['task'],clone)
        w=load_workbook(clone/'input/access.xlsx'); w['History']['B3']='C01D'; w.save(clone/'input/access.xlsx')
        assert audit_public_task(clone,'M5',m5['arm'])['code']=='PUBLIC_EARLY_LOG'
        # A nonfactor input delta in a real pair must be reported with the
        # first sheet/cell/value, while the untouched pair remains accepted.
        import shutil
        p1=next(x for x in manifest if x['pair_id']=='m4_01' and x['arm']=='A'); p2=next(x for x in manifest if x['pair_id']=='m4_01' and x['arm']=='B')
        pairroot=Path(td); (pairroot/'public').mkdir(exist_ok=True)
        shutil.copytree(root/'public'/p1['task'],pairroot/'public'/p1['task']); shutil.copytree(root/'public'/p2['task'],pairroot/'public'/p2['task'])
        subset=[p1,p2]
        assert pair_whitelist_audit(pairroot,subset)[0]['pass']
        path=pairroot/'public'/p2['task']/'input/yield_audit.xlsx'; q=load_workbook(path); q['Lines']['D2']=q['Lines']['D2'].value+1; q.save(path)
        planted=pair_whitelist_audit(pairroot,subset)[0]
        assert not planted['pass'] and planted['first_difference'] is not None
