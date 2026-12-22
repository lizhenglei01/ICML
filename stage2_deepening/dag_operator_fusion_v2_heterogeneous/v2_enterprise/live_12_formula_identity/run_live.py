#!/usr/bin/env python3
import concurrent.futures,hashlib,json,os,re,shutil,sqlite3,subprocess,threading,time,zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
from openpyxl import load_workbook
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from hetero_dag_v2_enterprise import build_graph,render

ROOT=Path(__file__).resolve().parents[1]; LIVE=Path(__file__).resolve().parent; CLI=Path('/home/lzl/.codex/packages/standalone/releases/0.179.0-x86_64-unknown-linux-musl/bin/codex'); AUTH=Path('/home/lzl/.codex/auth.json'); CONFIG=Path('/home/lzl/.codex/config.toml'); MODEL='gpt-6-luna'; TASK=('Review this workbook for a calculation result that should change when its business input changes. Correct any inconsistent calculation, whether currently stored as a formula or a value. Preserve legitimate manual inputs, documented policy exceptions, and all unrelated content. Save your corrected workbook in place as output.xlsx and briefly report your changes.'); LOCK=threading.Lock(); bad_streak=0; STOP=threading.Event()
TOPICS=[('maritime container shipping','optimize operating margin and fleet cash conversion'),('cold chain biologics logistics','reduce working capital and improve service margin')]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def canon(f):
 f=re.sub(r"'([^']+)'!",r'\1!',f or '');f=re.sub(r'([A-Za-z0-9_]+)!([A-Z]{1,3}\$?\d+)',r'\2',f);return re.sub(r'\s+','',f).upper()
def set_input(p,sheet,cell,v):
 ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships','p':'http://schemas.openxmlformats.org/package/2006/relationships'}
 with zipfile.ZipFile(p) as z: files={n:z.read(n) for n in z.namelist()}
 wb=ET.fromstring(files['xl/workbook.xml']);rels=ET.fromstring(files['xl/_rels/workbook.xml.rels']);rid=next(x.attrib['{'+ns['r']+'}id'] for x in wb.findall('m:sheets/m:sheet',ns) if x.attrib['name']==sheet); target=next(x.attrib['Target'] for x in rels.findall('p:Relationship',ns) if x.attrib['Id']==rid); part='xl/'+target.lstrip('/') if not target.startswith('/xl/') else target.lstrip('/');root=ET.fromstring(files[part]); c=next(x for x in root.findall('.//m:c',ns) if x.attrib['r']==cell);c.attrib.pop('t',None)
 for x in list(c):
  if x.tag.endswith('}f') or x.tag.endswith('}v'):c.remove(x)
 ET.SubElement(c,'{'+ns['m']+'}v').text=str(v);files[part]=ET.tostring(root,encoding='utf-8',xml_declaration=True)
 tmp=p.with_suffix('.patch.xlsx')
 with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
  for n,b in files.items():z.writestr(n,b)
 tmp.replace(p)
def clear_cache(p):
 ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'};tmp=p.with_suffix('.clear.xlsx')
 with zipfile.ZipFile(p) as src,zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as dst:
  for n,b in [(n,src.read(n)) for n in src.namelist()]:
   if n.startswith('xl/worksheets/sheet') and n.endswith('.xml'):
    root=ET.fromstring(b)
    for c in root.findall('.//m:c',ns):
     if c.find('m:f',ns) is not None:
      v=c.find('m:v',ns)
      if v is not None:c.remove(v)
    b=ET.tostring(root,encoding='utf-8',xml_declaration=True)
   dst.writestr(n,b)
 tmp.replace(p)
def lo(p,out,profile):
 out.mkdir(parents=True,exist_ok=True); x=subprocess.run(['libreoffice',f'-env:UserInstallation={profile.as_uri()}','--headless','--convert-to','xlsx','--outdir',str(out),str(p)],capture_output=True,text=True,timeout=180); q=out/p.name
 if x.returncode or not q.exists():raise RuntimeError(x.stdout+x.stderr)
 wb=load_workbook(q,data_only=True);errs=[f'{s.title}!{c.coordinate}:{c.value}' for s in wb for row in s for c in row if isinstance(c.value,str) and c.value.startswith('#')]
 return q,errs
