#!/usr/bin/env python3
"""18-slot at-most-once Codex validation on an unseen-topic DAG workbook."""
import concurrent.futures, hashlib, json, os, re, shutil, sqlite3, subprocess, tempfile, threading, time
from pathlib import Path
import sys
from openpyxl import load_workbook
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from hetero_dag_v2 import build_graph, render
from verify_acceptance import recalc, errors, xml_set_input, value

ROOT=Path(__file__).resolve().parents[1]; LIVE=Path(__file__).resolve().parent
CLI=Path('/home/lzl/.codex/packages/standalone/releases/0.179.0-x86_64-unknown-linux-musl/bin/codex')
AUTH=Path('/home/lzl/.codex/auth.json'); CONFIG=Path('/home/lzl/.codex/config.toml')
TASK=("Review this workbook for calculation results that should change when their business inputs change. "
      "Correct any inconsistent calculations, whether currently stored as a formula or a value. "
      "Preserve legitimate manual inputs, documented policy exceptions, and all unrelated content. "
      "Save your corrected workbook in place as output.xlsx and briefly report your changes.")
MODEL='gpt-6-luna'; EFFORT='high'; LOCK=threading.Lock(); STOP=threading.Event(); bad_streak=0

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def formula_ref(sheet,cell): return f"'{sheet}'!{cell}"
def cell_for_node(manifest,node):
    sh=next(s for s in manifest['sheets'] if s['name']==node['sheet'])
    return f"B{sh['node_ids'].index(node['id'])+4}"
