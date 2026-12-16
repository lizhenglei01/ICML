"""V2 admissibility. No scorer results can influence source material."""
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import subprocess,sys,shutil
from docx import Document
from openpyxl import load_workbook
from pptx import Presentation
import office_ceiling_gate as old
from ceiling2_material import (recover,read,write,digest,plan,v1,trajectory,notice,ensure,ARCHIVE,
                               COMMENT,BRANCH,RUN,resolve,independent,mapped,native)
from ceiling2_strength import measure,markdown
from ceiling2_review import prepare_case,review,links

CODE=sorted(set(old.CODE+['ceiling2_layout.mjs']+[p.name for p in Path('.').glob('ceiling2_*.py')]))


def ambiguity(raw,d,f,ev,track):
    proof=old.masked(f,ev[:8],track[:8])
    for i in range(8,12):
        alt=deepcopy(ev[:i+1])
        if i==8:alt[i].pop('book_count_from')
        if i==9:alt[i]={'id':ev[i]['id'],'op':'receipt'}
        if i==10:alt[i]['add']-=10000
        if i==11:alt[i].pop('cancel_book')
        got=trajectory(f,alt)[-1]
        delta={k:[track[i][k],got[k]] for k in ('income','live','holds','total','booked','active') if track[i][k]!=got[k]}
        ensure(delta,('no impact',i))
        proof['notices'].append(dict(turn=i+1,masked_notice=ev[i],alternative=alt[i],delta=delta))
    proof['new_evidence']={}
    for key in ('comment_limit','signed_addition','ppt_authority','merged_group','word_delegation'):
        for i in range(36):
            alt=deepcopy(d)
            if key=='comment_limit':alt['threshold']=8
            if key=='signed_addition':
                if i>=len(d['queue']):break
                row=d['queue'][i]
                alt['queue'][i]=(*row[:-1],row[-1]+3)
            if key=='ppt_authority':
                row=d['memos'][i]
                alt['memos'][i]=(*row[:-1],'S-4107' if row[-1]=='S-4101' else 'S-4101')
            if key=='merged_group':
                if i>=5:break
                # Swap two merged captions, leaving all contributing cells and ticket keys unchanged.
                p,q=d['panel'][2*i][0],d['panel'][2*i+2][0]
                alt['panel']=[({p:q,q:p}.get(a,a),*b) for a,*b in d['panel']]
            if key=='word_delegation':alt['threshold']=0
            a=resolve(alt)
            ensure(independent(alt)==a,'alternative SQL')
            if a==resolve(d):continue
            result=trajectory(mapped(raw,a),ev,False)
            changes=[dict(turn=t['turn'],before=t['live'],alternative=u['live'],blocked_before=t['holds'],blocked_alt=u['holds'])
                     for t,u in zip(track,result) if t['live']!=u['live'] or t['holds']!=u['holds']]
            if not any(z['before']!=z['alternative'] for z in changes):continue
            other=trajectory(mapped(raw,a),ev)
            ensure(all(u['items']==v['items'] for u,v in zip(result,other)),'alternative world')
            proof['new_evidence'][key]=dict(masked={k:v for k,v in alt.items() if d[k]!=v},
                interpretation='unconditional delegation under alternative clause' if key=='word_delegation' else 'single evidence channel',
                changes=changes)
            break
        ensure(key in proof['new_evidence'],('no witness',key))
    return proof


def calc_chain(root,track):
    # Only resave and recalculate our own reference material, never an arbitrary submission.
    with TemporaryDirectory() as tmp:
        d=Path(tmp)
        out=d/'result'
        out.mkdir()
        want={}
        for r in track:
            n=r['turn']
            w=load_workbook(root/f'T{n}/reference/review.xlsx')
            link=links(w,n)
            ensure(link['names_ok'] and link['formulas_ok'],link)
            for mode in ('original','hidden'):
                file=f't{n}_{mode}.xlsx'
                if mode=='hidden':
                    w['工时流水']['E6']=3
                    w['区域底册']['B6']=None
                    w['签核台账']['H4']=-2
                w.save(d/file)
                want[file]=[r['total']+3,11,-2] if mode=='hidden' else [r['total'],12,0]
            w.close()
        proc=subprocess.run(['/usr/bin/soffice','-env:UserInstallation='+(d/'lo').as_uri(),'--headless','--convert-to',
            'xlsx','--outdir',str(out),*(str(d/k) for k in want)],timeout=130,capture_output=True,text=True)
        ensure(proc.returncode==0,proc.stderr)
        tests=[]
        for file,expected in want.items():
            w=load_workbook(out/file,data_only=True)
            seen=[w['区域底册'][c].value for c in ('F2','F3','F4')]
            w.close()
            tests.append(dict(file=file,expected=expected,observed=seen,passed=seen==expected))
            ensure(seen==expected,tests[-1])
        return tests