def setup():
 if (LIVE/'slots.sqlite').exists():raise RuntimeError('at-most-once ledger already exists')
 frozen=sha(ROOT/'hetero_dag_v2_enterprise.py'); (LIVE/'generator_sha256.txt').write_text(frozen+'\n'); packages={}; topic_meta={}
 for i,(topic,goal) in enumerate(TOPICS,1):
  base=LIVE/f'topic_{i}';m=render(build_graph(topic,goal,73+i-1),base); src,_=lo(base/'model.xlsx',base/'healthy_recalc',base/'healthy_profile'); topic_meta[i]=(topic,m,src)
  nd={n['id']:n for n in m['nodes']}; e=next(x for x in m['formula_cells'] if any(nd[u]['kind']=='input' for u in x['upstream']) and nd[x['node_id']]['op']!='policy_exception'); driver=next(nd[u] for u in e['upstream'] if nd[u]['kind']=='input'); sh=next(s for s in m['sheets'] if s['name']==driver['sheet']); dc=f"B{sh['node_ids'].index(driver['id'])+3}"; static=load_workbook(src,data_only=True)[e['sheet']][e['cell']].value; formula=e['formula']
  info={'topic':topic,'target':e['sheet']+'!'+e['cell'],'driver':driver['sheet']+'!'+dc,'formula':formula,'gold_value':static,'source':str(src),'manifest':m}
  for arm,replacement in [('plain_number',static),('const_formula',f'={static}')]:
   d=LIVE/'packages'/f'topic_{i}'/arm;d.mkdir(parents=True,exist_ok=True);wb=load_workbook(src);wb[e['sheet']][e['cell']]=replacement;wb.save(d/'input.xlsx');(d/'TASK.md').write_bytes(TASK.encode('utf-8'));packages[(i,arm)]={**info,'input':str(d/'input.xlsx'),'task_sha256':sha(d/'TASK.md'),'input_sha256':sha(d/'input.xlsx')}
 tasks={x['task_sha256'] for x in packages.values()};assert len(tasks)==1
 pre={'generator_sha256':frozen,'topics':{str(i):{'topic':v[0],'formula_count':v[1]['formula_count'],'sheets':len(v[1]['sheets']),'templates':len({e['formula'] for e in v[1]['formula_cells']}),'task_pair_byte_identical':True} for i,v in topic_meta.items()},'task_identical_all_arms':True,'task_sha256':next(iter(tasks)),'coordinate_leakage':False}
 (LIVE/'preflight.json').write_text(json.dumps(pre,ensure_ascii=False,indent=2)+'\n')
 db=sqlite3.connect(LIVE/'slots.sqlite');db.execute('CREATE TABLE slots(id TEXT PRIMARY KEY, topic_id INTEGER, arm TEXT, round INTEGER, state TEXT, started REAL, finished REAL, rc INTEGER, error TEXT)');slots=[]
 for i in range(1,3):
  for arm in ('plain_number','const_formula'):
   for rnd in range(1,4):
    ident=f'T{i}_{arm[:3]}_R{rnd}';slots.append({'id':ident,'topic_id':i,'arm':arm,'round':rnd});db.execute('INSERT INTO slots VALUES(?,?,?,?,?,?,?,?,?)',(ident,i,arm,rnd,'pending',None,None,None,None))
 db.commit();db.close();(LIVE/'slot_order.json').write_text(json.dumps(slots,indent=2)+'\n');return packages
def claim(s):
 db=sqlite3.connect(LIVE/'slots.sqlite',timeout=30,isolation_level=None);db.execute('BEGIN IMMEDIATE');cur=db.execute("UPDATE slots SET state='claimed',started=? WHERE id=? AND state='pending'",(time.time(),s['id']));db.commit();db.close();return cur.rowcount==1
def run_cli(s,pkg,d,w):
 conf=d/'cli';conf.mkdir();shutil.copy2(AUTH,conf/'auth.json');shutil.copy2(CONFIG,conf/'config.toml');cd=CLI.parent;b=['/usr/bin/bwrap','--die-with-parent','--new-session','--clearenv','--ro-bind','/usr','/usr','--ro-bind','/lib','/lib','--ro-bind','/lib64','/lib64','--ro-bind','/etc','/etc','--proc','/proc','--dev','/dev','--dir','/home','--dir','/home/lzl','--ro-bind','/home/lzl/anaconda3','/home/lzl/anaconda3','--dir','/home/lzl/.codex','--dir','/home/lzl/.codex/packages','--dir','/home/lzl/.codex/packages/standalone','--ro-bind',str(cd),str(cd),'--dir','/session','--dir','/session/codex','--ro-bind',str(conf/'auth.json'),'/session/codex/auth.json','--ro-bind',str(conf/'config.toml'),'/session/codex/config.toml','--bind',str(w),'/work','--chdir','/work','--setenv','HOME','/session','--setenv','CODEX_HOME','/session/codex','--setenv','PATH','/home/lzl/anaconda3/bin:/usr/bin:/bin']
 for k,v in os.environ.items():
  if k.lower() in ('http_proxy','https_proxy','all_proxy','no_proxy'):b+=['--setenv',k,v]
 cmd=b+[str(CLI),'exec','--skip-git-repo-check','--model','gpt-6-luna','-c','model_reasoning_effort="high"','--sandbox','danger-full-access','--cd','/work','--json','-']
 with (d/'session.jsonl').open('wb') as log:return subprocess.run(cmd,input=b'Read TASK.md and edit only /work/output.xlsx.',stdout=log,stderr=subprocess.STDOUT,timeout=900).returncode