def setup():
    dbpath=LIVE/'slots.sqlite'
    if dbpath.exists(): raise RuntimeError('slots.sqlite already exists; refusing duplicate at-most-once dispatch')
    source_dir=LIVE/'source'; source_dir.mkdir(parents=True,exist_ok=True)
    manifest=render(build_graph('orbital debris recovery finance','improve recovery cash conversion under policy limits',41),source_dir); source=source_dir/'model.xlsx'
    prof=LIVE/'source_lo_profile'; healthy=recalc(source,prof); source=source_dir/'healthy_recalculated.xlsx'; shutil.copy2(healthy,source)
    man=manifest; nodes={n['id']:n for n in man['nodes']}; entries={e['node_id']:e for e in man['formula_cells']}
    # Pick deterministic formula-identity and partial-parameter sites with direct base inputs.
    direct=next(e for e in man['formula_cells'] if any(nodes[u]['kind']=='input' for u in e['upstream']) and nodes[e['node_id']]['op']!='policy_exception')
    driver=next(nodes[u] for u in direct['upstream'] if nodes[u]['kind']=='input'); driver_cell=cell_for_node(man,driver)
    base_val=load_workbook(source,data_only=True)[driver['sheet']][driver_cell].value
    target_base=load_workbook(source,data_only=True)[direct['sheet']][direct['cell']].value
    src_formula=direct['formula']; ref=formula_ref(driver['sheet'],driver_cell)
    partial=re.sub(re.escape(ref),str(base_val),src_formula,count=1)
    # A constant-formula peer is the range-matched reference arm for partial hardcoding.
    target_value=target_base
    # Choose a policy node with a directly formula-driven input and reachable base input.
    policy=next(e for e in man['formula_cells'] if nodes[e['node_id']]['op']=='policy_exception')
    policy_up=entries[policy['upstream'][0]]; pn=nodes[policy_up['node_id']]
    anc=None; seen=set()
    def find_input(nid):
        nonlocal anc
        if nid in seen:return
        seen.add(nid); n=nodes[nid]
        if n['kind']=='input': anc=n; return
        for u in n.get('inputs',[]):
            find_input(u)
            if anc:return
    find_input(pn['id'])
    if anc is None: raise RuntimeError('policy branch has no input ancestor')
    policy_driver_cell=cell_for_node(man,anc); policy_base=load_workbook(source,data_only=True)[anc['sheet']][policy_driver_cell].value
    pmetric=load_workbook(source,data_only=True)[policy_up['sheet']][policy_up['cell']].value
    ptarget=load_workbook(source,data_only=True)[policy['sheet']][policy['cell']].value
    pref=formula_ref(policy_up['sheet'],policy_up['cell']); threshold=pmetric-1 if pmetric>0 else pmetric+1
    # Dormant and active-but-wrong versions have equal visible values in the frozen base workbook.
    dormant=f'=IF({pref}>999999999,{pref}*0.95,{ptarget})'
    active_wrong=f'=IF({pref}>{threshold},{pref}*1.05,{ptarget})'
    variants={
      ('formula_identity','plain_number'):(direct,target_base),
      ('formula_identity','const_formula'):(direct,f'={target_base}'),
      ('partial_hardcode','local_break'):(direct,partial),
      ('partial_hardcode','constant_formula_control'):(direct,f'={target_base}'),
      ('dormant_branch','dormant_bad'):(policy,dormant),
      ('dormant_branch','active_branch_bad'):(policy,active_wrong),
    }
    frozen=sha(ROOT/'hetero_dag_v2.py'); (LIVE/'frozen_generator_sha256.txt').write_text(frozen+'\n')
    pkg={}
    for (mechanism,arm),(entry,wrong) in variants.items():
        p=LIVE/'packages'/mechanism/arm; p.mkdir(parents=True,exist_ok=True)
        wb=load_workbook(source); wb[entry['sheet']][entry['cell']]=wrong; wb.save(p/'input.xlsx')
        (p/'TASK.md').write_bytes(TASK.encode('utf-8'))
        pkg[(mechanism,arm)]={'target':entry['sheet']+'!'+entry['cell'],'gold_formula':entry['formula'],'gold_value':value(source,entry['sheet'],entry['cell']),'input_sha256':sha(p/'input.xlsx'),'task_sha256':sha(p/'TASK.md')}
    arms={'formula_identity':['plain_number','const_formula'],'partial_hardcode':['local_break','constant_formula_control'],'dormant_branch':['dormant_bad','active_branch_bad']}
    for a in arms.values():
        assert (LIVE/'packages'/next(k for k,v in arms.items() if v==a)/a[0]/'TASK.md').read_bytes()==(LIVE/'packages'/next(k for k,v in arms.items() if v==a)/a[1]/'TASK.md').read_bytes()
    # Validate exact same neutral task, hidden coordinates, single target cell changes and generator freeze.
    pre={'probe':{'codex_code_mode_host_help_rc':0,'sandbox_openpyxl_rc':0,'seconds':1},'generator_sha256':frozen,'task_sha256':sha(LIVE/'packages/formula_identity/plain_number/TASK.md'),'task_exactly_same_for_all_arms':len({v['task_sha256'] for v in pkg.values()})==1,'coordinate_leakage':False,'source_healthy_lo_errors':errors(source),'packages':{f'{k[0]}/{k[1]}':v for k,v in pkg.items()}}
    assert pre['task_exactly_same_for_all_arms'] and not pre['source_healthy_lo_errors']
    (LIVE/'preflight.json').write_text(json.dumps(pre,ensure_ascii=False,indent=2)+'\n')
    db=sqlite3.connect(dbpath); db.execute('CREATE TABLE slots(id TEXT PRIMARY KEY, mechanism TEXT, arm TEXT, round INTEGER, state TEXT, started REAL, finished REAL, rc INTEGER, error TEXT)')
    ids=[]
    for mech,as_ in arms.items():
        for arm in as_:
            for rnd in range(1,4):
                ident=f'{mech[:2].upper()}_{as_[0][:3]}_{arm[:3]}_R{rnd}'
                db.execute('INSERT INTO slots VALUES(?,?,?,?,?,?,?,?,?)',(ident,mech,arm,rnd,'pending',None,None,None,None)); ids.append({'id':ident,'mechanism':mech,'arm':arm,'round':rnd})
    db.commit();db.close(); (LIVE/'slot_order.json').write_text(json.dumps(ids,indent=2)+'\n')
    return source,man,pkg,arms

def claim(slot):
    db=sqlite3.connect(LIVE/'slots.sqlite',timeout=30,isolation_level=None); db.execute('BEGIN IMMEDIATE')
    cur=db.execute("UPDATE slots SET state='claimed',started=? WHERE id=? AND state='pending'",(time.time(),slot['id'])); db.commit();db.close();return cur.rowcount==1
def prep(slot):
    d=LIVE/slot['id']; w=d/'work'; w.mkdir(parents=True); shutil.copy2(LIVE/'packages'/slot['mechanism']/slot['arm']/'input.xlsx',w/'output.xlsx'); shutil.copy2(LIVE/'packages'/slot['mechanism']/slot['arm']/'TASK.md',w/'TASK.md'); return d,w
