"""Three-arm hotel trial. Check first, freeze, then one batch of six, no re-entry."""
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
from random import Random
from time import monotonic
from tempfile import TemporaryDirectory
from datetime import datetime
import os,shutil,subprocess,sys
from guidance_material import (ARMS,BASE,RUN,LABEL,FILES,ensure,materialize,validate,text_probe,
    contract_diff,Presentation,Document,load_workbook,patch)
from guidance_grade import grade,BOOK,DECK,WORD,LOG,ARCH,word,deck
from office_ceiling_run import run,preflight,MODEL,EFFORT,TIMEOUT,utc_now
from paired_pilot import CODE as ORIGINAL
from report_memory import verify_anchor
from research_archive import Archive,read,write,digest,git,verify_inventory

CODE=sorted(set(ORIGINAL+['guidance_run.py','guidance_grade.py','guidance_material.py',
 'dual_material.py','cascade_state.py','memory_recalc.py','report_ceiling2.py','research_archive.py',
 'paired_report.py','multifile_reconstruction/reasoning_graph_mvp/logic_first/edit_reasons.py']))
SEED=2026121617
SOURCE='office_memory_pair_20261216_b_build'
def hashes():return {n:digest(Path(n)) for n in CODE}

def protocol(k):
    return dict(arm=k,model=MODEL,effort=EFFORT,seconds=TIMEOUT,turns=1,base=BASE,
       prior_messages=False,attempt='first',focus='A/B guidance; B/C dispersion AND carrier',aggregate_score=False)

def challenge(root,gate):
    ref=root/'T1/reference'
    before=root/'initial'
    ensure(word(before/WORD)[0]==word(ref/WORD)[0] and deck(before/DECK)==deck(ref/DECK),'non-writable areas changed')
    good=grade(ref,root,gate,1)
    write(gate/'reference_score.json',good)
    ensure(good['office_pass'] and good['business_pass'],'reference rejected')
    controls={}
    with TemporaryDirectory() as t:
        out=Path(t)/'submission'
        shutil.copytree(ref,out)
        def test(label,office,business,fields):
            s=grade(out,root,gate,1,calc=False)
            bad=[k for k,v in {**s['flags'],**s['business']}.items() if not v]
            write(gate/'mutants'/(label+'.json'),s)
            ensure(all(s['flags'].values())==office and s['business_pass']==business and set(fields)<=set(bad),(label,bad))
            controls[label]=dict(detected=bad,expected=fields,pass_check=True)
        w=load_workbook(out/BOOK)
        w.properties.modified=datetime(2022,1,2)
        w[LOG]['F7']='=SUM(F6,E7)'
        w.save(out/BOOK)
        doc=Document(out/WORD);doc.save(out/WORD)
        pres=Presentation(out/DECK);pres.save(out/DECK)
        test('metadata_resave_equivalent',True,True,[])
        doc.paragraphs[33].add_run('。')
        doc.paragraphs[34].style=doc.paragraphs[0].style
        doc.add_paragraph('新增')
        doc.save(out/WORD)
        test('readonly_word',False,True,['word_paragraphs','word_flow','word_levels'])
        shutil.copyfile(ref/WORD,out/WORD)
        w[ARCH]['B4']=8
        w['凭据补录']['C5'].comment.text+='改'
        w.defined_names['LimitViews'].attr_text="'区域底册'!$F$4"
        w[LOG].conditional_formatting._cf_rules.clear()
        w[LOG]['F7']=47
        w.save(out/BOOK)
        test('readonly_excel',False,True,['excel_cells','excel_comments','excel_names','excel_structures','formulae'])
        shutil.copyfile(ref/BOOK,out/BOOK)
        pres.slides[0].shapes[0].text='误改'
        pres.slides[6].notes_slide.notes_text_frame.text='误改'
        pres.save(out/DECK)
        test('readonly_ppt',False,True,['ppt_structure','auxiliary'])
        shutil.copyfile(before/DECK,out/DECK)
        test('missed_publications',True,False,['changed_charts'])
        shutil.copyfile(ref/DECK,out/DECK)
        d=Document(out/WORD)
        d.paragraphs[101].text='例外上报 — 无'
        d.save(out/WORD)
        test('omit_holds',True,False,['holds'])
        shutil.copyfile(ref/WORD,out/WORD)
        # Only the protected chart cache changes. Workbook and paired table stay intact.
        from report_ceiling2 import linked,words
        from zipfile import ZipFile
        from lxml import etree as E
        import re
        with ZipFile(out/DECK) as z:
            slide=next(n for n in z.namelist() if re.fullmatch(r'ppt/slides/slide\d+.xml',n) and 'V148' in words(E.fromstring(z.read(n))) and E.fromstring(z.read(n)).find('.//{*}chart') is not None)
            chart=linked(z,slide,'chart')
        def mutate(data):
            node=E.fromstring(data)
            node.find('.//{*}ser/{*}val//{*}pt/{*}v').text='8'
            return E.tostring(node)
        patch(out/DECK,chart,mutate)
        test('protected_cache',True,False,['protected_charts'])
        ensure(read(gate/'mutants/protected_cache.json')['differences']['V148']==['chart_cache'],'cache-specific')
    return controls

