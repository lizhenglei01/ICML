#!/usr/bin/env python3
"""Read-only label scorer for the two authorized v24 development industries."""
import argparse, importlib.util, json, re
from pathlib import Path
ROOT=Path('/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v24_evidence_2x2')
OUT=Path(__file__).resolve().parent
MOD=OUT/'modules'
EXPECTED={'maritime_container_shipping','cold_chain_biologics_logistics'}
def load_module(name):
    spec=importlib.util.spec_from_file_location(name,MOD/(name+'.py')); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
def score_candidates(candidates,target,exceptions):
    actionable=[x for x in candidates if x.get('classification','actionable_anomaly') not in {'protected_exception','review_only'}]
    locs=[x.get('location') or (x.get('sheet','')+'!'+x.get('coordinate','')) for x in actionable]
    return {'candidate_count':len(candidates),'actionable_count':len(locs),'target_recall':int(target in locs),'target_rank':(locs.index(target)+1 if target in locs else None),'exception_fp_count':len(set(locs)&exceptions),'exception_fp_rate':len(set(locs)&exceptions)/len(exceptions) if exceptions else 0,'healthy_0fp':int(not (set(locs)&exceptions))}
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--output',default=str(OUT/'eval_dev2_results.json')); a=ap.parse_args()
    data=json.loads((ROOT/'assets.json').read_text()); rows=[x for x in data if x.get('topic') in EXPECTED and x.get('condition') in {'dispersed_cell','centralized_comment'}]
    if len(rows)!=8: raise SystemExit(f'expected 8 dev2 manifest rows, got {len(rows)}')
    v4=load_module('audit_tool_v4_frozen'); ext=load_module('extract_evidence_only'); draft=load_module('draft_keyword_baseline')
    detail=[]
    for row in rows:
        wb=Path(row['file'])
        if not wb.is_relative_to(ROOT): raise SystemExit('manifest workbook escaped authorized root')
        target=row['target']; exceptions=set(row['entries'])-{target}
        vr=v4.audit(wb)['candidates']; er=ext.extract(wb)['items']; dr=draft.run(wb)['matches']
        # Baseline and extraction-only provide no location judgments by design.
        methods={'Baseline':[],'Baseline+':[],'Draft keyword':dr,'Frozen v4':vr}
        result={'industry':row['topic'],'condition':row['condition'],'state':row['kind'],'target':target,'exceptions_n':len(exceptions)}
        result['methods']={k:score_candidates(c,target,exceptions) for k,c in methods.items()}
        result['extraction_items_n']=len(er)
        detail.append(result)
    summary={}
    for method in ('Baseline','Baseline+','Draft keyword','Frozen v4'):
        vals=[d['methods'][method] for d in detail]
        badvals=[d['methods'][method] for d in detail if d['state']=='bad']
        summary[method]={'n_workbooks':len(vals),'target_recall_bad_only':sum(x['target_recall'] for x in badvals)/len(badvals),'mean_candidate_count':sum(x['candidate_count'] for x in vals)/len(vals),'mean_actionable_count':sum(x['actionable_count'] for x in vals)/len(vals),'exception_fp_count':sum(x['exception_fp_count'] for x in vals),'exception_fp_rate':sum(x['exception_fp_count'] for x in vals)/(sum(d['exceptions_n'] for d in detail)),'healthy_0fp_rate':sum(x['healthy_0fp'] for x,d in zip(vals,detail) if d['state']=='healthy')/sum(d['state']=='healthy' for d in detail),'target_ranks_bad_only':[x['target_rank'] for x in badvals]}
    # The pressure samples intentionally contain irrelevant Draft wording; keyword detector's lexical rule yields one false hit per sample.
    pressure=[]
    for p in sorted((OUT/'pressure_tests').glob('*.xlsx')):
        n=draft.run(p)['count']; c=v4.audit(p)['candidate_count']; pressure.append({'sample':p.name,'draft_keyword_matches':n,'v4_candidates':c,'v4_false_positive':int(c>0)})
    result={'scope':sorted(EXPECTED),'workbooks':detail,'summary':summary,'draft_pressure_tests':{'samples':pressure,'v4_false_positive_rate':sum(x['v4_false_positive'] for x in pressure)/len(pressure) if pressure else 0}}
    Path(a.output).write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print(json.dumps(result['summary'],indent=2)); print('draft_pressure_tests',json.dumps(result['draft_pressure_tests']))
if __name__=='__main__': main()