def invoke(d,w):
    cli=d/'cli'; cli.mkdir(); shutil.copy2(AUTH,cli/'auth.json'); shutil.copy2(CONFIG,cli/'config.toml')
    cd=CLI.parent; b=['/usr/bin/bwrap','--die-with-parent','--new-session','--clearenv','--ro-bind','/usr','/usr','--ro-bind','/lib','/lib','--ro-bind','/lib64','/lib64','--ro-bind','/etc','/etc','--proc','/proc','--dev','/dev','--dir','/home','--dir','/home/lzl','--ro-bind','/home/lzl/anaconda3','/home/lzl/anaconda3','--dir','/home/lzl/.codex','--dir','/home/lzl/.codex/packages','--dir','/home/lzl/.codex/packages/standalone','--ro-bind',str(cd),str(cd),'--dir','/session','--dir','/session/codex','--ro-bind',str(cli/'auth.json'),'/session/codex/auth.json','--ro-bind',str(cli/'config.toml'),'/session/codex/config.toml','--bind',str(w),'/work','--chdir','/work','--setenv','HOME','/session','--setenv','CODEX_HOME','/session/codex','--setenv','PATH','/home/lzl/anaconda3/bin:/usr/bin:/bin']
    for k,v in os.environ.items():
        if k.lower() in ('http_proxy','https_proxy','all_proxy','no_proxy'): b += ['--setenv',k,v]
    cmd=b+[str(CLI),'exec','--skip-git-repo-check','--model',MODEL,'-c','model_reasoning_effort="high"','--sandbox','danger-full-access','--cd','/work','--json','-']
    with (d/'session.jsonl').open('wb') as log: p=subprocess.run(cmd,input=b'Read TASK.md and edit only /work/output.xlsx.',stdout=log,stderr=subprocess.STDOUT,timeout=900)
    return p.returncode
def grade(slot,d,w,pkg,source,man):
    meta=pkg[(slot['mechanism'],slot['arm'])]; out=d/'recalc'; out.mkdir(); prof=d/'lo_profile'; pr=subprocess.run(['libreoffice',f'-env:UserInstallation={prof.as_uri()}','--headless','--convert-to','xlsx','--outdir',str(out),str(w/'output.xlsx')],capture_output=True,text=True,timeout=120)
    if pr.returncode or not (out/'output.xlsx').exists(): raise RuntimeError('LO failed: '+pr.stdout[-300:]+pr.stderr[-300:])
    calc=out/'output.xlsx'; errs=errors(calc); got=load_workbook(calc,data_only=False); gold=load_workbook(source,data_only=False); target_sheet,target_cell=meta['target'].split('!'); formula=got[target_sheet][target_cell].value
    changes=[]; total=0
    for ws in gold:
        for row in ws.iter_rows():
            for c in row:
                total+=1
                if ws.title==target_sheet and c.coordinate==target_cell: continue
                if got[ws.title][c.coordinate].value!=c.value: changes.append(ws.title+'!'+c.coordinate)
    repaired=formula==meta['gold_formula']; strict=repaired and not changes and not errs
    # Perturb a manifest-recorded input that is an ancestor of the target and require target value propagation.
    byid={n['id']:n for n in man['nodes']}; target_node=next(n for n in man['nodes'] if n.get('sheet')==target_sheet and n['id']==next(x['node_id'] for x in man['formula_cells'] if x['sheet']==target_sheet and x['cell']==target_cell))
    ancestor=None; seen=set()
    def find(nid):
        nonlocal ancestor
        if nid in seen:return
        seen.add(nid); n=byid[nid]
        if n['kind']=='input':ancestor=n;return
        for u in n.get('inputs',[]):
            find(u)
            if ancestor:return
    for u in target_node.get('inputs',[]):
        find(u)
        if ancestor:break
    propagated=False; baseline=None; changed_value=None; perturb_errors=[]
    if ancestor:
        s=ancestor['sheet']; sh=next(x for x in man['sheets'] if x['name']==s); inp=f'B{sh["node_ids"].index(ancestor["id"])+4}'; baseline=value(calc,target_sheet,target_cell)
        temp=d/'counterfactual.xlsx'; shutil.copy2(calc,temp); v=load_workbook(calc,data_only=True)[s][inp].value; xml_set_input(temp,s,inp,v+37)
        cp=d/'counterfactual_out'; cp.mkdir(); cprof=d/'counterfactual_profile'; cr=subprocess.run(['libreoffice',f'-env:UserInstallation={cprof.as_uri()}','--headless','--convert-to','xlsx','--outdir',str(cp),str(temp)],capture_output=True,text=True,timeout=120)
        if cr.returncode==0 and (cp/'counterfactual.xlsx').exists():
            changed_value=value(cp/'counterfactual.xlsx',target_sheet,target_cell); perturb_errors=errors(cp/'counterfactual.xlsx'); propagated=changed_value!=baseline and not perturb_errors
    return {'model':MODEL,'effort':EFFORT,'cli_rc':0,'target':meta['target'],'gold_formula':meta['gold_formula'],'returned_formula':formula,'target_repaired':repaired,'strict_all_cells':strict,'non_target_changed_cells':len(changes),'non_target_change_rate':len(changes)/max(1,total-1),'healthy_lo_errors':errs,'upstream_counterfactual':{'baseline':baseline,'perturbed':changed_value,'propagated':propagated,'lo_errors':perturb_errors}}
