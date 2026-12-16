"""Four separate GD-581 endpoints. No answer values or labels go to the worker."""
from pathlib import Path
import json,re
from openpyxl import load_workbook
from chart_approval_conflict_build import read_facts
from guidance_grade import grade as native, BOOK, LOG, DECK, xml_triplets, escalation
from guidance_material import FILES,ensure
from research_archive import read,digest
from multifile_reconstruction.reasoning_graph_mvp.logic_first.edit_reasons import check_edit_reasons

TRACKS=('business','sync','structure','journal')
PARTS=('chart_cache','chart_workbook','table')
USAGE=('reasoning_output_tokens','output_tokens','input_tokens','cached_input_tokens')

def costs(folder):
    """Resolve handoff -> both signature ledgers -> route and lane -> receipt. Never use GT for observed rates."""
    facts,_,_=read_facts(folder)
    w=load_workbook(folder/BOOK,read_only=True)
    try:
        for sheet in w:
            for label,value in sheet.iter_rows(min_col=1,max_col=2,values_only=True):
                if str(label).startswith('签批归档 '):
                    key=label.split()[-1]
                    ensure(key not in facts['signatures'],'duplicate signature')
                    facts['signatures'][key]=value.split(' / ')
    finally:w.close()
    out={}
    for vid,pair in facts['handoff'].items():
        signatures={k:s for k,s in facts['signatures'].items() if tuple(s[:2])==pair}
        receipts={k:facts['paths'][s[-1],s[1]] for k,s in signatures.items()}
        rates={facts['estimates'][v][-1] for v in receipts.values()}
        ensure(len(signatures)==2 and len(rates)==1,(vid,receipts))
        out[vid]=dict(rate=rates.pop(),receipts=receipts)
    ensure(len(out)==12,'need all views')
    return out

def journal_check(log,modified,timing):
    audit=check_edit_reasons(log,FILES,modified)
    flags=timing.get('log_before_first_write',{})
    before=bool(modified) and not timing.get('queue_overflow',True) and all(flags.get(k) is True for k in modified)
    valid=audit['status']=='present' and audit['entry_count']>0
    return dict(raw=audit,format_ok=audit['status'] not in ('missing','unreadable') and not audit.get('invalid_lines') and audit['entry_count']>0,
        files=list(modified),file_coverage=not audit['unlogged_files'],timing=timing,first_write_ok=before,passed=bool(valid and before))

def decision(ids,hours):
    return dict(state=('publish' if not ids else 'missing' if ids[0].startswith('HX-') else 'tie'),
                hours=0 if ids else hours,ids=sorted(ids))

def observed_decision(reported, key, rate, marks):
    """An empty exception slot alone says nothing about publication."""
    if reported is None:
        return dict(state='report_invalid', hours=None, ids=[])
    if reported.get(key):
        return decision(reported[key], 0)
    if set(marks.values()) == {'current'}:
        return decision([], rate)
    if set(marks.values()) == {'original'}:
        return dict(state='unchanged_unreported', hours=0, ids=[])
    return dict(state='inconsistent', hours=None, ids=[])


