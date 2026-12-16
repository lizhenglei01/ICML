"""Reconstruct the discrepancy from native sources and actual deliveries. No model calls."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import json
import re

from pptx import Presentation
from ceiling2_material import recover, footnote
from ceiling2_policy import resolve, independent, mapped, trajectory, plan, operational, v1
from paired_contract import ARMS
from paired_pilot import ident
from report_ceiling2 import xml_triplets
from research_archive import read, digest


def operational_code(turn):
    """Keep line references and only executed policy comparisons, never latent reasoning."""
    trace = turn/'events.jsonl'
    rows = []
    for i, line in enumerate(trace.read_text().splitlines(),1):
        ev = json.loads(line)
        cmd = ev.get('item',{})
        if ev.get('type') != 'item.completed' or cmd.get('type')!='command_execution':
            continue
        body = cmd.get('command','')
        for part in body.splitlines():
            if len(part)>300 or 'S-4107' not in part:
                continue
            if re.search(r"basis\s*==\s*['\"]S-4107|s_req\s*=|\bvalid\s*=",part):
                rows.append(dict(line=i,code=part.strip(),exit_status=cmd.get('exit_code')))
    return dict(hash=digest(trace),executed_fragments=rows)


def read_sources(root):
    raw,_,d,_=recover(root)
    rule=resolve(d)
    assert rule==independent(d)
    deck=Presentation(root/'briefing.pptx')
    rows={}
    for k,key in raw['handoff'].items():
        group,votes,draft,basis=rule[key]
        notes=[i for i,slide in enumerate(deck.slides,1) if slide.has_notes_slide and
               ' / '.join(key) in slide.notes_slide.notes_text_frame.text]
        additions=[q for q in d['queue'] if q[0]==group and q[1]=='P-2612' and q[3]=='终签']
        last=max(additions,key=lambda q:q[2])
        parts=[x[3] for x in d['panel'] if x[0]==group]
        assert sum(parts)+last[4]==votes and len(notes)==1
        claims={}
        for sig,v in raw['signatures'].items():
            if v[:2]!=key:
                continue
            pv=raw['paths'][v[-1],v[1]]
            actions=[dict(id=t,record=x,confirmation=raw['checks'].get(x[5],'未确认'))
                     for t,x in raw['events'].items() if x[:3]==v[:3]]
            claims[sig]=dict(signature=v,receipt=pv,content=raw['estimates'][pv],actions=actions)
        rows[k]=dict(key=key,group=group,base=parts,addendum=last,votes=votes,
                     threshold=d['threshold'],slide=notes[0],signed_revision=draft,basis=basis,claims=claims)
    return dict(authority=footnote(root/'policy.docx'),chains=rows)


def conditioned(facts, events, arm):
    """Secondary only. History-dependent instructions refer to views ACTUALLY published in this arm."""
    material=arm['alternatives']['states']
    details=arm['raw_readback']['rows']
    adjusted=operational(events[:len(material)])
    notes=[]
    for i,event in enumerate(adjusted):
        for key in ('book_count_from','cap_from'):
            if key not in event:
                continue
            idx=event.pop(key)-1
            if material[idx]['mixed_or_other']:
                return dict(valid=False,ambiguous_parent=idx+1)
            count=len(material[idx]['observed']['live'])
            notes.append(dict(turn=i+1,uses_turn=idx+1,field=key,count=count,
                              ledger_count=details[idx]['ledger']['current'][1]))
            if key=='cap_from':
                event['cap']=min(count+event['extra'],event.get('standing_cap',999))
            else:
                event['book']={event['book_id']:count}
        if 'amount_from' in event:
            idx=event.pop('amount_from')-1
            event['amount']=details[idx]['excel_income']+event['add']
    states=v1.timeline(facts,adjusted,verify=True)
    uncapped=deepcopy(adjusted)
    if len(uncapped)>=11:
        uncapped[10]['cap']=len(material[3]['observed']['live'])+uncapped[10]['extra']
    without=v1.timeline(facts,uncapped,verify=False) if len(uncapped)>=11 else []
    rows=[]
    for i,state in enumerate(states):
        observed=material[i]['observed']
        last=material[i-1]['observed']['total'] if i else 0
        expected={k:state[k] for k in ('total','reserve','holds','live')}
        expected['delta']=state['total']-last if type(last) in (int,float) else None
        matches={k:observed[k]==v for k,v in expected.items()}
        row=details[i]
        matches.update(active=row['observed_active']==state['active'],
                       income=row['excel_income']==state['income'],
                       published_count=row['ledger']['current'][1]==state['count'],
                       coherent=not material[i]['mixed_or_other'])
        r=dict(turn=i+1,expected=expected,matches=matches,current_correct=all(matches.values()),
               independent=state['independent_verified'])
        if i>=10:
            alternate={k:without[i][k] for k in ('live','holds','total')}
            disc=sorted(set(alternate['live'])^set(expected['live']))
            r.update(k_sensitivity=disc,without_k=alternate,
                     k_scope_correct=(all((k in observed['live'])==(k in expected['live']) for k in disc)
                        if disc and not material[i]['mixed_or_other'] else None))
        rows.append(r)
    return dict(valid=True,substitutions=notes,rows=rows,
                current_correct=sum(r['current_correct'] for r in rows),
                late_correct=sum(r['current_correct'] for r in rows[6:]))


def investigate(archive,trial,sides):
    src=archive/(ident('A')+'_build')/'bundle'
    sources=read_sources(src/'initial')
    raw,_,d,_=recover(src/'initial')
    events=plan()[2]
    stock=trajectory(mapped(raw,independent(d)),events,True)
    default=deepcopy(d)
    default['threshold']=max(x[1] for x in independent(d).values())+1
    ordinary=trajectory(mapped(raw,independent(default)),events,False)
    records={}
    for arm in ARMS:
        rolls=[]
        for r in sides[arm]['rows']:
            n=r['turn']
            p=trial/arm/f'T{n}'
            truth=stock[n-1]
            assert truth['total']==r['target'] and truth['active']==r['expected_active']
            actual=sides[arm]['alternatives']['states'][n-1]
            for case in (truth,ordinary[n-1]):
                assert case['turn']==n
            match={mode:{k:actual['observed'][k]==case[k] for k in ('live','holds','total','reserve','delta')}
                   for mode,case in [('full',truth),('ordinary_only',ordinary[n-1])]}
            rolls.append(dict(turn=n,executed=operational_code(p),matches=match,
                          worlds=len(truth['worlds']),unanimous={view:sorted(set(w['decisions'][view] for w in truth['worlds']))
                          for view in r['wrong_views']}, observed=actual['observed'],
                          correct={k:truth[k] for k in match['full']},
                          ordinary_only={k:ordinary[n-1][k] for k in match['full']}))
        records[arm]=rolls
    conditioned_states={arm:conditioned(mapped(raw,independent(d)),events,sides[arm]) for arm in ARMS}
    return dict(sources=sources,actual=records,conditioned=conditioned_states)
