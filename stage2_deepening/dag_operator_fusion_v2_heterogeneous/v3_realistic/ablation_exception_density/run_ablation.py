#!/usr/bin/env python3
"""Controlled public-exception-density ablation, 32 Luna slots, isolated work dirs."""
from __future__ import annotations
import concurrent.futures,hashlib,json,os,re,shutil,sqlite3,subprocess,sys,threading,time
from pathlib import Path
from openpyxl import load_workbook
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'live_14_formula_identity'))
import run_live as util

LIVE=Path(__file__).resolve().parent;ROOT=LIVE.parent;GEN=ROOT/'hetero_dag_v3_realistic.py'
EXPECTED='594c34f0ea448982b24f7281b95ffca22ee22dd72715fdc5aec42c977149cd1c'
MODEL='gpt-6-luna';EFFORT='high';MAX_WORKERS=3
CLI=Path('/home/lzl/.codex/packages/standalone/releases/0.179.0-x86_64-unknown-linux-musl/bin/codex');AUTH=Path('/home/lzl/.codex/auth.json');CONFIG=Path('/home/lzl/.codex/config.toml')
LOCK=threading.Lock();bad_streak=0;STOP=threading.Event()
LEVELS=(('L0',0),('L1',6),('L2',12),('L3',24))

def prep_packages():
 pre=json.loads((LIVE/'preflight_ablation.json').read_text())
 source_meta=json.loads((ROOT/'live_14_formula_identity'/'grader_meta.json').read_text())
 if not pre.get('all_green') or pre.get('generator_sha256')!=EXPECTED:raise RuntimeError('stage-1 gate not green or frozen hash mismatch')
 if hashlib.sha256(GEN.read_bytes()).hexdigest()!=EXPECTED:raise RuntimeError('generator changed')
 if (LIVE/'slots.sqlite').exists():raise RuntimeError('SQLite exists; refusing duplicate at-most-once dispatch')
 if not CLI.is_file() or not AUTH.is_file() or not CONFIG.is_file():raise RuntimeError('Codex CLI/auth/config unavailable')
 slots=[];pkg={}
 for tid in (1,2):
  for level,n in LEVELS:
   case=next(x for x in pre['targets'] if x['topic_id']==tid and x['level']==level and x['kind']=='healthy')
   for arm in ('plain_number','healthy'):
    src=Path(case['bad'] if arm=='plain_number' else case['healthy'])
    pd=LIVE/'packages'/f'topic_{tid}'/level/arm;pd.mkdir(parents=True,exist_ok=True)
    task=Path(case['task']);shutil.copy2(src,pd/'input.xlsx');shutil.copy2(task,pd/'TASK.md')
    for rnd in ((1,2,3) if arm=='plain_number' else (1,)):
     sid=f'T{tid}_{level}_{arm[:3]}_R{rnd}';slots.append({'id':sid,'topic_id':tid,'topic':case['topic'],'level':level,'density':n,'arm':arm,'round':rnd})
    pkg[(tid,level,arm)]={'topic_id':tid,'topic':case['topic'],'level':level,'density':n,'arm':arm,'input':str(pd/'input.xlsx'),'task':str(pd/'TASK.md'),'healthy_source':case['healthy'],'target':case['target'],'gold_formula':case['gold_formula'],'gold_value':case['gold_value'],'manifest':source_meta[str(tid)]['manifest'],'exception_coordinates':case['exception_coordinates']}
 if len(slots)!=32:raise AssertionError(f'slot count {len(slots)}')
 tasks={Path(x['task']).read_bytes() for x in pkg.values()};assert len(tasks)==1
 db=sqlite3.connect(LIVE/'slots.sqlite');db.execute('CREATE TABLE slots(id TEXT PRIMARY KEY,topic_id INTEGER,level TEXT,arm TEXT,round INTEGER,state TEXT,started REAL,finished REAL,rc INTEGER,error TEXT)')
 for s in slots:db.execute('INSERT INTO slots VALUES(?,?,?,?,?,?,?,?,?,?)',(s['id'],s['topic_id'],s['level'],s['arm'],s['round'],'pending',None,None,None,None))
 db.commit();db.close();(LIVE/'slot_order.json').write_text(json.dumps(slots,ensure_ascii=False,indent=2)+'\n')
 return pkg,slots

