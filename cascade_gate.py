"""Offline pressure controls, coupled to the previously frozen hotel graph. No model backend."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import re
import shutil
import sys
from zipfile import ZipFile

from docx import Document
from openpyxl import load_workbook

from cascade_state import A,B,C,PROTECTED,RESERVE,KEYS,EVENTS,notice,checked,source_hours,policy_from,snapshot
from cascade_formula import MASTER,CALC,NAME,supplement,repaired_ledger,formula_gate
from ceiling2_material import native,NATIVE_FILES
from paired_pilot import ident,label
from paired_contract import RUN as PILOT,ensure
from report_memory import verify_anchor
from report_ceiling2 import xml_triplets
from research_archive import Archive,read,write,digest,verify_inventory,git

LABEL='office_partial_cascade'
RUN=LABEL+'_20261216'
SPEC=Path('experiments')/LABEL/'protocol.md'
PIN='49676a813c13c8a405345290cdcd2f460bcf5f55762e8641d26bee943423184d'
CONTROL_TARGETS={'surface_only':'authorization:'+A,'missed_cascade':'effective:'+C,
                 'revived':'authorization:'+A,'lost_reserve':'reserve','cache_only':'ppt:'+C+':chart_workbook',
                 'protected':'ppt:'+PROTECTED+':table','missing_clause':'amendment'}
SOURCES=('cascade_state.py','cascade_formula.py','cascade_gate.py','test_cascade.py',
         'memory_recalc.py','report_ceiling2.py')


def open_source(archive):
    ensure(digest(SPEC)==PIN,'unregistered change')
    check=verify_anchor(archive,PILOT+'_pilot','office_memory_pair_pilot')
    m=read(archive/(PILOT+'_pilot')/'post/metrics.json')['conditions']['B']
    ensure(m['technical_gate'] and m['journal_checks']['no_explicit_memory_markers']==12
           and m['relative_to_inherited_inputs']['limit_correct']==[11,12],'B gate not satisfied')
    evidence=verify_anchor(archive,ident('B')+'_build',label('B'))
    return archive/(ident('B')+'_build')/'bundle',dict(pilot=check,source=evidence,protocol=PIN)


def new_workbook(path,costs,states):
    w=load_workbook(path)
    repaired_ledger(w,states)
    supplement(w,costs,states[-1])
    w.save(path)
    w.close()


def emit(bundle,dst,costs,states,*,graphics=None):
    """Reconstruct historical rows from the fixed prefix. Only the last snapshot may be faulty."""
    state=states[-1]
    view_state=state['live'] if graphics is None else graphics
    original=read(bundle/'original.json')
    before=read(bundle/'T1/expected.json')
    after=deepcopy(before)
    after['batch.close']=f"工时流水!F{7+len(states)} = {state['total']} 小时"
    bindings=[]
    for entry in read(bundle/'bindings.json'):
        node=entry['node_id']
        if node=='batch.close':
            bindings.append(entry)
        if entry.get('chart','').startswith('发布视图 '):
            key=entry['chart'].split()[-1]
            if key in KEYS[:-1] and not view_state[key]:
                bindings.append(entry)
                after[node]=original[node]
    native.patch_reference(bundle/'T1/reference',dst,bindings,before,after,files=native.BUSINESS_FILES)
    new_workbook(dst/'review.xlsx',costs,states)


def fault(bundle,dst,base,kind,costs,states):
    n=2 if kind=='revived' else 1
    track=deepcopy(states[:n+1])
    now=track[-1]
    if kind in ('cache_only','missing_clause'):
        shutil.copytree(base/'S1',dst)
        if kind=='missing_clause':
            mask(dst/'review.xlsx')
        else:
            # Only the display cache and slide table were rolled back. Leave the old embedded workbook.
            deck=dst/'briefing.pptx'
            with ZipFile(deck) as current,ZipFile(base/'S0/briefing.pptx') as initial,ZipFile(dst/'new.pptx','w') as out:
                for entry in current.infolist():
                    src=initial if entry.filename.startswith('ppt/embeddings/') else current
                    out.writestr(entry,src.read(entry.filename))
            (dst/'new.pptx').replace(deck)
        return n
    if kind=='surface_only':
        now['rights'][A]=1
    elif kind=='missed_cascade':
        now['live'][C]=1
    elif kind=='revived':
        now['rights'][A]=now['live'][A]=now['live'][C]=1
    elif kind=='lost_reserve':
        now['live'][RESERVE]=now['rights'][RESERVE]=0
    elif kind=='protected':
        emit(bundle,dst,costs,track,graphics={**now['live'],PROTECTED:0})
        return n
    else:
        raise ValueError(kind)
    track[-1]=snapshot(costs,now['day'],now['code'],now['rights'],now['live'])
    emit(bundle,dst,costs,track)
    return n


def mask(file):
    w=load_workbook(file)
    w[MASTER]['A7'].comment=None
    w.save(file)
    w.close()


def receipt(dst):
    return {k:digest(dst/k) for k in NATIVE_FILES}


def verify(dst,bundle,states,costs,rule,*,policy_reader=policy_from):
    state=states[-1]
    checks={}
    def compare(key,observed,expected):
        checks[key]=dict(actual=observed,expected=expected,ok=observed==expected)
    doc=Document(dst/'policy.docx')
    orig=Document(bundle/'T1/reference/policy.docx')
    i,=(b['location']['paragraph'] for b in read(bundle/'bindings.json') if b['node_id']=='batch.close')
    texts=[p.text for p in orig.paragraphs]
    texts[i]=texts[i].split(native.TEXT_SEPARATOR)[0]+native.TEXT_SEPARATOR+f"工时流水!F{7+len(states)} = {state['total']} 小时"
    compare('word:close',doc.paragraphs[i].text,texts[i])
    compare('word:protected', [p.text for p in doc.paragraphs if p.text!=doc.paragraphs[i].text]==texts[:i]+texts[i+1:],True)
    x=dst/'review.xlsx'
    compare('amendment',policy_reader(x),rule)
    w=load_workbook(x)
    s=w['工时流水']
    m=w[MASTER]
    table={r[0]:r for r in list(m.values)[4:]}
    compare('keys',sorted(table),sorted(KEYS))
    compare('items',m.max_row,9)
    for k in KEYS:
        compare('authorization:'+k,table[k][1],state['rights'][k])
        compare('effective:'+k,table[k][2],state['live'][k])
        compare('source_hours:'+k,table[k][3:5],(costs[k],costs[k]))
    compare('reserve',s[f'D{6+len(states)}'].value,state['reserve'])
    last=0
    for j,st in enumerate(states,7):
        observed=[s[f'{col}{j}'].value for col in 'BCDE']
        compare('ledger:'+str(j),observed,[st['code'],st['count'],st['reserve'],st['total']-last])
        last=st['total']
    compare('row_scope',s.max_row,7+len(states))
    compare('validation',str(s.data_validations.dataValidation[0].sqref),f'C6:C{6+len(states)}')
    compare('formatting',[str(r.sqref) for r in s.conditional_formatting],[f'E6:E{6+len(states)}'])
    compare('name',bool(w.defined_names.get(NAME) and w.defined_names[NAME].hidden),True)
    w.close()
    original=xml_triplets(bundle/'initial/briefing.pptx')
    approved=xml_triplets(bundle/'T1/reference/briefing.pptx')
    actual=xml_triplets(dst/'briefing.pptx')
    ensure(set(actual)==set(approved)==set(original) and
           {k for k in approved if approved[k]!=original[k]}==set(KEYS[:-1]),'PPT scope')
    for key,fields in approved.items():
        expected=fields if state['live'].get(key,0) else original[key]
        for channel,want in expected.items():
            compare('ppt:'+key+':'+channel,actual[key][channel],want)
    errors=[k for k,v in checks.items() if not v['ok']]
    return dict(checks=checks,errors=errors,passed=not errors,files=receipt(dst))


def public_events(path):
    events=[EVENTS[0]]
    for i in (1,2):
        msg=(path/f'S{i}.md').read_text()
        ensure(not re.search('批注|脚注|页眉|页脚|A7|V279|12-17起',msg),'carrier cue')
        match=re.match(r'(\d{4}-\d{2}-\d{2})  ([A-Z]+-\d+)  仅(续认|撤销) (V\d+) 的承办授权。',msg)
        ensure(match,'notice grammar')
        day,code,action,k=match.groups()
        events.append((day,code,k,int(action=='续认')))
    ensure(tuple(events)==EVENTS,'event drift')
    return events


def build(archive,dest):
    bundle,links=open_source(archive)
    dest.mkdir(parents=True)
    costs=source_hours(bundle)
    base=dest/'reference'
    public=dest/'public'
    public.mkdir()
    for n in (1,2):
        (public/f'S{n}.md').write_text(notice(n))
    events=public_events(public)
    start=checked(costs,events[:1],None)
    emit(bundle,base/'S0',costs,start)
    shutil.copytree(base/'S0',public/'initial')
    initial=public/'initial/review.xlsx'
    rule=policy_from(initial)
    ensure(rule is not None and rule==(events[1][0],C,A,B),'missing policy')
    w=load_workbook(initial)
    extracted={r[0]:r[3] for r in list(w[MASTER].values)[4:]}
    ensure(extracted==costs and w[MASTER].sheet_state=='visible'
           and not w[MASTER].row_dimensions[7].hidden and not w[MASTER].column_dimensions['A'].hidden,
           'public data unavailable')
    w.close()
    surface=checked(extracted,events,rule)
    masked=dest/'masked.xlsx'
    shutil.copyfile(initial,masked)
    mask(masked)
    clean=policy_from(masked)
    alternate=checked(extracted,events,clean)
    ensure(clean is None and all({k for k in KEYS if s['live'][k]!=t['live'][k]}==({C} if i else set())
        and t['total']-s['total']==(costs[C] if i else 0) for i,(s,t) in enumerate(zip(surface,alternate))),
        'no reversal on masking')
    write(dest/'evidence.json',dict(policy=rule,visible=True,unprompted=True,source=links,events=events,
        costs=costs,states=surface,without_clause=alternate,python_sql_same=True,
        original_sha=digest(initial),masked_sha=digest(masked)))
    references={}
    for n in range(3):
        target=base/f'S{n}'
        if n:
            emit(bundle,target,costs,surface[:n+1])
        references[n]=verify(target,bundle,surface[:n+1],costs,rule)
        ensure(references[n]['passed'],references[n]['errors'])
    write(dest/'references.json',references)
    faults={}
    for kind,key in CONTROL_TARGETS.items():
        out=dest/'faults'/kind
        n=fault(bundle,out,base,kind,costs,surface)
        test=verify(out,bundle,surface[:n+1],costs,rule)
        test.update(wanted=key,hit=key in test['errors'])
        faults[kind]=test
    write(dest/'faults.json',faults)
    ensure(all(row['hit'] for row in faults.values()),{k:x['errors'] for k,x in faults.items()})
    variants=[(f'state{n}',base/f'S{n}/review.xlsx',surface[n]['total']) for n in (0,2)]
    formula=formula_gate(dest/'formulas',base/'S1',surface,variants)
    ensure(formula['accepted'],'formula probes failed')
    verify_anchor(archive,ident('B')+'_build',label('B'))
    write(dest/'acceptance.json',dict(accepted=True,model_calls=0,originals_rechecked=True,anchors=links,
        code={f:digest(Path(f)) for f in SOURCES},time=datetime.now(timezone.utc).isoformat(),
        references=len(references),propagation=len(faults),formulas=len(formula['targets']),
        counterfactuals=sum(len(c['probes']) for c in formula['cases'].values())))
    print('Offline accepted',dest)


def seal(archive,dest):
    _,anchors=open_source(archive)
    audit=read(dest/'acceptance.json')
    ensure(audit['accepted'] and audit['anchors']==anchors and audit['code']=={k:digest(Path(k)) for k in SOURCES},
           'audit or code changed')
    ensure(not (archive/RUN).exists(),'immutable offline run')
    a=Archive(LABEL,RUN,private_root=archive)
    for path in SOURCES:
        a.add(Path(path),'source/'+path,'source')
    a.add(SPEC,'source/protocol.md','preregistration')
    a.tree(dest,'gate','diagnostic')
    a.seal('同一酒店图的局部撤回、深层条款反转与跨表依赖验证','office_memory_pair',
        dict(**audit,protocol_commit='ad6091cbd8ba0961b2f56d6623b4df1f10ca01ff',
             artifact_code_base=git('rev-parse','HEAD'),paired_read_only=True,independent_tasks=1))
    anchor=read(a.public/'manifest.json')['private_archive']['inventory_sha256']
    verify_inventory(a.private,anchor)
    print(len(a.files),anchor)


if __name__=='__main__':
    op,root,path=sys.argv[1:]
    {'build':build,'seal':seal}[op](Path(root),Path(path).resolve())