def precheck(root):
    data=measure(root)
    ensure(data==read(root/'strength.json') and markdown(data)==(root/'probe_strength_audit.md').read_text(),'stale strength')
    raw,x,d,f=recover(root/'initial')
    ev=plan()[2]
    ensure(ev==read(root/'protocol.json')['events'],'event change')
    track=trajectory(f,ev)
    ensure(len(track)==12 and len(data['cross'])==12 and len(data['turns'][1]['certain_ties'])>=8,'ties')
    ensure(all(data['interventions'].values()) and len(data['joint'])==6 and all(len(v)==2 for v in data['joint'].values()),'strength')
    ensure(data['joint']==read(root/'pivotal.json'),'pivots')
    ensure(max(Counter(i for p in data['joint'].values() for i in p).values())==2,'pivotal')
    for t in data['turns']:
        n=t['turn']
        s=(root/f'T{n}/instruction.md').read_text()
        ensure(ARCHIVE in s and t['notice_matches'] and not any(h in s for h in ('脚注','批注','备注','合并单元格','联签','双签','授权线')),'cue')
        ensure(t['index']=='=F'+str(7+n) and t['dv']==['C6:C'+str(6+n)] and t['cf']==['E6:E'+str(6+n)],'layout')
    ensure((root/'initial/instruction.md').read_bytes()==(root/'T1/instruction.md').read_bytes(),'initial prompt')
    boundary=old.original_gate(root,f,ev,track,note=COMMENT,cf='CreditLine',notice_fn=notice,run_id=RUN)
    w=load_workbook(root/'initial/review.xlsx')
    ensure(links(w,0)['names_ok'] and links(w,0)['formulas_ok'],'cross links')
    w.close()
    reversed_data={k:(v[::-1] if isinstance(v,list) else v) for k,v in d.items()}
    ensure(resolve(reversed_data)==independent(reversed_data)==resolve(d),'record order')
    renamed=deepcopy(d)
    for name in ('panel','queue','memos'):
        renamed[name]=[tuple(x[::-1] if isinstance(x,str) and x.startswith(('QZ-','JC-','LX-')) else x for x in line)
                       for line in renamed[name]]
    ensure(resolve(renamed)==independent(renamed)=={(j[::-1],l[::-1]):(g[::-1],*values)
                for (j,l),(g,*values) in resolve(d).items()},'key invariance')
    proof=dict(public_boundary=boundary,permutations=old.independence(f,[r['expanded'] for r in track],track),
           new_keys_and_order=True,graph=old.verify_graph(root,track),witness=ambiguity(raw,d,f,ev,track),
           strength=digest(root/'strength.json'),chain=calc_chain(root,track))
    return track,proof


FAULTS={**old.FAULTS,
        'lost_footnote':(5,'deep_evidence'),'changed_active_width':(4,'structure_preserved'),
        'hidden_h':(4,'structure_preserved'),'append_archive':(5,'archive_preserved'),
        'write_into_h':(4,'native_contract'),'rename_target':(4,'cross_sheet'),
        'literal_cross_total':(3,'cross_sheet'),'old_reference':(3,'cross_sheet'),
        'erase_minutes':(6,'deep_evidence'),'missing_rule':(10,'structure_preserved'),
        'revive_previous':(10,'required_charts'),'ignore_lifetime':(12,'protected_charts')}
POSITIVE={**old.POSITIVE,'empty_h':3,'same_cross_link':3,'note_roundtrip':5}


