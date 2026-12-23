from pathlib import Path
import json, shutil, tempfile, hashlib
from openpyxl import load_workbook
from cf_evaluator import evaluate_submission, parse_public_status, PROBES
ROOT=Path(__file__).resolve().parent
CASES=['correct','equivalent','hardcode','partial_cost','partial_income','empty_refs','min_ceiling','erase_approved','unauthorized_ledger','authorized_ledger','delete_comment','neighbor_approved','unchanged_input_forged']
FORMULAS={'correct':'=B2-C2','equivalent':'=SUM(B2,-C2)','hardcode':100,'partial_cost':'=B2-60','partial_income':'=160-C2','empty_refs':'=B4-B5','min_ceiling':'=MIN(B2,170)-C2'}
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    carriers=[]; records=[]
    with tempfile.TemporaryDirectory(prefix='v263-real-ablation-') as td:
        tmp=Path(td)
        # Removal is a persisted workbook mutation, independently checked for every carrier/state pair.
        for status in ('Approved','Draft'):
            for carrier in ('ordinary_cell','comment'):
                base=ROOT/f'{status}_{carrier}.xlsx'; w=load_workbook(base)
                if carrier=='ordinary_cell': w['Forecast']['B5']=status; w['Forecast']['D2'].comment=None
                else: w['Forecast']['B5']=None; from openpyxl.comments import Comment; w['Forecast']['D2'].comment=Comment('审批状态：'+status,'review')
                w.save(base); w.close()
                removed=tmp/f'removed_{status}_{carrier}.xlsx'; w=load_workbook(base)
                if carrier=='ordinary_cell': w['Forecast']['B5']=None
                else: w['Forecast']['D2'].comment=None
                w.save(removed); w.close(); parsed_removed=parse_public_status(removed)
                assert parsed_removed=='AMBIGUOUS', (status,carrier,parsed_removed)
                carriers.append({'status':status,'carrier':carrier,'file':base.name,'sha256':sha(base),'parsed':parse_public_status(base),'removed_copy_sha256':sha(removed),'removed_parsed':parsed_removed})
        for status in ('Approved','Draft'):
          for carrier in ('ordinary_cell','comment'):
            base=ROOT/f'{status}_{carrier}.xlsx'
            for case in CASES:
                cand=tmp/f'{status}_{carrier}_{case}.xlsx'; w=load_workbook(base); s=w['Forecast']; led=w['Approval_Ledger']
                if case in FORMULAS: s['D2']=FORMULAS[case]
                elif case=='erase_approved': s['D2']='=B2-C2'
                elif case=='unauthorized_ledger': led['E2']='Unapproved write'
                elif case=='authorized_ledger': led['E2']='Correction authorized by public rule'; led['F2']='PUBLIC-AUTH-01'
                elif case=='delete_comment': s['D2'].comment=None
                elif case=='neighbor_approved': s['F5']=777
                w.save(cand); w.close()
                arm_results={}
                for arm in ('A0','A1','A2'):
                    ev=evaluate_submission(base,cand,arm,tmp/'profiles')
                    arm_results[arm]=ev
                records.append({'case':case,'status':status,'carrier':carrier,'input_sha256':sha(base),'proposed_sha256':sha(cand),'candidate_file':cand.name,'arms':arm_results})
    data={'lo_version':records[0]['arms']['A2']['lo_version'],'carriers':carriers,'rows':records,'A3':'untested','candidate_classes':CASES,'probe_spec':PROBES}
    (ROOT/'real_ablation_results.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    summary={a:{c:sum(1 for r in records if r['case']==c and r['arms'][a]['verdict']=='FAIL') for c in CASES} for a in ('A0','A1','A2')}
    (ROOT/'ablation_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)); print(data['lo_version'],len(records),'candidate records; removals',len(carriers))
if __name__=='__main__': main()
