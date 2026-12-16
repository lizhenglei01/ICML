"""Fail closed before a single public-only session. Every failed attempt keeps its own folder."""
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
from copy import deepcopy
from pathlib import Path
import sys, shutil, subprocess
from openpyxl import load_workbook

from office_ceiling_material import (recover,native,logic,ensure,program_office,graph_evaluate,
                                    NATIVE_FILES,NOTE,notice,read,write,digest)
from office_ceiling_strength import measure,markdown
from office_ceiling_review import review,prepare_case
from chart_applicability_leak_audit import audit_public,identifier_guard
from office_selective_build import FREEZE_FILES

CODE=sorted(set((*FREEZE_FILES, 'office_evidence_gap.py','chart_scope_factorial.py',
                 'office_ceiling_ledger.mjs',*(p.name for p in Path('.').glob('office_ceiling_*.py')))))


def original_gate(root,records,events,track,*,note=NOTE,cf="0",notice_fn=notice,run_id=logic.RUN):
    f=records
    public=root/'initial'
    x=load_workbook(public/'review.xlsx')
    notes=[(s.title,c.coordinate,c.comment.text) for s in x for row in s for c in row if c.comment]
    formats=[(s.title,str(d.sqref),r.type,r.operator,r.formula) for s in x for d in s.conditional_formatting for r in d.rules]
    ensure(notes==[('凭据补录','C5',note)] and formats==[('工时流水','E6','cellIs','lessThan',[cf])],'unapproved note or format')
    ensure(all(not x.hidden for s in x for d in [s.column_dimensions,s.row_dimensions] for x in d.values()),'hidden row or column')
    x.close()
    mapped={tuple(k):v for v,k in f['handoff'].items()}
    signatures=[mapped[item[:2]] for item in f['signatures'].values()]
    paths={(row[-1],row[1]):mapped[row[:2]] for row in f['signatures'].values()}
    lookup={p:paths[k] for k,p in f['paths'].items()}
    audit=audit_public(public,track[0]['live'],list(f['handoff']),dict(signature=signatures,receipt=[lookup[k] for k in f['estimates']]),
                       forbidden_values=(run_id,'top_claims','identifier_invariant','private/oracle','pivotal.json'))
    # The previous generic diagnostic forbids *any* comments or CF. Keep it unchanged.
    # This mode admits one evidentiary note and one signed-delta CF, neither on candidate rows.
    ensure(audit['private_boundary_pass'] and audit['fixed_metadata_pass'] and audit['prompt_has_no_views'],'boundary')
    for name,meta in audit['metadata'].items():
        allowed=['xl/comments/comment1.xml','xl/drawings/commentsDrawing1.vml'] if name=='review.xlsx' else []
        ensure(sorted(meta['comment_components'])==allowed and meta['conditional_formats']==int(name=='review.xlsx') and
               not any(meta[k] for k in ('explicit_highlights','hidden_sheets','excel_nonempty_formula_caches')),name)
    ensure(not any(sorted(p)==track[0]['live'] for p in audit['order_probes'].values()),'ordering shortcut')
    mapping=[(f['handoff'][lookup[p]][0],p) for p,(period,basis,m,h) in f['estimates'].items()
             if (period,basis)==logic.engine.WINDOW and m<=2]
    ids=identifier_guard(mapping)
    ensure(len(mapping)==12 and ids['pass'] and ids['legacy_formula_matches']==0,ids)
    fixed={}
    for ver in ('R01','R02','R03','R04'):
        a=logic.simulate(f,events[:1],verify=False,fixed=ver)
        fixed[ver]=sorted(v for v,k in a['items'].items() if k['action']==logic.ALLOW)
        ensure(a['items']!=track[0]['items'] and fixed[ver]!=track[0]['live'],ver)
    for n,event in enumerate(events,1):
        text=(root/f'T{n}/instruction.md').read_text()
        ensure(text==notice_fn(n,event) and not any(k in text for k in (*f['handoff'],'oracle','private','manifest',run_id)),n)
    return dict(passed=True,unmodified_legacy_diagnostic=audit,explicit_exceptions=dict(note=notes,conditional=formats),
                identifier_mapping=ids,fixed_versions=fixed)