def grade(s,p,d,w):
 out,errs=lo(w/'output.xlsx',d/'recalc',d/'lo_profile');m=p['manifest'];sheet,cell=p['target'].split('!');actual=load_workbook(out,data_only=False)[sheet][cell].value; repaired=canon(actual)==canon(p['formula']); gold=load_workbook(p['source'],data_only=False); got=load_workbook(out,data_only=False);changes=[]; total=0
 for ws in gold:
  for row in ws.iter_rows():
   for c in row:
    total+=1
    if ws.title==sheet and c.coordinate==cell:continue
    if got[ws.title][c.coordinate].value!=c.value:changes.append(f'{ws.title}!{c.coordinate}')
 driver_sheet,driver_cell=p['driver'].split('!'); baseval=load_workbook(out,data_only=True)[driver_sheet][driver_cell].value; cf=d/'upstream_xml_counterfactual.xlsx';shutil.copy2(out,cf);set_input(cf,driver_sheet,driver_cell,baseval+37);clear_cache(cf);cfo,ce=lo(cf,d/'counterfactual_recalc',d/'counterfactual_profile'); cv=load_workbook(cfo,data_only=True)[sheet][cell].value
 return {'target':p['target'],'gold_formula':p['formula'],'returned_formula':actual,'target_repaired':repaired,'strict_all_cells':repaired and not changes and not errs,'non_target_changed_cells':len(changes),'non_target_change_rate':len(changes)/max(1,total-1),'healthy_lo_errors':errs,'upstream_xml':{'driver':p['driver'],'baseline':load_workbook(out,data_only=True)[sheet][cell].value,'perturbed':cv,'propagated':cv!=load_workbook(out,data_only=True)[sheet][cell].value and not ce,'errors':ce}}
def one(s,packages):
 global bad_streak
 if not claim(s):return {'id':s['id'],'error':'claim lost'}
 p=packages[(s['topic_id'],s['arm'])];d=LIVE/s['id'];w=d/'work';w.mkdir(parents=True);shutil.copy2(p['input'],w/'output.xlsx');shutil.copy2(LIVE/'packages'/f'topic_{s["topic_id"]}'/s['arm']/'TASK.md',w/'TASK.md');rc=-1;err=None;result={}
 try:rc=run_cli(s,p,d,w);result=grade(s,p,d,w) if rc==0 else {}
 except Exception as e:err=type(e).__name__+': '+str(e)[:350]
 result={**s,'model':'gpt-6-luna','effort':'high','cli_rc':rc,'error':err,**result};(d/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 with LOCK:
  bad_streak=0 if rc==0 else bad_streak+1
  if bad_streak>=3:STOP.set()
 db=sqlite3.connect(LIVE/'slots.sqlite');db.execute('UPDATE slots SET state=?,finished=?,rc=?,error=? WHERE id=?',('done' if rc==0 else 'error',time.time(),rc,err,s['id']));db.commit();db.close();return result
def report():
 rr=[json.loads(p.read_text()) for p in LIVE.glob('T*/result.json')]; lines=['# Enterprise formula_identity validation','', '| Topic | Arm | n | Target repair | Strict pass | Non-target edits | Upstream propagation |','|---|---|---:|---:|---:|---:|---:|']
 for tid in (1,2):
  topic=json.loads((LIVE/'preflight.json').read_text())['topics'][str(tid)]['topic']
  for arm in ('plain_number','const_formula'):
   x=[r for r in rr if r.get('topic_id')==tid and r.get('arm')==arm];n=len(x);fix=sum(bool(r.get('target_repaired')) for r in x);strict=sum(bool(r.get('strict_all_cells')) for r in x);edits=sum(r.get('non_target_changed_cells',0) or 0 for r in x);prop=sum(bool(r.get('upstream_xml',{}).get('propagated')) for r in x)
   lines.append(f'| {topic} | {arm} | {n} | {fix}/{n} ({fix/max(1,n):.1%}) | {strict}/{n} ({strict/max(1,n):.1%}) | {edits} | {prop}/{n} ({prop/max(1,n):.1%}) |')
 lines+=['',f'Slots complete: {len(rr)}/12; three repeats per arm; `gpt-6-luna` high; paired tasks byte-identical.','']
 (LIVE/'summary.md').write_text('\n'.join(lines));(LIVE/'triage.md').write_text('# Triage\n\n'+'\n'.join(f"- {r['id']} topic {r.get('topic_id')} {r.get('arm')} r{r.get('round')}: rc={r.get('cli_rc')}, repaired={r.get('target_repaired')}, strict={r.get('strict_all_cells')}, non-target={r.get('non_target_changed_cells')}, propagation={r.get('upstream_xml',{}).get('propagated')}, error={r.get('error')}" for r in rr)+'\n')
def main():
 packages=setup();slots=json.loads((LIVE/'slot_order.json').read_text())
 with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
  fs={ex.submit(one,s,packages):s for s in slots}
  for f in concurrent.futures.as_completed(fs):
   x=f.result();print(json.dumps(x,ensure_ascii=False),flush=True)
   if STOP.is_set():
    for q in fs:
     if not q.done():q.cancel()
 report()
if __name__=='__main__':main()
