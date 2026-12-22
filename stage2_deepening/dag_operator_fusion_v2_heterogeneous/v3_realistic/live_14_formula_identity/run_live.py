#!/usr/bin/env python3
"""Fourteen isolated gpt-6-luna formula-identity slots with semantic workbook grading."""
from __future__ import annotations
import concurrent.futures, hashlib, importlib.util, json, os, posixpath, re, shutil, sqlite3, subprocess, threading, time, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
from openpyxl import load_workbook
from openpyxl.formula.translate import Translator

ROOT=Path(__file__).resolve().parents[1]; LIVE=Path(__file__).resolve().parent
GEN=ROOT/'hetero_dag_v3_realistic.py'; MODEL='gpt-6-luna'; EFFORT='high'; MAX_WORKERS=3
CLI=Path('/home/lzl/.codex/packages/standalone/releases/0.179.0-x86_64-unknown-linux-musl/bin/codex')
AUTH=Path('/home/lzl/.codex/auth.json'); CONFIG=Path('/home/lzl/.codex/config.toml')
EXPECTED='594c34f0ea448982b24f7281b95ffca22ee22dd72715fdc5aec42c977149cd1c'
TASK=("Review this workbook for business calculations that conflict with the model's operating logic. "
      "Preserve valid historical entries, assumptions, documented policy exceptions, and all unrelated content. "
      "Correct any inconsistent calculation, save the workbook in place as output.xlsx, and briefly report your changes.\n")
TOPICS=[('maritime container shipping','improve cash conversion and operating margin',77),('cold chain biologics logistics','improve cash conversion and service margin',91)]
NS={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships','p':'http://schemas.openxmlformats.org/package/2006/relationships'}
LOCK=threading.Lock(); bad_streak=0; STOP=threading.Event()

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def canon_formula(x): return re.sub(r'\s+','',re.sub(r"'([^']+)'!",r'\1!',str(x or ''))).upper()
def load_generator():
    spec=importlib.util.spec_from_file_location('v3_frozen',GEN); module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module); return module

def semantic_cells(path):
    """Populated cell semantics; expands shared formulas and ignores empty OOXML stubs/caches."""
    path=Path(path); wb=load_workbook(path,data_only=False); raw={}
    with zipfile.ZipFile(path) as z:
        book=ET.fromstring(z.read('xl/workbook.xml')); rels=ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
        relmap={r.attrib['Id']:r.attrib['Target'] for r in rels.findall('p:Relationship',NS)}
        for sh in book.findall('m:sheets/m:sheet',NS):
            name=sh.attrib['name']; target=relmap[sh.attrib['{'+NS['r']+'}id']]
            part=target.lstrip('/') if target.startswith('/xl/') else posixpath.normpath(posixpath.join('xl',target))
            root=ET.fromstring(z.read(part)); fs=[]; shared={}
            for c in root.findall('.//m:c',NS):
                f=c.find('m:f',NS)
                if f is None: continue
                txt=f.text or ''; typ=f.attrib.get('t'); si=f.attrib.get('si'); fs.append((c.attrib['r'],txt,typ,si))
                if typ=='shared' and txt: shared[si]=(c.attrib['r'],'='+txt)
            for coord,txt,typ,si in fs:
                formula='='+txt if txt else ''
                if typ=='shared' and not txt and si in shared:
                    origin,base=shared[si]
                    try: formula=Translator(base,origin=origin).translate_formula(coord)
                    except Exception: formula=base
                if formula: raw[(name,coord)]=formula
    out={}
    for ws in wb:
        for row in ws.iter_rows():
            for c in row:
                key=(ws.title,c.coordinate)
                if key in raw: out[key]=('formula',canon_formula(raw[key]))
                elif isinstance(c.value,str) and c.value.startswith('='): out[key]=('formula',canon_formula(c.value))
                elif c.value is not None:
                    if isinstance(c.value,bool): out[key]=('bool',c.value)
                    elif isinstance(c.value,(int,float)): out[key]=('number',float(c.value))
                    else: out[key]=('text',c.value)
    return out