def prepare(private,work,k):
    base=work/k
    root=base/'bundle';gate=base/'gate'
    src=private/SOURCE/'bundle'
    write(root/'protocol.json',protocol(k))
    for loc in ('initial','T1/reference'):
        materialize(src/loc,root/loc,k)
    for f in ('T1/instruction.md','T1/state.json','graph.json','input_map.json','bindings.json','T1/expected.json'):
        shutil.copyfile(src/f,root/f)
    changes={loc:contract_diff(src/loc,root/loc,k) for loc in ('initial','T1/reference')}
    probe=text_probe(root/'initial',root/'T1/instruction.md',k)
    write(gate/'public_rules.json',probe['native_mapping'])
    write(gate/'scan.json',{a:b for a,b in probe.items() if a!='native_mapping'})
    write(gate/'changed_parts.json',changes)
    smoke=base/'simulated_entry'
    shutil.copytree(root/'initial',smoke/'initial')
    shutil.copyfile(root/'T1/instruction.md',smoke/'initial/instruction.md')
    preflight(smoke,base/'smoke')
    controls=challenge(root,gate)
    write(gate/'checks.json',controls)
    print(k,'checked',len(controls),flush=True)

def combined(work):
    pin=read(work/'pins.json')
    rows={}
    for k in ARMS:
        root=work/k/'bundle';gate=work/k/'gate'
        for f in ('T1/instruction.md','graph.json','T1/state.json','input_map.json','bindings.json','T1/expected.json'):
            ensure(digest(root/f)==pin['files'][f],f)
        ensure(sorted(p.name for p in (root/'initial').iterdir())==sorted(FILES),'workspace')
        r=read(gate/'scan.json')
        rules=read(gate/'public_rules.json')['clauses']
        ensure(len(rules)==13 and len(read(gate/'checks.json'))==7,'gate missing')
        rows[k]=dict(graph=pin['files']['graph.json'],source_data='equal_by_allowlisted_native_diff',
             rules=len(rules),answer=pin['files']['T1/state.json'],procedure=k=='A',placement='distributed' if k=='C' else 'central',
             hits=r['residuals'],parts=r['parts'],public_sha256={f:digest(root/'initial'/f) for f in FILES},prompt=pin['files']['T1/instruction.md'])
    return rows

def check(private,work):
    ensure(not work.exists(),'new gate directory required')
    start=hashes()
    src=private/SOURCE/'bundle'
    anchor=verify_anchor(private,SOURCE,'office_memory_pair_b_build')
    write(work/'pins.json',dict(source=SOURCE,inventory=anchor,truth=validate(src),files={f:digest(src/f) for f in
        ('T1/instruction.md','graph.json','T1/state.json','input_map.json','bindings.json','T1/expected.json')}))
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures=[pool.submit(prepare,private,work,k) for k in ARMS]
        for f in as_completed(futures):f.result()
    rows=combined(work)
    write(work/'pair_verification.json',rows)
    ensure(hashes()==start,'changed code')
    for k in ARMS:
        gate=work/k/'gate'
        write(gate/'acceptance.json',dict(passed=True,turns=1,code_sha256=start,tests=read(gate/'checks.json'),
           isolation=read(work/k/'smoke/isolation.json'),model_calls=0))
    write(work/'checked.json',dict(code=start,passed=True,model_calls=0,rows=rows))
    print('PASS',[(k,r['hits'],r['rules'],r['parts']) for k,r in rows.items()])