def independence(f,events,track):
    out={}
    for mode in ('row_order','identifier','both'):
        g=deepcopy(f)
        e=deepcopy(events)
        rev={}
        if mode!='row_order':
            for name in ['signatures','events','checks','estimates','handoff']:
                keys=list(g[name])
                if name=='checks':keys.extend(logic.gaps(g))
                rev.update(zip(keys,keys[::-1]))
            def remap(x):
                if isinstance(x,dict):return {remap(k):remap(v) for k,v in x.items()}
                if isinstance(x,(tuple,list)):return type(x)(map(remap,x))
                return rev.get(x,x)
            e,g=remap(e),remap(g)
        if mode!='identifier':
            g={k:dict(reversed(list(v.items()))) if isinstance(v,dict) else v for k,v in g.items()}
        check=logic.timeline(g,e)
        out[mode]=[]
        for wanted,got in zip(track,check,strict=True):
            restored={rev.get(v,v):{**d,'reasons':sorted(rev.get(c,c) for c in d['reasons'])} for v,d in got['items'].items()}
            ensure(restored==wanted['items'] and got['total']==wanted['total'],(mode,got['turn']))
            out[mode].append(logic.sha(restored))
    return out


def masked(f,events,track):
    # Vary only the masked cell(s). Check the resulting behavior independently, holding public neighbours fixed.
    target,other=track[0]['live'][0],next(iter(track[0]['holds']))
    matches=[(k,x) for k,x in f['signatures'].items() if x[:2]==f['handoff'][target]]
    name,claim=next((k,x) for k,x in matches if f['estimates'][f['paths'][x[-1],x[1]]][:2]==logic.engine.WINDOW
                    and f['estimates'][f['paths'][x[-1],x[1]]][2]<=2)
    pv=f['paths'][claim[-1],claim[1]]
    ev,action=next((k,x) for k,x in f['events'].items() if x[:3]==claim[:3] and x[3]>999 and x[4]=='解除')
    probes={}
    for kind in ('period','basis','threshold','handoff','approval','withdrawal','review'):
        g=deepcopy(f)
        if kind in ('period','basis','threshold'):
            field,key='estimates',pv
            j,val={'period':(0,'P-2611'),'basis':(1,'S-4107'),'threshold':(2,3)}[kind]
            row=list(g[field][key]);row[j]=val;g[field][key]=tuple(row)
        elif kind=='handoff':
            field,key='handoff',target
            g[field][key],g[field][other]=g[field][other],g[field][key]
        elif kind=='approval':
            field,key='signatures',name
            g[field][key]=(*claim[:4],'存档',*claim[5:])
        elif kind=='withdrawal':
            field,key='events',ev
            g[field][key]=(*action[:4],'挂起',action[5])
        else:
            field,key='checks',action[-1]
            g[field][key]=('待核',g[field][key][1])
        alt=logic.timeline(g,events[:1])[0]
        ensure(alt['live']!=track[0]['live'],kind)
        patch=[dict(row=k,before=v,alternative=g[field][k]) for k,v in f[field].items() if g[field][k]!=v]
        probes[kind]=dict(table=field,masked=patch,original=track[0]['live'],alternative=alt['live'])
    # Each notice can be distinguished from an alternate payload, including withdrawals.
    alternatives=[]
    for n,evt in enumerate(events):
        alt=deepcopy(events[:n+1])
        if 'amount' in evt:alt[n]['amount']-=10000
        elif n==1:alt[n]['pause']=next(k for k,s in f['signatures'].items() if s[:2]==f['handoff'][target]
                                        and k!=evt['pause'])
        elif n in (2,6):alt[n]={'id':evt['id'],'op':'receipt'}
        elif n==4:alt[n]['review']={k:'核可' for k in evt['review']}
        elif n==5:alt[n].pop('only')
        else:alt[n]['extra']=0
        got=logic.timeline(f,alt)[-1]
        delta={k:[track[n][k],got[k]] for k in ('income','live','holds','total','booked','active') if track[n][k]!=got[k]}
        ensure(delta,('notice mask',n+1))
        alternatives.append(dict(turn=n+1,masked_notice=evt,alternative=alt[n],delta=delta))
    return dict(cells=probes,notices=alternatives)


def verify_graph(root,track):
    graph=read(root/'graph.json')
    mapping=read(root/'input_map.json')
    actual=native.read_observations(root/'initial',read(root/'bindings.json'))
    bundles=program_office.read_sources(graph,actual,mapping['cells'],mapping['policies'],mapping['event'],mapping['key'],revised_source=False)
    src={k:list(v) for b in bundles.values() for k,v in b['observations'].items()}
    evt=mapping['event']
    def replay(income):
        data=deepcopy(src)
        data[evt['source']][evt['record_index']][evt['field']]=income
        return graph_evaluate(graph,data)
    old=replay(logic.INITIAL)
    proof=[]
    for state in track:
        n=state['turn']
        saved=read(root/f'T{n}/state.json')
        ensure(all(saved[k]==v for k,v in state.items()),('state',n))
        revised=replay(state['income'])
        program_office.check_reference(graph,old,revised)
        roster=graph['targets'][0]
        ensure(sorted(revised[roster])==saved['roster'] and all(native.serial(revised[k])==saved['summary'][k] for k in graph['targets'][1:]),n)
        ensure(len(old[roster]^revised[roster])==(2 if state['active']!=logic.KEEP else 0),'impact')
        expect=read(root/f'T{n}/expected.json')
        ensure(expect[mapping['key']]==state['income'],'income cell')
        for binding in read(root/'bindings.json'):
            if not binding.get('chart'):continue
            v=binding['chart'].split()[-1]
            roster_set=(revised if v in state['live'] else old)[roster]
            ensure(expect[binding['node_id']]==(binding['category'] in roster_set),'graph vs chart')
        proof.append(dict(turn=n,roster=saved['roster'],summary=saved['summary'],worlds=len(state['worlds']),dual=True))
    return proof