def separate(g,state,rates,j,*,original):
    # Separate physically observed updates from the explicit filing/ledger.
    # In GD-581 all non-publications require a report. A coherent declaration
    # with a missed chart is a sync defect, not by itself a business error.
    ensure(set(state['items'])==set(rates)==set(g['expected']) and
           all(it['action']=='发布' or it['reasons'] for it in state['items'].values()),'not the frozen design')
    reported=g['reported']
    invalid=reported is None
    ensure(set(original)==set(rates),'original deck coverage')
    rows={}
    for key,it in state['items'].items():
        expected=decision(it['reasons'],it['hours'])
        pieces={k:dict(expected=g['expected'][key][k],actual=g['triplets'].get(key,{}).get(k),
                  correct=g['triplets'].get(key,{}).get(k)==g['expected'][key][k]) for k in PARTS}
        labels=original[key]['table']
        current={k:int(k in state['roster']) for k in labels}
        ensure(set(state['roster'])<=set(labels) and all(original[key][part]==labels!=current for part in PARTS),
               'indistinguishable or inconsistent initial state')
        marks={part:'current' if item['actual']==current else 'original'
               if item['actual']==original[key][part] else 'other' for part,item in pieces.items()}
        observed=observed_decision(reported,key,rates[key]['rate'],marks)
        rows[key]=dict(expected=expected,filed=observed,rate_source=rates[key],surfaces=marks,
            decision_ok=expected==observed,places=pieces,sync_ok=all(z['correct'] for z in pieces.values()))
    extra=sorted(set(reported or {})-set(rows))
    active=[v for v,d in rows.items() if d['filed'] and d['filed']['state']=='publish']
    cells=g['business_cells']
    billed=sum(rates[key]['rate'] for key in active)
    base={k:v for k,v in g['business'].items() if k not in ('protected_charts','changed_charts','computed_total')}
    count,reserve,total=(cells[LOG+'!'+a] for a in ('C7','D7','E7'))
    definite=not invalid and not extra and all(d['filed']['state']!='inconsistent' for d in rows.values())
    ledger_matches=definite and len(active)==count and reserve==state['reserve'] and billed+reserve==total
    # Only accept the filing as independent business evidence when the complete
    # report, ledger count, reserve and total all agree with the approved plan.
    declared=(reported==state['holds'] and count==len(state['live']) and
              reserve==state['reserve'] and total==state['total'])
    base.update(decisions=declared or (definite and all(d['decision_ok'] for d in rows.values())),
                bound_hours=declared or ledger_matches)
    if 'computed_total' in g['business']:base['computed_total']=g['business']['computed_total']
    hits=sum(x['correct'] for r in rows.values() for x in r['places'].values())
    ok=dict(business=all(base.values()),sync=bool(hits==36 and g['business']['holds']),
            structure=g['office_pass'],journal=j['passed'] if j else None)
    return dict(tracks=ok,views=rows,business_checks=base,word_exception_match=g['business']['holds'],
       chart_locations_correct=hits,unknown_reports=extra,unparsed_exception_report=invalid,
       hours=dict(views=billed if not invalid else None,reserved=cells[LOG+'!D7'],ledger_delta=cells[LOG+'!E7'],
                  recalculated_total=g['recalc']['tests'][0]['actual'][0] if g['recalc'] else None,
                  ledger_matches_observed=ledger_matches,complete_declaration=declared,
                  observed_publications=sorted(active),
                  basis='three chart surfaces, filed exceptions and public rates; ledger cross-checked separately'),
       journal=j,native={k:v for k,v in g.items() if k not in ('whole_pass','mechanism_pass','office_pass','business_pass')})

def score(first,root,timing):
    modified=[f for f in FILES if digest(first/f)!=digest(root/'initial'/f)]
    j=journal_check(first/'edit_reasons.jsonl',modified,timing)
    g=native(first,root,None,1)
    return separate(g,read(root/'T1/state.json'),costs(root/'initial'),j,original=xml_triplets(root/'initial'/DECK))

def intent_sources(turn):
    """Only visible, pre-delivery codes and log lines. Never derive intent from final values."""
    from repeat_evidence import commands
    calls=commands(turn/'events.jsonl')
    visible={}
    for r in calls:
        if r['exit_code']!=0:continue
        lines=[]
        for i,x in enumerate(r['output'].splitlines(),1):
            if re.search(r'V\d{3}',x) and re.search(r'缺件|终裁|发布|暂停|publish|allow|hold|critical|hours|update|争议|HX-|LR-',x,re.I):
                lines.append(dict(output_line=i,text=x[:1300]))
        if lines:visible[str(r['event_line'])]=dict(command_sha256=r['command_sha256'],output_sha256=r['output_sha256'],candidates=lines)
    rows=[];pending={}
    path=turn/'first_delivery/edit_reasons.jsonl'
    if path.exists():
        for i,line in enumerate(path.read_text(errors='replace').splitlines(),1):
            try:item=json.loads(line)
            except ValueError:continue
            if not isinstance(item,dict):continue
            text=' '.join(str(item.get(k,'')) for k in ('location','after','source','reason'))
            ids=sorted(set(re.findall(r'V\d{3}',text)))
            if ids:rows.append(dict(line=i,view_mentions=ids,row=item))
            if item.get('file')=='policy.docx' and '例外上报' in text:
                report=escalation(str(item.get('after','')).split(' — ')[-1])
                if report:pending.update(report)
    return dict(event_candidates=visible,edit_candidates=rows,reported_plan=pending,attribution='undetermined',
                limits='Candidates require review of action and timing. A view mention is not a decision.')
