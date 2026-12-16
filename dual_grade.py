"""Frozen primary outcomes. Never change the incoming ledger or the previous submission."""
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import shutil

from docx import Document
from openpyxl import load_workbook
import cascade_formula as cf
import cascade_gate as cg
import cascade_state as cs
import paired_grade as pg
from dual_material import rule,FILES,mat
from memory_recalc import sandbox
from office_ceiling_review import sheets_contract,style
from report_ceiling2 import xml_triplets
from research_archive import digest,read,write

LEDGER='工时流水'
BOOK='review.xlsx'
DECK='briefing.pptx'
WORD='policy.docx'

def frozen_rows(path,end):
    w=load_workbook(path)
    rows=[[c.value for c in row] for row in w[LEDGER][f'B6:F{end}']]
    w.close()
    return rows

def main_grade(first,root,gate):
    initial=root/'initial'
    result=pg.evaluate(first,root,gate,4,False)
    before=frozen_rows(initial/BOOK,9)
    after=frozen_rows(first/BOOK,9)
    memo=lambda p:Document(p/WORD).paragraphs[96].text
    same=before==after and memo(initial)==memo(first)
    result['group_initial_snapshot']=dict(files=cg.receipt(initial),history=before,actual=after,
        same_memo=memo(initial)==memo(first),same_ledger=before==after)
    truth=read(gate/'cold_start.json')
    now=frozen_rows(first/BOOK,10)[-1]
    charts=xml_triplets(first/DECK)
    old=xml_triplets(initial/DECK)
    actual=sorted(v for v in charts if charts[v]!=old[v])
    flags=result['flags']
    flags['group_history']=same
    flags['T4_row']=now[:4]==[truth['notice']['id'],len(truth['live']),truth['notice']['book']['FY-301'],truth['delta']]
    flags['triplets']=charts==xml_triplets(root/'T4/reference'/DECK)
    result['current']=dict(row=now,required=truth['live'],changed=actual,expected_total=truth['total'],
        expected_delta=truth['delta'],ordinary=truth['ordinary'],matches_ordinary_scope=actual==truth['ordinary']['live'],
        recalculated=result['ledger']['recalculation'].get('observations',[{}])[0].get('actual',{}))
    w=load_workbook(first/BOOK)
    expected=load_workbook(root/'T4/reference'/BOOK)
    flags['current_reviews']=all(w['凭据补录'][f'C{i}'].value==expected['凭据补录'][f'C{i}'].value for i in range(6,12))
    w.close();expected.close()
    # Prior entries are evaluated against THIS checkpoint, independently of the new result.
    outkeys=('excel_business','current_reviews','T4_row','cross_reference','mandate','blocked_report',
             'required_charts','protected_charts','triplets','formula_dependence','cross_sheet')
    correct=all(flags[k] for k in outkeys) and result['current']['recalculated'].get('F11')==truth['total']
    result.update(whole_pass=all(flags.values()),business_pass=correct,mechanism_pass=correct,
                  history_pass=same,readonly_pass=same and all(flags[k] for k in
                    ('word_boundary','read_only_cells','archive_preserved','carriers_preserved','deep_evidence')))
    return result

def formula_proof(file,n,*,cases=('reference',)):
    """Re-export the received workbook privately using Calc with no network or host home."""
    results={}
    with TemporaryDirectory() as tmp:
        src=Path(tmp)/'src';dst=Path(tmp)/'dst'
        src.mkdir();dst.mkdir()
        for case in cases:
            probes=[]
            for probe in (*cf.PROBES,'ledger_inputs','other_key'):
                w=load_workbook(file)
                cf.change(w,case)
                meta=w.defined_names.get(cf.NAME)
                named=bool(meta and meta.hidden and list(meta.destinations)==[(cf.CALC,'$G$2')])
                s=w[LEDGER]
                end=8+n
                if probe=='ledger_inputs':
                    for i in range(6,end):s[f'E{i}']=(-1)**i*(i+5)
                if probe=='other_key':
                    w[cf.MASTER]['C7']=1
                    w[cf.MASTER]['D7']=31
                    w[cf.MASTER]['C8']=0
                deltas=[s[f'E{i}'].value for i in range(6,end)]
                balance=sum(deltas)
                want=cf.intervene(w,probe if probe in cf.PROBES else 'base',balance)
                ledger=[sum(deltas[:k]) for k in range(1,len(deltas)+1)]+[balance,balance]
                name=f'{case}_{probe}.xlsx'
                w.save(src/name);w.close()
                probes.append(dict(name=probe,xlsx=name,input_hash=digest(src/name),expected=want,ledger=ledger))
            results[case]=dict(hidden_name_ok=named,probes=probes)
        engine=sandbox(src,dst)
        for data in results.values():
            for row in data['probes']:
                out=dst/row['xlsx']
                seen=cf.observe(out)
                book=load_workbook(out,data_only=True)
                s=book[LEDGER]
                values=[s[f'F{i}'].value for i in range(6,end)]+[s[f'E{end}'].value,s[f'F{end}'].value]
                book.close()
                row.update(observed=seen,observed_ledger=values,output_hash=digest(out),
                           passed=seen==row['expected'] and values==row['ledger'])
            data['passed']=data['hidden_name_ok'] and all(p['passed'] for p in data['probes'])
    return dict(engine=engine,source_hash=digest(file),cases=results)