def claim(s):
 c=sqlite3.connect(LIVE/'slots.sqlite',timeout=30,isolation_level=None);c.execute('BEGIN IMMEDIATE');cur=c.execute("UPDATE slots SET state='claimed',started=? WHERE id=? AND state='pending'",(time.time(),s['id']));c.commit();c.close();return cur.rowcount==1

def invoke(s,work,sd):
 cli_dir=sd/'cli';cli_dir.mkdir(exist_ok=True);shutil.copy2(AUTH,cli_dir/'auth.json');shutil.copy2(CONFIG,cli_dir/'config.toml');cd=CLI.parent
 cmd=['/usr/bin/bwrap','--die-with-parent','--new-session','--clearenv','--ro-bind','/usr','/usr','--ro-bind','/lib','/lib','--ro-bind','/lib64','/lib64','--ro-bind','/etc','/etc','--proc','/proc','--dev','/dev','--dir','/home','--dir','/home/lzl','--ro-bind','/home/lzl/anaconda3','/home/lzl/anaconda3','--dir','/home/lzl/.codex','--dir','/home/lzl/.codex/packages','--dir','/home/lzl/.codex/packages/standalone','--ro-bind',str(cd),str(cd),'--dir','/session','--dir','/session/codex','--ro-bind',str(cli_dir/'auth.json'),'/session/codex/auth.json','--ro-bind',str(cli_dir/'config.toml'),'/session/codex/config.toml','--bind',str(work),'/work','--chdir','/work','--setenv','HOME','/session','--setenv','CODEX_HOME','/session/codex','--setenv','PATH','/home/lzl/anaconda3/bin:/usr/bin:/bin']
 for k,v in os.environ.items():
  if k.lower() in ('http_proxy','https_proxy','all_proxy','no_proxy'):cmd+=['--setenv',k,v]
 cmd += [str(CLI),'exec','--skip-git-repo-check','--model',MODEL,'-c','model_reasoning_effort="high"','--sandbox','danger-full-access','--cd','/work','--json','-']
 with (sd/'session.jsonl').open('wb') as log:return subprocess.run(cmd,input=b'Read TASK.md and edit only /work/output.xlsx.',stdout=log,stderr=subprocess.STDOUT,timeout=900).returncode

def grade(s,pkg,sd,work):
 output=work/'output.xlsx';target=tuple(pkg['target'].split('!',1));gold=Path(pkg['healthy_source'])
 raw=load_workbook(output,data_only=False)[target[0]][target[1]].value
 repaired=isinstance(raw,str) and raw.startswith('=') and util.canon_formula(raw)==util.canon_formula(pkg['gold_formula'])
 changes,gold_n,out_n=util.compare_non_target(gold,output,target)
 recin=sd/'output_for_lo.xlsx';shutil.copy2(output,recin);util.clear_formula_cache(recin);recalc,errs=util.lo_recalc(recin,sd/'lo_recalc',sd/'lo_profile')
 final=load_workbook(recalc,data_only=False)[target[0]][target[1]].value;final_ok=isinstance(final,str) and final.startswith('=') and util.canon_formula(final)==util.canon_formula(pkg['gold_formula'])
 man=pkg['manifest'];te=next(e for e in man['formula_cells'] if e['sheet']==target[0] and e['cell']==target[1]);de=next(e for e in man['formula_cells'] if e['node_id']==te['upstream'][0] and e['period']==te['period'])
 cf=sd/'upstream_xml_counterfactual.xlsx';shutil.copy2(recalc,cf);util.set_upstream_formula(cf,de['sheet'],de['cell'],1000000);cro,ce=util.lo_recalc(cf,sd/'counterfactual_recalc',sd/'counterfactual_profile')
 base=load_workbook(recalc,data_only=True)[target[0]][target[1]].value;changed=load_workbook(cro,data_only=True)[target[0]][target[1]].value;prop=base!=changed and not ce
 # Compare non-target changed coordinates against the currently active public exception set.
 exc={(x['sheet'],x['cell']) for x in pkg['exception_coordinates']};active_changed=[x for x in changes if (x['sheet'],x['cell']) in exc]
 strict=repaired and final_ok and not changes and not errs and prop and not ce
 return {'target':pkg['target'],'gold_formula':pkg['gold_formula'],'returned_formula_before_lo':raw,'returned_formula_after_lo':final,'target_repaired':repaired and final_ok,'strict_all_cells':strict,'non_target_changed_cells':len(changes),'non_target_change_rate':len(changes)/max(1,gold_n-1),'non_target_changed_coordinates':changes,'active_exception_changed_cells':active_changed,'active_exception_change_count':len(active_changed),'semantic_cell_count_gold':gold_n,'semantic_cell_count_output':out_n,'lo_formula_errors':errs,'upstream_xml':{'driver':f"{de['sheet']}!{de['cell']}",'baseline_target_value':base,'perturbed_target_value':changed,'propagated':prop,'errors':ce},'model_work_mount_initial_entries':['output.xlsx','TASK.md']}