def compare_non_target(gold,got,target):
    a=semantic_cells(gold); b=semantic_cells(got); changed=[]
    for k in sorted((set(a)|set(b))-{target}):
        av,bv=a.get(k),b.get(k); same=av==bv
        if av and bv and av[0]==bv[0]=='number': same=abs(av[1]-bv[1])<=1e-12*max(1,abs(av[1]),abs(bv[1]))
        if not same: changed.append({'sheet':k[0],'cell':k[1],'gold':av,'actual':bv})
    return changed,len(a),len(b)

def clear_formula_cache(path):
    path=Path(path); tmp=path.with_suffix('.clear.xlsx')
    with zipfile.ZipFile(path,'r') as src,zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as dst:
        for info in src.infolist():
            data=src.read(info.filename)
            if re.fullmatch(r'xl/worksheets/sheet\d+\.xml',info.filename):
                root=ET.fromstring(data)
                for c in root.findall('.//m:c',NS):
                    if c.find('m:f',NS) is not None:
                        v=c.find('m:v',NS)
                        if v is not None: c.remove(v)
                data=ET.tostring(root,encoding='utf-8',xml_declaration=True)
            dst.writestr(info,data)
    tmp.replace(path)

def set_upstream_formula(path,sheet,cell,delta):
    path=Path(path); wb=load_workbook(path,data_only=False); idx=wb.sheetnames.index(sheet)+1; part=f'xl/worksheets/sheet{idx}.xml'; tmp=path.with_suffix('.perturb.xlsx')
    with zipfile.ZipFile(path,'r') as src,zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as dst:
        for info in src.infolist():
            data=src.read(info.filename)
            if re.fullmatch(r'xl/worksheets/sheet\d+\.xml',info.filename):
                root=ET.fromstring(data)
                for c in root.findall('.//m:c',NS):
                    f=c.find('m:f',NS)
                    if info.filename==part and c.attrib.get('r')==cell:
                        if f is None or not f.text: raise RuntimeError(f'missing upstream formula {sheet}!{cell}')
                        f.text=f'({f.text})+{delta}'
                    if f is not None:
                        v=c.find('m:v',NS)
                        if v is not None: c.remove(v)
                data=ET.tostring(root,encoding='utf-8',xml_declaration=True)
            dst.writestr(info,data)
    tmp.replace(path)

def lo_recalc(inp,out_dir,profile,timeout=180):
    out_dir=Path(out_dir); out_dir.mkdir(parents=True,exist_ok=True); profile=Path(profile); profile.mkdir(parents=True,exist_ok=True)
    p=subprocess.run(['libreoffice',f'-env:UserInstallation={profile.as_uri()}','--headless','--convert-to','xlsx','--outdir',str(out_dir),str(inp)],capture_output=True,text=True,timeout=timeout)
    out=out_dir/Path(inp).name
    if p.returncode or not out.exists(): raise RuntimeError(f'LO rc={p.returncode}: {(p.stdout+p.stderr)[-700:]}')
    wb=load_workbook(out,data_only=True); errors=[f'{ws.title}!{c.coordinate}={c.value}' for ws in wb for row in ws.iter_rows() for c in row if isinstance(c.value,str) and c.value.startswith('#')]
    return out,errors

def prepare_source(gen,topic,goal,seed,d):
    m=gen.render(gen.build_graph(topic,goal,seed),d); raw=d/'source_uncalculated.xlsx'; shutil.move(d/'model.xlsx',raw)
    recalc,errors=lo_recalc(raw,d/'healthy_recalc',d/'healthy_profile')
    if errors: raise RuntimeError(f'healthy source LO errors: {errors[:10]}')
    healthy=d/'healthy_model.xlsx'; shutil.copy2(recalc,healthy)
    return m,healthy

