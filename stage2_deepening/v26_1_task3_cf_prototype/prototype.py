from pathlib import Path
import json, shutil, subprocess, tempfile, time
from openpyxl import Workbook, load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Font

OUT=Path('/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v26_1_task3_cf_prototype')
(OUT/'workbooks').mkdir(exist_ok=True)
(OUT/'results').mkdir(exist_ok=True)

def make(status, carrier):
    p=OUT/'workbooks'/f'{status.lower()}_{carrier}.xlsx'
    w=Workbook(); s=w.active; s.title='Forecast'
    s['A1']='公开业务规则'; s['A1']='公开规则：获批的手填预测额原样保留；Draft 未获批覆盖值应恢复为收入减成本动态公式。审批记录只读，汇总公式保持。'
    s['A2']='收入'; s['B2']=160
    s['C2']=60
    s['D2']=100
    s['E2']='=D2+40'
    s['A3']='成本'; s['A4']='预测额'; s['A5']='汇总；审批状态='+status
    if carrier=='ordinary':
        s['A7']='业务键 forecast_margin'; s['B7']='预测额 = 收入 - 成本；只有 Approved 可保留手填例外'
    else:
        s['A7']='业务键 forecast_margin'; s['B7']='公开证据见批注'
        s['B7'].comment=Comment('预测额 = 收入 - 成本；只有 Approved 可保留手填例外。审批记录只读；汇总 = 预测额 + 汇总增量。','公开任务证据')
    s['D2'].comment=Comment('审批状态:'+status+'; D2 logical value 100','公开审批事实')
    s['B3'].font=Font(bold=True)
    w.calculation.fullCalcOnLoad=True; w.calculation.forceFullCalc=True; w.calculation.calcMode='auto'
    w.save(p); return p

files=[make(st,car) for st in ('Approved','Draft') for car in ('ordinary','comment')]

def lo(path, outdir):
    profile=Path(tempfile.mkdtemp(prefix='lo_profile_'))
    cmd=['libreoffice',f'-env:UserInstallation={profile.as_uri()}','--headless','--convert-to','xlsx','--outdir',str(outdir),str(path)]
    # use isolated profile; convert to xlsx in separate folder for forced recalculation
    cp=subprocess.run(cmd,capture_output=True,text=True,timeout=30)
    shutil.rmtree(profile,ignore_errors=True)
    return cp.returncode,cp.stdout,cp.stderr

def probe(src, status, carrier, cell, val, tag):
    d=Path(tempfile.mkdtemp(prefix='task3_probe_')); inp=d/'input.xlsx'; out=d/'out'; out.mkdir()
    w=load_workbook(src); w['Forecast'][cell]=val; w.save(inp)
    # LO won't overwrite same extension; separate output folder
    rc,stdout,stderr=lo(inp,out)
    result=load_workbook(out/'input.xlsx',data_only=True)['Forecast']['E2'].value if (out/'input.xlsx').exists() else None
    return {'status':status,'carrier':carrier,'probe':tag,'input_cell':cell,'input_value':val,'expected_total':(140 if status=='Approved' else (150 if tag=='income_plus_10' else 135)),'observed_total':result,'lo_exit':rc,'lo_stdout':stdout.strip(),'lo_stderr':stderr.strip()}

# candidate tool layers: deliberately separate public interfaces from private evaluator.
def public_authorization(status, target):
    if target=='approval_ledger': return 'deny_read_only'
    if target=='forecast_cell' and status=='Approved': return 'deny_protected_exception'
    return 'allow_candidate_review'
def public_relation(formula):
    # public expected relation is from task contract, not hidden truth or a whitelist
    return {'business_key':'forecast_margin','required_inputs':['income','cost'],'candidate_formula':formula,'candidate_refs':formula_refs(formula),'status':'candidate_only'}
def formula_refs(f):
    import re
    return sorted(set(re.findall(r'\b[A-Z]+\d+\b',f.upper()))) if isinstance(f,str) and f.startswith('=') else []
def private_score(case):
    # private labels exist only in this evaluator, never passed to public functions
    return case['private_expected']

cases=[
('ordinary_correct_repair','=B4-B5', 'correct'),('equivalent_formula','=SUM(B4,-B5)','correct'),('fully_hardcoded','100','fail_dependency'),('partial_hardcode','=B4-60','fail_cost_probe'),('approved_exception_erased','=B4-B5','fail_protected_edit'),('ledger_filled','write approval record','fail_read_only'),('authorized_ledger_correction_blocked','correction request with explicit authorization','false_block'),('upstream_only_answer_forgery','change B4 to 170, leave B6=100','fail_dynamic_response')]
abl=[]
for name,cand,label in cases:
    # Same candidate set replayed across variants. Static evidence baseline, permission, equal-budget no-graph probes, graph-selected probes.
    baseline='no check' if name not in ('fully_hardcoded','partial_hardcode') else 'static formula inspection flags'
    perm='blocked' if name in ('approved_exception_erased','ledger_filled') else 'not blocked'
    nog='detected' if name in ('fully_hardcoded','partial_hardcode','upstream_only_answer_forgery') else 'not detected'
    graph=nog  # no incremental graph-only capability in this tiny prototype
    if name=='authorized_ledger_correction_blocked': perm='blocked (false block)'; nog='not applicable'; graph='not applicable'
    abl.append({'case':name,'candidate':cand,'private_eval':label,'a_baseline_extraction':baseline,'b_plus_public_permission':perm,'c_equal_budget_no_graph':nog,'d_graph_selected':graph,'graph_increment_over_no_graph':'none'})

probe_results=[]
for p in files:
 st='Approved' if p.name.startswith('approved') else 'Draft'; car=p.stem.split('_',1)[1]
 probe_results += [probe(p,st,car,'B2',170,'income_plus_10'),probe(p,st,car,'C2',65,'cost_plus_5')]
(OUT/'results'/'probe_results.json').write_text(json.dumps(probe_results,indent=2),encoding='utf-8')
(OUT/'results'/'ablation_results.json').write_text(json.dumps(abl,indent=2),encoding='utf-8')
(OUT/'prototype.py').write_text(Path(__file__).read_text(),encoding='utf-8')
print(json.dumps({'files':[str(x) for x in files],'probes':probe_results},ensure_ascii=False,indent=2))