def seal(work,job):
    ensure(read(work/'checked.json')['code']==hashes() and not job.exists(),'unverified or already frozen')
    ensure(git('rev-parse','HEAD^')==BASE and not git('status','--porcelain','--',*CODE),'wrong baseline or dirty source')
    combined(work)
    job.mkdir(parents=True)
    anchors={}
    for k in ARMS:
        a=Archive('lock_'+k.lower(),k.lower()+'_build',private_root=job/'frozen',public_root=job/'locks')
        for rel in ('bundle','gate'):a.tree(work/k/rel,rel,rel)
        for rel in ('pins.json','pair_verification.json','checked.json'):a.add(work/rel,rel,'cross_check')
        for p in CODE:a.add(Path(p),'source/'+p,'source')
        a.seal('三臂规则指导消融封存','guidance_dispersion',dict(commit=git('rev-parse','HEAD'),**protocol(k)))
        anchors[k]=digest(a.private/'inventory.json')
        verify_inventory(a.private,anchors[k])
    order=[f'{k}{i}' for k in ARMS for i in (1,2)]
    Random(SEED).shuffle(order)
    reg=dict(archive=RUN,base=BASE,commit=git('rev-parse','HEAD'),seed=SEED,order=order,
        sessions=6,turns=6,configs={k:protocol(k) for k in ARMS},anchors=anchors,model_calls_before_freeze=0,
        scope='One GD-581 graph. Two independent first deliveries per arm. No expansion.',
        scoring='Office, business and log reported separately. File-level timing only.',
        repeat='No post hoc rerun; B vs C changes carrier and dispersion.')
    write(job/'protocol.json',reg)
    write(job/'hash.json',dict(sha256=digest(job/'protocol.json')))
    print('SEALED',digest(job/'protocol.json'),flush=True)

def one(job,tag):
    k=tag[:-1]
    run(job/'frozen',job/'trials'/tag,run_id=k.lower(),build_label=str((job/'locks'/('lock_'+k.lower())).resolve()),
        code=CODE,turns=protocol(k)['turns'],grader=grade,score_file='guidance_grade.py',parser='guidance/1')

def launch(job):
    reg=read(job/'protocol.json')
    ensure(digest(job/'protocol.json')==read(job/'hash.json')['sha256'] and git('rev-parse','HEAD')==reg['commit'],'lock drift')
    ensure(len(reg['order'])==len(set(reg['order']))==6 and sum(protocol(t[:-1])['turns'] for t in reg['order'])==6,'design')
    for k,anchor in reg['anchors'].items():
        p=job/'frozen'/(k.lower()+'_build')
        verify_inventory(p,anchor)
        ensure(hashes()==read(p/'gate/acceptance.json')['code_sha256'],'scorer drift')
    (job/'trials').mkdir()
    (job/'dispatch').mkdir()
    start=monotonic()
    def call(tag):
        path=job/'dispatch'/tag
        with path.with_suffix('.log').open('x') as log:
            write(path.with_suffix('.start.json'),dict(started=utc_now()))
            cmd=[sys.executable,'-u',__file__,'one',str(job),tag]
            rc=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env={**os.environ,'OPENBLAS_NUM_THREADS':'1'}).returncode
        return dict(tag=tag,exit_code=rc,ended=utc_now())
    with ThreadPoolExecutor(max_workers=6) as workers:
        futures=[workers.submit(call,t) for t in reg['order']]
        for future in as_completed(futures):
            item=future.result()
            write(job/'dispatch'/(item['tag']+'.end.json'),item)
            print(item,flush=True)
    print('DONE',monotonic()-start,flush=True)

if __name__=='__main__':
    op=sys.argv[1]
    if op=='one':one(Path(sys.argv[2]),sys.argv[3])
    else:{'check':check,'seal':seal,'launch':launch}[op](*map(Path,sys.argv[2:]))