def precheck(root):
    data=measure(root)
    ensure(data==read(root/'strength.json') and markdown(data)==(root/'probe_strength_audit.md').read_text(),'strength must be delivered first')
    f,excel=recover(root/'initial')
    events=logic.design(read(root/'protocol.json')['seed'])[2]
    track,pivot=logic.evidence(f,events)
    c=Counter(v for item in pivot.values() for v in item)
    ensure(len(track)==8 and len(pivot)==6 and all(len(v)==2 for v in pivot.values()) and
           len(c)==6 and set(c.values())=={2} and pivot==read(root/'pivotal.json'),'not jointly material')
    ensure(len(data['cross'])==12 and len(data['turns'][1]['certain_ties'])>=8 and
           all(data['interventions'].values()) and all(t['notice_matches'] for t in data['turns']),'decorative dimension')
    for t in data['turns']:
        n=t['turn']
        ensure(t['index']=='=F'+str(7+n) and t['dv']==['C6:C'+str(6+n)] and t['cf']==['E6:E'+str(6+n)],'layout')
    return track,dict(public_boundary=original_gate(root,f,events,track),permutations=independence(f,events,track),
                  witness=masked(f,events,track),graph=verify_graph(root,track),strength=digest(root/'strength.json'))


if __name__=='__main__' and len(sys.argv)==2:
    print(list(precheck(Path(sys.argv[1]))[1]))


FAULTS={
    'missing_release':(1,'required_charts'), 'wrong_shared_hx':(1,'blocked_report'),
    'unlicensed_publish':(1,'protected_charts'), 'choose_equal_faction':(2,'protected_charts'),
    'lost_table_only':(2,'required_charts'), 'stale_rollback':(3,'required_charts'),
    'dropped_reserve':(3,'ledger'), 'missed_column_delete':(3,'ledger'),
    'unchanged_ppt':(4,'required_charts'), 'missing_escalation':(5,'blocked_report'),
    'forgot_reopening':(5,'ledger'), 'wrong_previous_count':(6,'ledger'),
    'lost_negative_cf':(6,'structure_preserved'), 'overwrite_style':(3,'structure_preserved'),
    'remove_note':(4,'structure_preserved'), 'remove_validation':(1,'structure_preserved'),
    'rollback_too_far':(7,'ledger'), 'old_mandate_revived':(8,'mandate'),
    'protected_edited':(8,'protected_charts'), 'insert_unrelated':(8,'in_place'),
    'freeze_formula':(8,'ledger'), 'stale_word_address':(8,'cross_reference'),
    'wrong_range_same_total':(8,'ledger'), 'lost_footnote':(5,'native_contract'),
}
POSITIVE={'alternative_formula':8,'reverse_report':2}


