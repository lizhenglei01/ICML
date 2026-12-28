from score import *
tasks={i:json.loads((D/(i+'.score.json')).read_text()) for i in IDS}
rows=[g['summary'] for g in tasks.values()]
with (D/'guard10_summary.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]))
 w.writeheader();w.writerows(rows)
total={k:sum(r[k] for r in rows) for k in rows[0] if k!='id'}
sens={i:json.loads((D/(i+'.sensitivity.json')).read_text()) for i in IDS}
save('guard10_results.json',dict(forced_recalculation=sens,forced_passes=sum(v['official_pass'] for v in sens.values()),model_calls=10,Gemini=0,retries=0,model_identity='unverified',public_release='hold',model='gpt-6.3-astra',reasoning_effort='high',concurrency=5,baseline_sha256=sha(archive.read_bytes()),passes=total['official_pass'],totals=total,tasks=tasks))
print(total)
for s in rows:
 print('|',s['id'],'|',*['通过' if s[k] else '未过' for k in ['baseline_pass']], '|','通过' if s['official_pass'] else '未过','|',str(s['baseline_correct'])+'/'+str(s['baseline_targets']),'|',str(s['correct'])+'/'+str(s['targets']),'|',s['baseline_regression'],'→',s['regression'],'|',s['baseline_other_formula_edits'],'→',s['other_formula_edits'],'|',s['confirmed_omissions'],'|')