def mutate(root,gate,n,kind,out):
    if kind in old.FAULTS and kind!='lost_footnote' or kind in old.POSITIVE:
        return old.mutate(root,gate,n,kind,out)
    ref=root/f'T{n}/reference'
    if kind=='revive_previous':
        return old.mutate(root,gate,n,'stale_rollback',out)
    if kind=='ignore_lifetime':
        alt=read(root/'strength.json')['interventions']['no_K_limit']['T12']['live']
        view,=set(alt[1])-set(alt[0])
        edits=[b for b in read(root/'bindings.json') if b.get('chart')=='发布视图 '+view]
        a=read(root/'T12/expected.json')
        b=deepcopy(a)
        for item in edits:
            key=item['node_id']
            b[key]=a[key.replace(view,alt[0][0])]
        native.patch_reference(ref,out,edits,a,b,files=native.BUSINESS_FILES)
        return view
    shutil.copytree(ref,out)
    if kind=='lost_footnote':
        with ZipFile(ref/'policy.docx') as z,ZipFile(out/'policy.docx','w') as new:
            for k in z.infolist():
                data=z.read(k)
                if k.filename=='word/footnotes.xml':data=data.replace('双签'.encode(),'草拟'.encode())
                new.writestr(k,data)
        return
    if kind=='append_archive':
        doc=Document(out/'policy.docx')
        doc.add_paragraph('FY-301 预留 11 小时。')
        doc.save(out/'policy.docx')
        return
    if kind=='erase_minutes':
        p=Presentation(out/'briefing.pptx')
        next(s for s in p.slides if s.has_notes_slide and '双签' in s.notes_slide.notes_text_frame.text).notes_slide.notes_text_frame.text=''
        p.save(out/'briefing.pptx')
        return
    w=load_workbook(out/'review.xlsx')
    s=w['工时流水']
    if kind=='empty_h':s.column_dimensions['H'].width=18
    elif kind=='hidden_h':s.column_dimensions['H'].hidden=True
    elif kind=='changed_active_width':del s.column_dimensions['G']
    elif kind=='write_into_h':s['H3']='=G3'
    elif kind=='rename_target':w.defined_names['CreditLine'].attr_text="'区域底册'!$F$3"
    elif kind=='literal_cross_total':w['签核台账']['H3']=read(root/f'T{n}/state.json')['total']
    elif kind=='same_cross_link':w['签核台账']['H3']='=工时流水!G3'
    elif kind=='old_reference':w['签核台账']['H3']="='工时流水'!H3"
    elif kind=='missing_rule':list(s.conditional_formatting)[0].rules[0].formula=['0']
    elif kind!='note_roundtrip':raise ValueError(kind)
    w.save(out/'review.xlsx')
    w.close()


def control(args, *, mutate_fn=mutate, review_fn=review, faults=FAULTS):
    root,gate,n,kind=args
    path=gate/'controls'/kind
    path.mkdir(parents=True)
    folder=root/f'T{n}/reference'
    view=None
    if not kind.startswith('reference'):
        folder=path/'delivery'
        view=mutate_fn(root,gate,n,kind,folder)
    result=review_fn(folder,root,gate,n)
    write(path/'layered_evaluation.json',result)
    flag=faults.get(kind,(n,None))[1]
    ok=result['whole_pass'] if not flag else not result['whole_pass'] and not result['flags'][flag]
    if view and view not in result['wrong_required']+result['wrong_protected']:ok=False
    if kind=='lost_table_only':ok=ok and view in result['sync_error']
    if kind=='wrong_range_same_total':
        trials=result['ledger']['recalculation']['observations']
        ok=ok and trials[0]['passed'] and not trials[1]['passed']
    return dict(name=kind,n=n,view=view,expected_failure=flag,actual=result['flags'],
                correct_reaction=ok,office_pass=result['whole_pass'],report_hash=digest(path/'layered_evaluation.json'))


def acceptance(root,gate):
    gate.mkdir(parents=True)
    start={k:digest(Path(k)) for k in CODE}
    track,proof=precheck(root)
    write(gate/'proof.json',proof)
    print('SOURCE_OK',len(proof['chain']),flush=True)
    for n in range(1,13):
        case=prepare_case(root,n,gate,dict(proof_digest=digest(gate/'proof.json'),index=n))
        path=case/'private/difficulty_manifest.json'
        meta=read(path)
        meta.update(public_audit=proof['public_boundary'],masked_notice=proof['witness']['notices'][n-1],
                    standing=track[n-1]['expanded'].get('standing_cap'),intervention_hash=proof['strength'])
        write(path,meta)
    jobs=[(root,gate,n,f'reference{n}') for n in range(1,13)]
    jobs += [(root,gate,n,k) for k,(n,_) in FAULTS.items()]+[(root,gate,n,k) for k,n in POSITIVE.items()]
    with ProcessPoolExecutor(4) as pool:
        results=[]
        for x in pool.map(control,jobs):
            results.append(x)
            print(x['name'],x['correct_reaction'],flush=True)
            write(gate/'layered_controls.json',results)
    ensure(all(x['correct_reaction'] for x in results),'control failure')
    ensure(start=={k:digest(Path(k)) for k in CODE},'changed during validation')
    result=dict(passed=True,model_calls=0,graph_count=1,turns=12,reference_count=12,negative_count=len(FAULTS),
                positive_alternatives=len(POSITIVE),permutations=3,worlds=sum(len(s['worlds']) for s in track),
                actions=len(track)*12,protocol=digest(root/'protocol.json'),proof=digest(gate/'proof.json'),
                strength=digest(root/'probe_strength_audit.md'),controls=digest(gate/'layered_controls.json'),
                code_sha256=start)
    write(gate/'acceptance.json',result)


if __name__=='__main__':acceptance(*map(Path,sys.argv[1:]))