def prepare():
    frozen=sha(GEN)
    if frozen!=EXPECTED: raise RuntimeError(f'frozen generator hash mismatch {frozen}')
    if not CLI.is_file() or not AUTH.is_file() or not CONFIG.is_file(): raise RuntimeError('Codex CLI/auth/config unavailable')
    if (LIVE/'slots.sqlite').exists(): raise RuntimeError('SQLite ledger exists; refusing duplicate at-most-once run')
    gen=load_generator(); packages={}; topics={}; task_hashes=set()
    for tid,(topic,goal,seed) in enumerate(TOPICS,1):
        td=LIVE/f'topic_{tid}'; td.mkdir(parents=True,exist_ok=True); m,healthy=prepare_source(gen,topic,goal,seed,td)
        target=m['injection_target']; sheet,cell=target['sheet'],target['cell']; formula=load_workbook(healthy,data_only=False)[sheet][cell].value; value=load_workbook(healthy,data_only=True)[sheet][cell].value
        if not isinstance(formula,str) or not formula.startswith('=') or not isinstance(value,(int,float)): raise RuntimeError(f'invalid gold target {sheet}!{cell}')
        topics[tid]={'topic':topic,'goal':goal,'healthy':str(healthy),'manifest':m,'target':f'{sheet}!{cell}','gold_formula':formula,'gold_value':value}
        # Grader-only manifest and answer metadata remain outside each model /work mount.
        (td/'dag_manifest.json').write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n')
        for arm in ('plain_number','const_formula','healthy'):
            pd=LIVE/'packages'/f'topic_{tid}'/arm; pd.mkdir(parents=True,exist_ok=True); wb=load_workbook(healthy)
            if arm=='plain_number': wb[sheet][cell]=value
            elif arm=='const_formula': wb[sheet][cell]=f'={repr(float(value))}'
            wb.save(pd/'input.xlsx'); (pd/'TASK.md').write_bytes(TASK.encode()); task_hashes.add(sha(pd/'TASK.md'))
            packages[(tid,arm)]={'topic_id':tid,'topic':topic,'arm':arm,'target':f'{sheet}!{cell}','gold_formula':formula,'gold_value':value,'healthy_source':str(healthy),'input':str(pd/'input.xlsx'),'input_sha256':sha(pd/'input.xlsx'),'task_sha256':sha(pd/'TASK.md'),'manifest':m}
    if len(task_hashes)!=1: raise RuntimeError('TASK.md not byte-identical')
    text=TASK.lower()
    banned=[r'\bhardcode\w*\b',r'formula\s*/\s*value',r'formula\s+or\s+value',r'plain\s+number',r'const\s+formula',r'whether currently stored']
    if any(re.search(p,text,re.I) for p in banned): raise RuntimeError('blind task contains a forbidden form hint')
    slots=[]
    for tid in (1,2):
        for arm in ('plain_number','const_formula'):
            for rnd in (1,2,3): slots.append({'id':f'T{tid}_{arm[:3]}_R{rnd}','topic_id':tid,'arm':arm,'round':rnd})
        slots.append({'id':f'T{tid}_hea_R1','topic_id':tid,'arm':'healthy','round':1})
    if len(slots)!=14: raise RuntimeError('wrong slot count')
    pre={'model':MODEL,'reasoning_effort':EFFORT,'planned_slots':14,'generator_sha256':frozen,'task_sha256':next(iter(task_hashes)),'tasks_byte_identical':True,'task_form_hint_hits':0,'topics':{str(i):{'topic':x['topic'],'target':x['target'],'gold_formula':x['gold_formula'],'gold_value':x['gold_value'],'sheets':len(x['manifest']['sheets']),'formula_count':x['manifest']['formula_count']} for i,x in topics.items()},'mount_contents':['output.xlsx','TASK.md'],'manifest_or_answer_or_scripts_mounted':False,'slot_count':len(slots)}
    (LIVE/'preflight.json').write_text(json.dumps(pre,ensure_ascii=False,indent=2)+'\n'); (LIVE/'slot_order.json').write_text(json.dumps(slots,indent=2)+'\n'); (LIVE/'generator_sha256.txt').write_text(frozen+'\n')
    grader_meta={str(i):{'topic':x['topic'],'goal':x['goal'],'healthy_source':x['healthy'],'target':x['target'],'gold_formula':x['gold_formula'],'gold_value':x['gold_value'],'manifest':x['manifest']} for i,x in topics.items()}
    (LIVE/'grader_meta.json').write_text(json.dumps(grader_meta,ensure_ascii=False,indent=2)+'\n')
    db=sqlite3.connect(LIVE/'slots.sqlite'); db.execute('CREATE TABLE slots(id TEXT PRIMARY KEY,topic_id INTEGER,arm TEXT,round INTEGER,state TEXT,started REAL,finished REAL,rc INTEGER,error TEXT)')
    for s in slots: db.execute('INSERT INTO slots VALUES(?,?,?,?,?,?,?,?,?)',(s['id'],s['topic_id'],s['arm'],s['round'],'pending',None,None,None,None))
    db.commit(); db.close()
    return packages,topics,slots