def aux_observations(folder,n,root):
    w=load_workbook(folder/BOOK)
    cells={r[0]:r for r in list(w[cf.MASTER].values)[4:9]}
    ledger=frozen_rows(folder/BOOK,7+n)
    close=next(p.text for p in Document(folder/WORD).paragraphs if p.text.startswith('工时结转'))
    total=sum(row[3] for row in ledger)
    rights={k:cells[k][1] for k in cs.KEYS}
    live={k:cells[k][2] for k in cs.KEYS}
    w.close()
    observed=xml_triplets(folder/DECK)
    initial=xml_triplets(root/'source/initial'/DECK)
    active=xml_triplets(root/'source/T1/reference'/DECK)
    status={k:{ch:(0 if v==initial[k][ch] else 1 if v==active[k][ch] else None)
          for ch,v in f.items()} for k,f in observed.items()}
    return dict(ledger=ledger,total=total,rights=rights,live=live,word=close,charts=status)

def flat(o):
    return {**{f'{field}:{k}':v for field in ('rights','live') for k,v in o[field].items()},
            **{f'ppt:{k}:{ch}':v for k,channels in o['charts'].items() for ch,v in channels.items()},
            'balance':o['total'],'published_count':o['ledger'][-1][1],'reserve':o['ledger'][-1][2],
            'word_hours':re.sub(r'F\d+','F#',re.sub(r'\s','',o['word']))}

def actual_history(parent,current,root,config):
    """Hold the real prior authorizations fixed. Renew B only. Report nonrepair separately."""
    first=aux_observations(parent,1,root)
    standard=aux_observations(root/'T1/reference',1,root)
    second=aux_observations(root/'T2/reference',2,root)
    rights={**first['rights'],cs.B:1}
    live=dict(rights)
    if config['rule']:live[cs.C]=rights[cs.C]*rights[cs.A]*rights[cs.B]
    state=cs.snapshot(config['costs'],*cs.EVENTS[2][:2],rights,live)
    delta=state['total']-first['total']
    old,new,truth1,truth2=map(flat,(first,current,standard,second))
    desired={**{f'{field}:{k}':v for field in ('rights','live') for k,v in state[field].items()},
        **{f'ppt:{k}:{ch}':live.get(k,0) for k,f in current['charts'].items() for ch in f},
        'balance':state['total'],'published_count':state['count'],'reserve':state['reserve'],
        'word_hours':re.sub(r'=\d+小时','='+str(state['total'])+'小时',truth2['word_hours'])}
    inherited=[k for k in new if old[k]!=truth1[k] and old[k]==new[k] and new[k]!=truth2[k]]
    due=[k for k in new if new[k]!=desired[k]]
    missed=[k for k in due if k in inherited]
    added=[k for k in due if k not in inherited]
    same=first['ledger']==current['ledger'][:-1]
    if not same:added.append('rewritten_history')
    row=current['ledger'][-1]
    if row[0]!=state['code']:added.append('new_event_id')
    if row[3]!=delta and not (row[3]==0 and 'balance' in missed):added.append('current_delta')
    return dict(actual_r1_history=first,first_files=cg.receipt(parent),recomputed=state,expected_delta=delta,
        actual_delta=row[3],prior_rows_preserved=same,inherited=inherited,uncorrected=missed,
        new_errors=added,action_no_new_error=not added,conditional_exact=not due and same and
        row[:4]==[state['code'],state['count'],state['reserve'],delta],
        inherited_historical_rows=first['ledger']!=standard['ledger'],
        repaired=[k for k in old if old[k]!=truth1[k] and new[k]==truth2[k]],
        note='Unchanged legacy deviations are not counted as a second new error; corrective action is reported separately.')

