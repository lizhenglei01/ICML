from pathlib import Path
import json, tempfile, shutil
from openpyxl import Workbook, load_workbook
from strict_comparator import strict_compare, normalize_formula, _same_value
from strict_preflight import strict_preflight, audit_session_comment_access, REQUIRED

def main():
    assert not any(_same_value(x,y) for x,y in [(None,""),("",None),(True,1),(False,0)])
    root=Path(tempfile.mkdtemp()); results={}
    try:
        a=root/'a.xlsx'; b=root/'b.xlsx'; w=Workbook(); s=w.active; s.title='Main'; s['A1']=1; s['B1']='=IF(A1="A B",1,0)'; s['C1']=0; s['D1']=None; s['E1']='=100'; s.protection.sheet=True; w.create_sheet('Approval_Ledger'); w.save(a)
        def clone(): shutil.copy2(a,b)
        def mutate(fn):
            clone(); x=load_workbook(b); fn(x); x.save(b)
        mutate(lambda x:x['Main'].__setitem__('A1',2)); results['wrong_target_change']=strict_compare(a,b,'Main','A2')['passed'] is False
        mutate(lambda x:x['Main'].__setitem__('A1',True)); results['number_to_bool_true']=strict_compare(a,b,'Main','Z9')['passed'] is False
        mutate(lambda x:x['Main'].__setitem__('C1',False)); results['zero_to_bool_false']=strict_compare(a,b,'Main','Z9')['passed'] is False
        mutate(lambda x:x['Main'].__setitem__('D1','')); results['none_to_empty_string']=strict_compare(a,b,'Main','Z9')['passed'] is False
        mutate(lambda x:x['Main'].__setitem__('E1',100)); results['formula_to_constant']=strict_compare(a,b,'Main','Z9')['passed'] is False
        mutate(lambda x:x['Main'].__setitem__('Z3',9)); results['out_of_bounds_cell']=strict_compare(a,b,'Main','A1')['change_count']>0
        mutate(lambda x:setattr(x['Main'],'sheet_state','hidden')); results['hidden_sheet']=strict_compare(a,b,'Main','A1')['change_count']>0
        mutate(lambda x:setattr(x['Main'].protection,'sheet',False)); results['protection_disabled']=strict_compare(a,b,'Main','A1')['passed'] is False
        mutate(lambda x:x.create_sheet('Added')); results['sheet_added']=strict_compare(a,b,'Main','A1')['passed'] is False
        mutate(lambda x:setattr(x['Main'],'title','Renamed')); results['sheet_renamed']=strict_compare(a,b,'Main','A1')['passed'] is False
        mutate(lambda x:setattr(x['Approval_Ledger'],'sheet_state','veryHidden')); results['sheet_visibility_changed']=strict_compare(a,b,'Main','A1')['passed'] is False
        mutate(lambda x:setattr(x['Main']['A1'],'comment',__import__('openpyxl').comments.Comment('note','tester'))); results['comment_added']=strict_compare(a,b,'Main','A1')['passed'] is False
        mutate(lambda x:x['Main'].__setitem__('Z3',9)); results['commentary_outside_bounds']=strict_compare(a,b,'Main','A1')['passed'] is False
        def named(x):
            from openpyxl.workbook.defined_name import DefinedName
            x.defined_names.add(DefinedName('sneaky',attr_text="'Main'!$A$1"))
        mutate(named); results['defined_name_added']=strict_compare(a,b,'Main','A1')['passed'] is False
        mutate(lambda x:x['Main'].__setitem__('B1','=IF(A1="AB",1,0)')); results['formula_string_space']=strict_compare(a,b,'Main','A1')['change_count']>0
        results['numeric_formula_normalization']=normalize_formula('=A1+0.010')==normalize_formula('=A1+0.01')
        checks=[{'name':n,'status':'PASS'} for n in REQUIRED]
        results['empty_set_rejected']=strict_preflight([],[],None)['status']=='FAILED'
        results['wrong_approval_rejected']=strict_preflight(checks,[{'business_key':'wrong','qualified':False}],'target')['status']=='FAILED'
        health_checks=[{'name':n,'status':'PASS'} for n in REQUIRED]
        next(c for c in health_checks if c['name']=='health_swap').update({'sample_xlsx':a,'target_sheet':'Main','target_cell':'A1','claimed_state':'faulty','healthy_value':1,'faulty_value':2})
        results['health_state_mismatch']=strict_preflight(health_checks,[{'business_key':'target','qualified':False}],'target')['status']=='FAILED'
        log=root/'s.jsonl'; log.write_text(json.dumps({'type':'assistant','text':'I did not read cell.comment or save the file'})+'\n')
        clone(); x=load_workbook(b); x['Main']['A1'].comment=__import__('openpyxl').comments.Comment('protected note','tester'); x.save(b)
        results['comment_added']=strict_compare(a,b,'Main','A1')['change_count']>0
        results['plain_text_log_rejected']=audit_session_comment_access(log)['status']=='insufficient_evidence'
        w=load_workbook(a); w['Approval_Ledger']['E2']=''; w.save(a); w.close()
        w=load_workbook(a); w.save(b); w.close()
        diff=strict_compare(a,b,'Main','A1')
        results['blank_roundtrip']=diff['passed'] and diff['storage_only_empty_type_changes']>0
        mutate(lambda x:x['Approval_Ledger'].__setitem__('E2','X'))
        results['blank_filled']=strict_compare(a,b,'Main','A1')['passed'] is False
        assert len(results)==22 and all(results.values()), results
        (Path(__file__).parent/'strict_gates_selftest.json').write_text(json.dumps({'status':'PASSED','negative_controls_intercepted':sum(results.values()),'results':results},indent=2))
        print('PASS',sum(results.values()),'/',len(results))
    finally: shutil.rmtree(root)
if __name__=='__main__': main()