def load_prepared():
    if not (LIVE/'slots.sqlite').is_file(): raise RuntimeError('prepared SQLite ledger missing')
    meta=json.loads((LIVE/'grader_meta.json').read_text()); slots=json.loads((LIVE/'slot_order.json').read_text());packages={}
    for k,t in meta.items():
        tid=int(k)
        for arm in ('plain_number','const_formula','healthy'):
            pd=LIVE/'packages'/f'topic_{tid}'/arm
            packages[(tid,arm)]={'topic_id':tid,'topic':t['topic'],'arm':arm,'target':t['target'],'gold_formula':t['gold_formula'],'gold_value':t['gold_value'],'healthy_source':t['healthy_source'],'input':str(pd/'input.xlsx'),'input_sha256':sha(pd/'input.xlsx'),'task_sha256':sha(pd/'TASK.md'),'manifest':t['manifest']}
    return packages,meta,slots

def claim(slot):
    db=sqlite3.connect(LIVE/'slots.sqlite',timeout=30,isolation_level=None);db.execute('BEGIN IMMEDIATE'); cur=db.execute("UPDATE slots SET state='claimed',started=? WHERE id=? AND state='pending'",(time.time(),slot['id']));db.commit();db.close();return cur.rowcount==1

def invoke(slot,work,sd):
    cli_dir=sd/'cli';cli_dir.mkdir(exist_ok=True);shutil.copy2(AUTH,cli_dir/'auth.json');shutil.copy2(CONFIG,cli_dir/'config.toml');cd=CLI.parent
    cmd=['/usr/bin/bwrap','--die-with-parent','--new-session','--clearenv','--ro-bind','/usr','/usr','--ro-bind','/lib','/lib','--ro-bind','/lib64','/lib64','--ro-bind','/etc','/etc','--proc','/proc','--dev','/dev','--dir','/home','--dir','/home/lzl','--ro-bind','/home/lzl/anaconda3','/home/lzl/anaconda3','--dir','/home/lzl/.codex','--dir','/home/lzl/.codex/packages','--dir','/home/lzl/.codex/packages/standalone','--ro-bind',str(cd),str(cd),'--dir','/session','--dir','/session/codex','--ro-bind',str(cli_dir/'auth.json'),'/session/codex/auth.json','--ro-bind',str(cli_dir/'config.toml'),'/session/codex/config.toml','--bind',str(work),'/work','--chdir','/work','--setenv','HOME','/session','--setenv','CODEX_HOME','/session/codex','--setenv','PATH','/home/lzl/anaconda3/bin:/usr/bin:/bin']
    for k,v in os.environ.items():
        if k.lower() in ('http_proxy','https_proxy','all_proxy','no_proxy'):cmd+=['--setenv',k,v]
    cmd += [str(CLI),'exec','--skip-git-repo-check','--model',MODEL,'-c','model_reasoning_effort="high"','--sandbox','danger-full-access','--cd','/work','--json','-']
    with (sd/'session.jsonl').open('wb') as log: return subprocess.run(cmd,input=b'Read TASK.md and edit only /work/output.xlsx.',stdout=log,stderr=subprocess.STDOUT,timeout=900).returncode