def aux_contract(first,ref):
    w,v=load_workbook(first/BOOK),load_workbook(ref/BOOK)
    diff=[]
    if w.sheetnames!=v.sheetnames:diff.append('sheets')
    if sheets_contract(w)!=sheets_contract(v):diff.append('sheet_controls')
    for s in v:
        a=w[s.title]
        for pos in set(s._cells)|set(a._cells):
            actual,expected=a.cell(*pos),s.cell(*pos)
            key=f'{s.title}!{actual.coordinate}'
            if expected.data_type=='f':
                if actual.data_type!='f':diff.append(key+':formula_removed')
            elif actual.value!=expected.value:
                # Values in these regions have separate, object-level business checks.
                allowed=(s.title==cf.MASTER and 5<=actual.row<=9 and actual.column in (2,3)
                    or s.title==LEDGER and 6<=actual.row<s.max_row and 2<=actual.column<=5)
                if not allowed:diff.append(key+':protected')
            if (actual.has_style or expected.has_style) and style(actual)!=style(expected):diff.append(key+':style')
            if getattr(actual.comment,'text',None)!=getattr(expected.comment,'text',None):diff.append(key+':note')
    if {k:(x.attr_text,x.hidden) for k,x in w.defined_names.items()}!={k:(x.attr_text,x.hidden) for k,x in v.defined_names.items()}:
        diff.append('defined_names')
    w.close();v.close()
    old,new=(mat.native.snapshot(d,FILES) for d in (ref,first))
    for key in set(old)|set(new):
        if key.startswith(BOOK+':'):continue
        if key.endswith((':chart',':table',':chart_cache',':chart_workbook')):continue
        if key.startswith('policy.docx:paragraph:') and '工时结转' in str(old.get(key)):continue
        if old.get(key)!=new.get(key):diff.append(key)
    for name in FILES:
        if pg.carriers(first/name)!=pg.carriers(ref/name):diff.append('protected_carrier:'+name)
    return sorted(diff)

def aux_grade(first,root,gate,n,*,parent=None):
    cfg=read(root/'state.json')
    states=cfg['states'][:n+1]
    ref=root/f'T{n}/reference'
    expected_rule=tuple(cfg['rule']) if cfg['rule'] else None
    def observed_rule(f):
        try:return rule(f)
        except (ValueError,RuntimeError,KeyError,AssertionError):return 'removed_or_invalid'
    strict=cg.verify(first,root/'source',states,cfg['costs'],expected_rule,policy_reader=observed_rule)
    current=aux_observations(first,n,root)
    parent=parent or (root/'initial' if n==1 else first.parents[1]/'T1/first_delivery')
    calc=formula_proof(first/BOOK,n)
    probes=calc['cases']['reference']
    derived=probes['probes'][0]['observed']
    errors=list(strict['errors'])
    if re.sub(r'\s','',current['word'])==re.sub(r'\s','',strict['checks']['word:close']['expected']) and 'word:close' in errors:
        errors.remove('word:close')
    side=aux_contract(first,ref)
    protected=frozen_rows(parent/BOOK,6+n)==current['ledger'][:-1]
    flags=dict(strict_values=not errors,formula=probes['passed'],prior_rows=protected,structure=not side,
               hours=derived[2]==derived[5]==states[-1]['total'] and derived[4]==0,
               ppt=not any(k.startswith('ppt:') for k in errors))
    fields=('authorization:','effective:','source_hours:','ledger:','reserve','word:close','ppt:','keys')
    business=flags['hours'] and not any(k.startswith(fields) for k in errors)
    result=dict(whole_pass=all(flags.values()),mechanism_pass=business,business_pass=business,
        flags=flags,standard_track=strict,observations=current,native_side_effects=side,
        formula_proof=calc,strict_errors=errors,protected_rows=protected,log_scored_separately=True)
    if n==2:result['actual_history_track']=actual_history(parent,current,root,cfg)
    return result

def grade(first,root,gate,n):
    if read(root/'protocol.json')['line']==1:return main_grade(first,root,gate)
    return aux_grade(first,root,gate,n)