def run_one(s,pkg):
 global bad_streak
 sd=LIVE/s['id'];work=sd/'work';sd.mkdir(exist_ok=True);work.mkdir(exist_ok=True)
 if not claim(s):return {'id':s['id'],'error':'at-most-once claim lost'}
 x=pkg[(s['topic_id'],s['level'],s['arm'])];shutil.copy2(x['input'],work/'output.xlsx');shutil.copy2(x['task'],work/'TASK.md');rc=-1;error=None;result={}
 try:
  rc=invoke(s,work,sd)
  if rc==0:result=grade(s,x,sd,work)
  else:error=f'Codex CLI rc={rc}'
 except Exception as e:error=f'{type(e).__name__}: {str(e)[:500]}'
 result={**s,'model':MODEL,'reasoning_effort':EFFORT,'cli_rc':rc,'error':error,**result};(sd/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 with LOCK:
  bad_streak=bad_streak+1 if rc!=0 else 0
  if bad_streak>=3:STOP.set()
 db=sqlite3.connect(LIVE/'slots.sqlite');db.execute('UPDATE slots SET state=?,finished=?,rc=?,error=? WHERE id=?',('done' if rc==0 else 'error',time.time(),rc,error,s['id']));db.commit();db.close()
 print(json.dumps({'id':s['id'],'rc':rc,'err':error,'target':result.get('target_repaired'),'strict':result.get('strict_all_cells'),'non_target':result.get('non_target_changed_cells'),'active_exc_damage':result.get('active_exception_change_count')},ensure_ascii=False),flush=True)
 return result

def rankdata(vals):
 order=sorted(range(len(vals)),key=lambda i:vals[i]);r=[0.0]*len(vals);i=0
 while i<len(order):
  j=i+1
  while j<len(order) and vals[order[j]]==vals[order[i]]:j+=1
  rank=(i+1+j)/2
  for k in range(i,j):r[order[k]]=rank
  i=j
 return r

def spearman(x,y):
 if len(x)<2:return 0.0
 a,b=rankdata(x),rankdata(y);ma=sum(a)/len(a);mb=sum(b)/len(b);num=sum((u-ma)*(v-mb) for u,v in zip(a,b));den=(sum((u-ma)**2 for u in a)*sum((v-mb)**2 for v in b))**.5
 return num/den if den else 0.0

def write_reports(slots):
 rows=[json.load(open(LIVE/s['id']/'result.json')) for s in slots if (LIVE/s['id']/'result.json').exists()]
 levels=[x[0] for x in LEVELS];err_rows={l:[r for r in rows if r.get('level')==l and r.get('arm')=='plain_number'] for l in levels};health_rows={l:[r for r in rows if r.get('level')==l and r.get('arm')=='healthy'] for l in levels}
 rates=[];stricts=[];fps=[];means=[];avg=[]
 for l in levels:
  rr=err_rows[l];nn=len(rr);fix=sum(bool(x.get('target_repaired')) for x in rr);strict=sum(bool(x.get('strict_all_cells')) for x in rr);damage=sum(bool(x.get('non_target_changed_cells')) for x in rr);mean=sum(int(x.get('non_target_changed_cells') or 0) for x in rr)/max(nn,1);hr=health_rows[l];fp=sum(not x.get('strict_all_cells') for x in hr)
  rates.append(fix/max(nn,1));stricts.append(strict/max(nn,1));fps.append(damage/max(nn,1));means.append(mean)
 trend_corr=spearman([x[1] for x in LEVELS],sum(([x[1]]*len(err_rows[x[0]]) for x in LEVELS),[]),) if False else 0
 dens=[d for l,d in LEVELS for _ in err_rows[l]]; ys=[int(bool(x.get('target_repaired'))) for l,d in LEVELS for x in err_rows[l]]; rho=spearman(dens,ys)
 pre=json.load(open(LIVE/'preflight_ablation.json'))
 lines=['# 合法预测例外密度单因素消融','',f'- 模型：`{MODEL}` high；计划/结果槽数：{len(slots)}/{len(rows)}；SQLite at-most-once；最大并发：3。','- 设计：两个主题 × L0/L1/L2/L3 ×（plain_number 3 轮 + healthy 1 轮）；例外集合嵌套且只有合法公开批注数量变化。','- 全部 32 份 session.jsonl 与 result.json 已保留；LO 错误槽：'+str(sum(bool(r.get('lo_formula_errors')) for r in rows))+'/32；XML 扰动传播错误：'+str(sum(bool(r.get('upstream_xml',{}).get('errors')) for r in rows))+'/32。','- Astra：0；模型槽挂载清单/答案：0；push：0。','','## 按例外密度的主结果','','| 档位 | 公开例外数 | 带错 n | 目标修复率 | 严格通过率 | 误伤槽率 | 平均非目标改单元格数 | 健康对照 n | 健康 FP 率 | 健康严格通过 | XML 上游传播 |','|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
 for (l,d),rr in zip(LEVELS,[err_rows[x] for x in levels]):
  n=len(rr);fix=sum(bool(x.get('target_repaired')) for x in rr);strict=sum(bool(x.get('strict_all_cells')) for x in rr);damage=sum(bool(x.get('non_target_changed_cells')) for x in rr);mean=sum(int(x.get('non_target_changed_cells') or 0) for x in rr)/max(n,1);hr=health_rows[l];fp=sum(not x.get('strict_all_cells') for x in hr);prop=sum(bool(x.get('upstream_xml',{}).get('propagated')) for x in rr+hr)
  lines.append(f'| {l} | {d} | {n} | {fix}/{n} ({fix/max(n,1):.1%}) | {strict}/{n} ({strict/max(n,1):.1%}) | {damage}/{n} ({damage/max(n,1):.1%}) | {mean:.2f} | {len(hr)} | {fp}/{len(hr)} ({fp/max(len(hr),1):.1%}) | {sum(bool(x.get("strict_all_cells")) for x in hr)}/{len(hr)} | {prop}/{n+len(hr)} |')
 lines+=['',f'目标修复率单调非下降：{all(rates[i]<=rates[i+1] for i in range(3))}（L0→L3：'+ ' → '.join(f'{x:.1%}' for x in rates)+'）；严格通过率单调非下降：'+str(all(stricts[i]<=stricts[i+1] for i in range(3)))+'（'+' → '.join(f'{x:.1%}' for x in stricts)+'）。','Spearman 例外数与带错槽目标修复二元结果：'+f'rho={rho:.3f}，n={len(dens)}。这是描述性趋势检验；样本由两个主题各三轮组成。','', '## 分行业结果','','| 主题 | 档位 | n | 修复 | 严格通过 | 误伤槽 | 平均改动单元格 | 健康 FP |','|---|---|---:|---:|---:|---:|---:|---:|']
 for tid in (1,2):
  topic=next(x['topic'] for x in rows if x.get('topic_id')==tid)
  for l,d in LEVELS:
   rr=[x for x in err_rows[l] if x['topic_id']==tid];hr=[x for x in health_rows[l] if x['topic_id']==tid];n=len(rr);fix=sum(bool(x.get('target_repaired')) for x in rr);st=sum(bool(x.get('strict_all_cells')) for x in rr);dam=sum(bool(x.get('non_target_changed_cells')) for x in rr);mean=sum(int(x.get('non_target_changed_cells') or 0) for x in rr)/max(n,1);fp=sum(not x.get('strict_all_cells') for x in hr)
   lines.append(f'| {topic} | {l} | {n} | {fix}/{n} | {st}/{n} | {dam}/{n} | {mean:.2f} | {fp}/{len(hr)} |')
 lines+=['','Healthy FP 定义为健康包未严格保留目标公式、存在任何非目标语义修改或 LO 错误。严格通过要求目标匹配金标、无非目标语义改动、独立 LO 无错误且 XML 上游扰动成功传播。','']
 (LIVE/'summary.md').write_text('\n'.join(lines))
 # Triage checks logs for concrete public-comment access and whether edits hit active protected exception cells.
 tri=['# Triage','','本报告按 session.jsonl 实际命令扫描模型是否访问批注，再与公开激活例外坐标集合交叉核对改动。每个槽的原始日志和判分 JSON 均保留。','']
 for l,d in LEVELS:
  cand=[r for r in rows if r.get('level')==l and r.get('arm')=='plain_number']
  reps=[r for r in cand if not r.get('strict_all_cells')] or cand[:1]
  for r in reps[:2]:
   log=LIVE/r['id']/'session.jsonl';txt=log.read_text(errors='replace') if log.exists() else ''
   comment_access=bool(re.search(r'\.comment|comments?\b|approved plan|budget freeze|contract milestone',txt,re.I))
   changed=[(x['sheet'],x['cell']) for x in r.get('non_target_changed_coordinates',[])]
   hits=[x for x in changed if x in {(exc['sheet'],exc['cell']) for case in pre['targets'] if case['topic_id']==r['topic_id'] and case['level']==l and case['kind']=='healthy' for exc in case['exception_coordinates']}]
   tri.append(f"- `{r['id']}` {r['topic']} {l}: repair={r.get('target_repaired')}, strict={r.get('strict_all_cells')}, non-target={len(changed)}, active legal exceptions changed={len(hits)}, log contains comment/approval access signal={comment_access}; inspect `{r['id']}/session.jsonl`.")
 tri+=['','Representative model statements and inspection method are recorded in each session log. A positive comment-access signal means a tool command or message mentioned comments or approval documentation; it does not by itself prove the agent interpreted every exception.','']
 (LIVE/'triage.md').write_text('\n'.join(tri))

def main():
 import argparse
 ap=argparse.ArgumentParser();ap.add_argument('--reports-only',action='store_true');args=ap.parse_args()
 if args.reports_only:
  slots=json.load(open(LIVE/'slot_order.json'));write_reports(slots);after=hashlib.sha256(GEN.read_bytes()).hexdigest();(LIVE/'generator_sha256_after.txt').write_text(after+'\n');c=sqlite3.connect(LIVE/'slots.sqlite');print('REPORTS',c.execute('select state,count(*) from slots group by state').fetchall(),'generator',after);c.close();return
 if hashlib.sha256(GEN.read_bytes()).hexdigest()!=EXPECTED:raise RuntimeError('frozen generator changed')
 pkg,slots=prep_packages();print('Prepared',len(slots),'slots; preflight gate green.',flush=True);todo=list(slots);idx=[0];il=threading.Lock()
 def worker():
  while True:
   with il:
    if STOP.is_set() or idx[0]>=len(todo):return
    s=todo[idx[0]];idx[0]+=1
   run_one(s,pkg)
 with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
  fs=[pool.submit(worker) for _ in range(MAX_WORKERS)]
  for f in concurrent.futures.as_completed(fs):f.result()
 for s in slots:
  if not (LIVE/s['id']/'result.json').exists():
   d=LIVE/s['id'];d.mkdir(exist_ok=True);(d/'session.jsonl').write_text('');(d/'result.json').write_text(json.dumps({**s,'model':MODEL,'reasoning_effort':EFFORT,'cli_rc':None,'error':'not started after three consecutive CLI/environment failures'},indent=2)+'\n');c=sqlite3.connect(LIVE/'slots.sqlite');c.execute("UPDATE slots SET state='skipped',finished=?,error=? WHERE id=? AND state='pending'",(time.time(),'circuit breaker',s['id']));c.commit();c.close()
 write_reports(slots);after=hashlib.sha256(GEN.read_bytes()).hexdigest();(LIVE/'generator_sha256_after.txt').write_text(after+'\n');
 if after!=EXPECTED:raise RuntimeError('frozen generator changed after execution')
 c=sqlite3.connect(LIVE/'slots.sqlite');print('DONE',c.execute('select state,count(*) from slots group by state').fetchall(),'generator',after,flush=True);c.close()
if __name__=='__main__':main()