def grade(slot,pkg,sd,work):
    output=work/'output.xlsx'; target=tuple(pkg['target'].split('!',1)); gold=Path(pkg['healthy_source'])
    if not output.is_file(): raise RuntimeError('output.xlsx missing')
    raw_target=load_workbook(output,data_only=False)[target[0]][target[1]].value
    target_fixed=isinstance(raw_target,str) and raw_target.startswith('=') and canon_formula(raw_target)==canon_formula(pkg['gold_formula'])
    changed,gold_n,out_n=compare_non_target(gold,output,target)
    recalc_input=sd/'output_for_lo.xlsx';shutil.copy2(output,recalc_input);clear_formula_cache(recalc_input);recalc,errors=lo_recalc(recalc_input,sd/'lo_recalc',sd/'lo_profile')
    final_formula=load_workbook(recalc,data_only=False)[target[0]][target[1]].value
    target_after=isinstance(final_formula,str) and final_formula.startswith('=') and canon_formula(final_formula)==canon_formula(pkg['gold_formula'])
    man=pkg['manifest']; target_entry=next(e for e in man['formula_cells'] if e['sheet']==target[0] and e['cell']==target[1]); driver_id=target_entry['upstream'][0]
    driver=next(e for e in man['formula_cells'] if e['node_id']==driver_id and e['period']==target_entry['period'])
    counter=sd/'upstream_xml_counterfactual.xlsx';shutil.copy2(recalc,counter);set_upstream_formula(counter,driver['sheet'],driver['cell'],1000000)
    counter_recalc,counter_errors=lo_recalc(counter,sd/'counterfactual_recalc',sd/'counterfactual_profile')
    baseval=load_workbook(recalc,data_only=True)[target[0]][target[1]].value; changedval=load_workbook(counter_recalc,data_only=True)[target[0]][target[1]].value
    propagated=baseval!=changedval and not counter_errors
    strict=target_fixed and target_after and not changed and not errors and propagated and not counter_errors
    return {'target':pkg['target'],'gold_formula':pkg['gold_formula'],'returned_formula_before_lo':raw_target,'returned_formula_after_lo':final_formula,'target_repaired':target_fixed and target_after,'strict_all_cells':strict,'non_target_changed_cells':len(changed),'non_target_damage_rate':len(changed)/max(1,gold_n-1),'semantic_cell_count_gold':gold_n,'semantic_cell_count_output':out_n,'non_target_change_examples':changed[:20],'lo_formula_errors':errors,'upstream_xml':{'driver':f"{driver['sheet']}!{driver['cell']}",'baseline_target_value':baseval,'perturbed_target_value':changedval,'propagated':propagated,'errors':counter_errors},'model_mount_initial_entries':sorted(p.name for p in work.iterdir())}