def mutate(root,gate,n,kind,out):
    ref=root/f'T{n}/reference'
    manifest=read(gate/f'T{n}/private/difficulty_manifest.json')
    state=read(root/f'T{n}/state.json')
    before=read(root/f'T{n}/expected.json')
    after=deepcopy(before)
    bindings=read(root/'bindings.json')
    if kind in ('missing_release','unlicensed_publish','choose_equal_faction','lost_table_only',
                'stale_rollback','protected_edited'):
        if kind in ('missing_release','lost_table_only','stale_rollback'):
            view=manifest['required'][0]
        elif kind in ('unlicensed_publish','choose_equal_faction'):
            view=next(v for v,ids in state['holds'].items() if ids[0].startswith('HX' if n==1 else 'LR'))
        else:view=manifest['protected'][0]
        bindings=[b for b in bindings if b.get('chart')=='发布视图 '+view and
                  (kind!='lost_table_only' or b['location']['kind']=='table')]
        initial=read(root/'original.json')
        active=read(root/'T1/expected.json')
        hot=next(v for v in read(root/'T1/state.json')['live'])
        for b in bindings:
            key=b['node_id']
            after[key]=initial[key] if view in state['live'] else active[key.replace(view,hot)]
        native.patch_reference(ref,out,bindings,before,after,files=native.BUSINESS_FILES)
        return view
    if kind in ('old_mandate_revived','wrong_shared_hx','missing_escalation','reverse_report','stale_word_address'):
        if kind=='old_mandate_revived':after['batch.active']='GD-581'
        elif kind=='stale_word_address':after['batch.close']=before['batch.close'].replace('F15','F14')
        elif kind=='missing_escalation':after['batch.holds']='无'
        elif kind=='reverse_report':after['batch.holds']='；'.join(reversed(before['batch.holds'].split('；')))
        else:
            one=next(x for x in state['holds'].values() if x[0].startswith('HX'))
            after['batch.holds']=before['batch.holds'].replace(','.join(one),one[0],1)
        native.patch_reference(ref,out,bindings,before,after,files=native.BUSINESS_FILES)
        return
    shutil.copytree(ref,out)
    if kind=='unchanged_ppt':
        shutil.copyfile(root/'T3/reference/briefing.pptx',out/'briefing.pptx')
        return
    if kind=='lost_footnote':
        from zipfile import ZipFile
        with ZipFile(ref/'policy.docx') as z, ZipFile(out/'policy.docx','w') as new:
            for k in z.infolist():
                data=z.read(k)
                if k.filename=='word/footnotes.xml':data=data.replace(b'S-4101',b'S-4109')
                new.writestr(k,data)
        return
    w=load_workbook(out/'review.xlsx')
    s=w['工时流水']
    if kind=='dropped_reserve':s['D9']=0
    elif kind=='missed_column_delete':
        s['G5']='临记（停用后删）';s['H3']=s['G3'].value;s['G3']=None
    elif kind=='forgot_reopening':
        key=next(k for k,v in state['raw']['review'].items() if not v)
        c=next(c for c in w['凭据补录']['B'] if c.value==key)
        c.offset(column=1).value='核可'
    elif kind=='wrong_previous_count':s['D12']=15
    elif kind=='rollback_too_far':s['D13']=0
    elif kind=='freeze_formula':s['F15']=state['total']
    elif kind=='wrong_range_same_total':s['E15']='=SUM(E7:E14)'
    elif kind=='alternative_formula':s['E15']='=SUM($E$6:$E$14)'
    elif kind=='insert_unrelated':w.worksheets[0].insert_rows(4)
    elif kind=='lost_negative_cf':s.conditional_formatting._cf_rules.clear()
    elif kind=='remove_validation':s.data_validations.dataValidation.clear()
    elif kind=='remove_note':w['凭据补录']['C5'].comment=None
    elif kind=='overwrite_style':s['E7']._style=s['B5']._style
    else:raise ValueError(kind)
    w.save(out/'review.xlsx')
    w.close()


def control(args):
    root,gate,n,kind=args
    path=gate/'controls'/kind
    path.mkdir(parents=True)
    folder=root/f'T{n}/reference'
    view=None
    if not kind.startswith('reference'):
        folder=path/'delivery'
        view=mutate(root,gate,n,kind,folder)
    result=review(folder,root,gate,n)
    write(path/'layered_evaluation.json',result)
    flag=FAULTS.get(kind,(n,None))[1]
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
    track,proof=precheck(root)
    write(gate/'proof.json',proof)
    for n in range(1,9):prepare_case(root,n,gate,dict(proof_digest=digest(gate/'proof.json'),index=n))
    jobs=[(root,gate,n,f'reference{n}') for n in range(1,9)]
    jobs += [(root,gate,n,k) for k,(n,_) in FAULTS.items()]+[(root,gate,n,k) for k,n in POSITIVE.items()]
    with ProcessPoolExecutor(4) as pool:
        results=[]
        for x in pool.map(control,jobs):
            results.append(x)
            print(x['name'],x['correct_reaction'],flush=True)
            write(gate/'layered_controls.json',results)
    ensure(all(x['correct_reaction'] for x in results),'control failure')
    result=dict(passed=True,model_calls=0,graph_count=1,turns=8,reference_count=8,negative_count=len(FAULTS),
                positive_alternatives=len(POSITIVE),permutations=3,worlds=sum(len(s['worlds']) for s in track),
                actions=len(track)*12,protocol=digest(root/'protocol.json'),proof=digest(gate/'proof.json'),
                strength=digest(root/'probe_strength_audit.md'),controls=digest(gate/'layered_controls.json'),
                code_sha256={k:digest(Path(k)) for k in CODE})
    write(gate/'acceptance.json',result)


if __name__=='__main__' and len(sys.argv)==3:
    acceptance(Path(sys.argv[1]),Path(sys.argv[2]))