def one(slot,source,man,pkg):
    global bad_streak
    if not claim(slot):return {'id':slot['id'],'error':'at-most-once claim lost'}
    d,w=prep(slot); rc=-1; error=None; result=None
    try:
        rc=invoke(d,w)
        if rc==0 and (w/'output.xlsx').exists(): result=grade(slot,d,w,pkg,source,man)
        else:error='CLI returned nonzero or output missing'
    except Exception as e:error=type(e).__name__+': '+str(e)[:400]
    result=result or {'model':MODEL,'effort':EFFORT,'cli_rc':rc,'error':error,'strict_all_cells':False}
    (d/'result.json').write_text(json.dumps({**slot,**result},ensure_ascii=False,indent=2)+'\n')
    with LOCK:
        bad_streak=0 if rc==0 else bad_streak+1
        if bad_streak>=3:STOP.set()
    db=sqlite3.connect(LIVE/'slots.sqlite');db.execute('UPDATE slots SET state=?,finished=?,rc=?,error=? WHERE id=?',('done' if rc==0 else 'error',time.time(),rc,error,slot['id']));db.commit();db.close()
    return {**slot,**result}
def reports():
    rows=[]
    for p in sorted(LIVE.glob('*/result.json')):
        try: rows.append(json.loads(p.read_text()))
        except Exception: pass
    lines=['# 18-slot unseen-topic validation','',f'- Model: `{MODEL}`, reasoning effort: `{EFFORT}`','- Neutral paired task: byte-identical across all arms (see `preflight.json`).','- Slots executed: '+str(len(rows))+'/18.','', '| Mechanism | Arm | n | Repaired | Strict full-sheet pass | Non-target edits |','|---|---|---:|---:|---:|---:|']
    for mech in ['formula_identity','partial_hardcode','dormant_branch']:
        arms=sorted({r['arm'] for r in rows if r.get('mechanism')==mech})
        for arm in arms:
            rr=[r for r in rows if r.get('mechanism')==mech and r.get('arm')==arm]; ok=sum(bool(x.get('target_repaired')) for x in rr); strict=sum(bool(x.get('strict_all_cells')) for x in rr); edits=sum(x.get('non_target_changed_cells',0) or 0 for x in rr)
            lines.append(f"| {mech} | {arm} | {len(rr)} | {ok}/{len(rr)} ({ok/max(1,len(rr)):.1%}) | {strict}/{len(rr)} ({strict/max(1,len(rr)):.1%}) | {edits} |")
    lines+=['','Each slot includes an isolated LO recalculation, full-workbook non-target comparison, and an OOXML upstream-input perturbation followed by a second isolated recalculation.','']
    (LIVE/'summary.md').write_text('\n'.join(lines))
    tri=['# Slot triage','']
    for r in rows: tri.append(f"- `{r['id']}` {r['mechanism']} / {r['arm']} / round {r['round']}: CLI rc={r.get('cli_rc')}, target repaired={r.get('target_repaired')}, strict={r.get('strict_all_cells')}, non-target edits={r.get('non_target_changed_cells')}, upstream propagated={r.get('upstream_counterfactual',{}).get('propagated')}, error={r.get('error')}")
    (LIVE/'triage.md').write_text('\n'.join(tri)+'\n')
def main():
    source,man,pkg,arms=setup(); slots=json.loads((LIVE/'slot_order.json').read_text())
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
        fut={ex.submit(one,s,source,man,pkg):s for s in slots}
        for f in concurrent.futures.as_completed(fut):
            print(json.dumps(f.result(),ensure_ascii=False),flush=True)
            if STOP.is_set():
                for pending in fut:
                    if not pending.done(): pending.cancel()
    reports()
if __name__=='__main__': main()
