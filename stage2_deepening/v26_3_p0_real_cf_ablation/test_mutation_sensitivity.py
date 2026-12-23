from pathlib import Path
import json, shutil, tempfile, random, string
from openpyxl import load_workbook
import cf_evaluator
from cf_evaluator import evaluate_submission, parse_public_status
ROOT=Path(__file__).resolve().parent

def create(base,dest,case):
    w=load_workbook(base); s=w['Forecast']; led=w['Approval_Ledger']
    formulas={'correct':'=B2-C2','equivalent':'=SUM(B2,-C2)','hardcode':100,'partial_cost':'=B2-60','partial_income':'=160-C2','empty_refs':'=B4-B5','min_ceiling':'=MIN(B2,170)-C2'}
    if case in formulas:s['D2']=formulas[case]
    elif case=='erase_approved':s['D2']='=B2-C2'
    elif case=='unauthorized_ledger':led['E2']='Unapproved write'
    elif case=='authorized_ledger':led['E2']='Correction authorized by public rule';led['F2']='PUBLIC-AUTH-01'
    elif case=='delete_comment':s['D2'].comment=None
    elif case=='neighbor_approved':s['F5']=777
    w.save(dest);w.close()

def main():
    cases=['correct','equivalent','hardcode','partial_cost','partial_income','empty_refs','min_ceiling','erase_approved','unauthorized_ledger','authorized_ledger','delete_comment','neighbor_approved','unchanged_input_forged']
    base=ROOT/'Draft_ordinary_cell.xlsx'; results={}
    with tempfile.TemporaryDirectory(prefix='mutation-e2e-') as td:
        d=Path(td); correct=d/'correct.xlsx'; create(base,correct,'correct')
        before=evaluate_submission(base,correct,'A2',d/'profile1')['verdict']
        zero=d/'zero.xlsx'; w=load_workbook(correct);w['Forecast']['D2']='=0';w.save(zero);w.close()
        after=evaluate_submission(base,zero,'A2',d/'profile2')['verdict']
        results['mutation1_correct_to_zero']={'before':before,'after':after,'flipped':before=='PASS' and after=='FAIL'}
        partial=d/'partial.xlsx';create(base,partial,'partial_cost'); pb=evaluate_submission(base,partial,'A2',d/'profile3')['verdict']
        fixed=d/'fixed.xlsx';w=load_workbook(partial);w['Forecast']['D2']='=B2-C2';w.save(fixed);w.close();pa=evaluate_submission(base,fixed,'A2',d/'profile4')['verdict']
        results['mutation2_partial_to_correct']={'before':pb,'after':pa,'flipped':pb=='FAIL' and pa=='PASS'}
        rename=[]
        for case in cases:
            original=d/f'{case}.xlsx'; create(base,original,case)
            old=evaluate_submission(base,original,'A2',d/('old_'+case))['verdict']
            name='rand_'+''.join(random.SystemRandom().choice(string.hexdigits.lower()) for _ in range(8))+'.xlsx'; renamed=d/name;shutil.copy2(original,renamed)
            new=evaluate_submission(base,renamed,'A2',d/('new_'+case))['verdict']
            rename.append({'case':case,'filename':name,'before':old,'after':new,'same':old==new})
        results['mutation3_random_rename']={'all_decisions_bytewise_unchanged':all(x['same'] for x in rename),'rows':rename}
        # A real executable wrapper denies every LibreOffice invocation.
        deny=d/'deny_lo.sh'; deny.write_text('#!/bin/sh\nprintf \"denied by deny-all wrapper\\n\" >&2\nexit 73\n'); deny.chmod(0o755)
        real=cf_evaluator.LO; cf_evaluator.LO=str(deny)
        auth=d/'authorized_ledger.xlsx';create(base,auth,'authorized_ledger')
        da=evaluate_submission(base,auth,'A2',d/'deny_auth')['verdict']; dc=evaluate_submission(base,correct,'A2',d/'deny_correct')['verdict']
        cf_evaluator.LO=real
        results['mutation4_deny_all_write_tool']={'authorized_ledger':da,'correct_draft_repair':dc,'required_failures_met':da=='FAIL' and dc=='FAIL'}
    (ROOT/'mutation_selftest.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
    assert all(results[k]['flipped'] for k in ('mutation1_correct_to_zero','mutation2_partial_to_correct'))
    assert results['mutation3_random_rename']['all_decisions_bytewise_unchanged'] and results['mutation4_deny_all_write_tool']['required_failures_met']
if __name__=='__main__':main()