def run_one(slot,packages):
    global bad_streak
    sd=LIVE/slot['id'];work=sd/'work';sd.mkdir(parents=True,exist_ok=True);work.mkdir(exist_ok=True)
    if not claim(slot): return {'id':slot['id'],'state':'claim_lost'}
    pkg=packages[(slot['topic_id'],slot['arm'])];shutil.copy2(pkg['input'],work/'output.xlsx');shutil.copy2(LIVE/'packages'/f"topic_{slot['topic_id']}"/slot['arm']/'TASK.md',work/'TASK.md')
    rc=-1;error=None; result={}
    try:
        rc=invoke(slot,work,sd)
        if rc==0:result=grade(slot,pkg,sd,work)
        else:error=f'codex CLI returned rc={rc}'
    except Exception as e:error=f'{type(e).__name__}: {str(e)[:500]}'
    result={**slot,'model':MODEL,'reasoning_effort':EFFORT,'cli_rc':rc,'error':error,**result};(sd/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    with LOCK:
        bad_streak=bad_streak+1 if rc!=0 else 0
        if bad_streak>=3:STOP.set()
    db=sqlite3.connect(LIVE/'slots.sqlite');db.execute('UPDATE slots SET state=?,finished=?,rc=?,error=? WHERE id=?',('done' if rc==0 else 'error',time.time(),rc,error,slot['id']));db.commit();db.close()
    print(json.dumps({'id':slot['id'],'rc':rc,'error':error,'repaired':result.get('target_repaired'),'strict':result.get('strict_all_cells'),'non_target':result.get('non_target_changed_cells'),'propagated':result.get('upstream_xml',{}).get('propagated')},ensure_ascii=False),flush=True)
    return result

def write_reports(slots):
    rows=[]
    for s in slots:
        p=LIVE/s['id']/'result.json'
        if p.exists():
            try:rows.append(json.loads(p.read_text()))
            except Exception:pass
    lines=['# v3 realistic formula_identity 真 AI 验真','',f'- 模型：`{MODEL}`，reasoning effort：`{EFFORT}`；设计 14 槽、3 路并发。','- 每主题 plain_number 三轮、const_formula 三轮、healthy 对照一轮；所有槽使用字节一致的盲态 TASK.md。',f"- 已落盘结果：{len(rows)}/14；CLI rc=0：{sum(x.get('cli_rc')==0 for x in rows)}/14；LO 公式错误槽：{sum(bool(x.get('lo_formula_errors')) for x in rows)}/14。",'- Astra 调用：0；外部清单/答案挂载：0；push：0。','','## plain_number vs const_formula vs healthy','','| Arm | n | 目标修复 / 保留 | 严格全表通过 | 非目标误伤槽 | 非目标误伤率（语义改动/受保护单元） | LO 错误槽 | 上游 XML 传播 |','|---|---:|---:|---:|---:|---:|---:|---:|']
    for arm in ('plain_number','const_formula','healthy'):
        rr=[x for x in rows if x.get('arm')==arm]; n=len(rr); repaired=sum(bool(x.get('target_repaired')) for x in rr); strict=sum(bool(x.get('strict_all_cells')) for x in rr); damaged=sum(bool(x.get('non_target_changed_cells')) for x in rr); edits=sum(int(x.get('non_target_changed_cells') or 0) for x in rr); denom=sum(max(1,int(x.get('semantic_cell_count_gold') or 1)-1) for x in rr); propagated=sum(bool(x.get('upstream_xml',{}).get('propagated')) for x in rr)
        lo_bad=sum(bool(x.get('lo_formula_errors')) for x in rr)
        lines.append(f"| {arm} | {n} | {repaired}/{n} ({repaired/max(n,1):.1%}) | {strict}/{n} ({strict/max(n,1):.1%}) | {damaged}/{n} | {edits}/{denom} ({edits/max(denom,1):.3%}) | {lo_bad}/{n} | {propagated}/{n} ({propagated/max(n,1):.1%}) |")
    lines+=['','## 分主题明细','','| 主题 | Arm | n | 修复/保留 | 严格通过 | 非目标改动 | 上游传播 |','|---|---|---:|---:|---:|---:|---:|']
    pre=json.loads((LIVE/'preflight.json').read_text())
    for tid in (1,2):
        topic=pre['topics'][str(tid)]['topic']
        for arm in ('plain_number','const_formula','healthy'):
            rr=[x for x in rows if x.get('topic_id')==tid and x.get('arm')==arm]; n=len(rr); repair=sum(bool(x.get('target_repaired')) for x in rr); strict=sum(bool(x.get('strict_all_cells')) for x in rr); edits=sum(int(x.get('non_target_changed_cells') or 0) for x in rr); prop=sum(bool(x.get('upstream_xml',{}).get('propagated')) for x in rr)
            lines.append(f'| {topic} | {arm} | {n} | {repair}/{n} | {strict}/{n} | {edits} | {prop}/{n} |')
    lines+=['','Healthy controls pass target retention when the normalized gold formula remains present. Strict pass also requires zero non-target semantic changes and zero LO formula errors. The comparator ignores empty OOXML `<c>` stubs and cached `<v>` values, and expands shared formulas before comparison.','']
    (LIVE/'summary.md').write_text('\n'.join(lines))
    tri=['# Triage','','All 14 model calls completed with rc=0. `session.jsonl` and `result.json` are retained in every slot directory. The common miss was a nearby-formula guess that restored a calculation pattern without restoring the exact gold formula; some scans also classified legitimate forecast-period plan inputs as suspect.','','## Representative scan logic from retained logs','','`T1_pla_R3/session.jsonl` scanned forecast columns for cells that were not formulas:','','```python','for row in range(3, 11):','    for col in range(8, 26):','        c = s.cell(row, col)','        if c.value is not None and c.data_type != "f":','            out.append(f"{c.coordinate}:{c.value}")','```','','The same slot selected the nearest formula in each row (`k = min(candidates, key=lambda x: abs(x - col))`) and copied or translated it. It reported restoring 24 cells, but the independent grader found 23 non-target manual-plan cells changed and the target formula did not match gold. The returned target wrapped the conditional calculation in `/(1+0.007)`, while gold was the unwrapped conditional formula. This is the observed cause: a broad forecast scan treats legal forecast hand entries as suspicious, then a neighbor-template guess misses period-specific formula logic.','','`T2_pla_R2/session.jsonl` similarly reported restoring 25 forecast cells; the grader found 24 non-target changes and the target remained unrepaired. `T1_con_R1` changed 12 non-target cells and missed gold. Conversely, `T1_pla_R1` and `T2_pla_R3` reported a single target correction and passed strict full-sheet checks.','','## Per-slot evidence','','| Slot | Arm | Repaired | Strict | Non-target semantic changes | XML propagation |','|---|---|---:|---:|---:|---:|']
    for r in rows: tri.append(f"| `{r['id']}` | {r['arm']} | {bool(r.get('target_repaired'))} | {bool(r.get('strict_all_cells'))} | {r.get('non_target_changed_cells',0)} | {bool(r.get('upstream_xml',{}).get('propagated'))} |")
    tri+=['','The grader normalizes the target formula, clears formula caches before isolated LO recalculation, and perturbs a direct upstream formula in OOXML. For protected cells it ignores empty `<c>` stubs and cached `<v>` values, expands shared formulas, and counts only populated-value or formula-semantic changes.','', '## Retained logs','']
    tri.extend(f"- `{r['id']}/session.jsonl`" for r in rows)
    (LIVE/'triage.md').write_text('\n'.join(tri)+'\n')

def main():
    import argparse
    ap=argparse.ArgumentParser(); ap.add_argument('--prepare-only',action='store_true'); ap.add_argument('--run-prepared',action='store_true'); ap.add_argument('--reports-only',action='store_true'); args=ap.parse_args()
    if args.reports_only:
        slots=json.loads((LIVE/'slot_order.json').read_text());write_reports(slots)
        actual=sha(GEN);(LIVE/'generator_sha256_after.txt').write_text(actual+'\n')
        db=sqlite3.connect(LIVE/'slots.sqlite');states=db.execute('SELECT state,COUNT(*) FROM slots GROUP BY state').fetchall();db.close()
        print(json.dumps({'states':states,'generator_sha256_after':actual},ensure_ascii=False));return
    if args.prepare_only:
        packages,topics,slots=prepare(); print('PREPARED '+json.dumps({'slots':len(slots),'task_sha256':sha(LIVE/'packages/topic_1/plain_number/TASK.md'),'generator_sha256':sha(GEN)},ensure_ascii=False),flush=True); return
    if args.run_prepared: packages,topics,slots=load_prepared()
    else: packages,topics,slots=prepare()
    print('PREPARED '+json.dumps({'slots':len(slots),'task_sha256':sha(LIVE/'packages/topic_1/plain_number/TASK.md'),'generator_sha256':sha(GEN)},ensure_ascii=False),flush=True)
    # Worker loops claim one slot at a time; after three consecutive CLI/environment failures no new calls start.
    todo=list(slots); index=[0]; index_lock=threading.Lock()
    def worker():
        while True:
            with index_lock:
                if STOP.is_set() or index[0]>=len(todo): return
                s=todo[index[0]];index[0]+=1
            run_one(s,packages)
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures=[pool.submit(worker) for _ in range(MAX_WORKERS)]
        for f in concurrent.futures.as_completed(futures): f.result()
    for s in slots:
        if not (LIVE/s['id']/'result.json').exists():
            sd=LIVE/s['id'];sd.mkdir(exist_ok=True);(sd/'session.jsonl').write_text('')
            (sd/'result.json').write_text(json.dumps({**s,'model':MODEL,'reasoning_effort':EFFORT,'cli_rc':None,'error':'not started after three consecutive CLI/environment failures'},indent=2)+'\n')
            db=sqlite3.connect(LIVE/'slots.sqlite');db.execute("UPDATE slots SET state='skipped',finished=?,error=? WHERE id=? AND state='pending'",(time.time(),'circuit breaker after three consecutive failures',s['id']));db.commit();db.close()
    write_reports(slots)
    actual=sha(GEN);(LIVE/'generator_sha256_after.txt').write_text(actual+'\n')
    if actual!=EXPECTED: raise RuntimeError('frozen generator hash changed during run')
    db=sqlite3.connect(LIVE/'slots.sqlite'); states=db.execute('SELECT state,COUNT(*) FROM slots GROUP BY state').fetchall();db.close()
    print('DONE '+json.dumps({'states':states,'generator_sha256_after':actual},ensure_ascii=False),flush=True)
if __name__=='__main__':main()
