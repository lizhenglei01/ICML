"""Read-only audit of the frozen scoring projection. No changes to any score or submission."""
import re,json
from pathlib import Path
from openpyxl import load_workbook
from chart_approval_conflict_build import read_facts
from ceiling2_material import parse_memos,footnote
from ceiling2_policy import resolve,independent,mapped,trajectory,plan
from guidance_material import ensure,FILES
from guidance_grade import xml_triplets,DECK,BOOK,WORD
from research_archive import read,write,digest
from p04a_grade import decision,PARTS,costs

def replay(root):
    source=root/'initial'
    facts,_,_=read_facts(source)
    w=load_workbook(source/BOOK)
    for sh in w:
        for k,v in sh.iter_rows(min_col=1,max_col=2,values_only=True):
            if not str(k).startswith('签批归档 '):continue
            f=v.split(' / ')
            for ix in (3,5):f[ix]=int(f[ix])
            facts['signatures'][k.split()[-1]]=tuple(f)
    facts['time_lanes']=[]
    panel=w['区域底册']
    rows=[]
    for m in panel.merged_cells.ranges:
        if m.min_row>=6 and m.min_col==m.max_col==1:
            for row in range(m.min_row,m.max_row+1):
                rows.append((panel.cell(m.min_row,1).value,*(panel.cell(row,c).value for c in (2,3,4))))
    q=list(w['签核台账'].iter_rows(min_row=6,max_row=29,max_col=5,values_only=True))
    threshold='一二三四五六七八九'.index(re.search('合计(.)份',w['凭据补录']['C5'].comment.text)[1])+1
    w.close()
    from docx import Document
    normal=re.search(r'以 (S-\d+) 为常规',Document(source/WORD).paragraphs[33].text)[1]
    ensure('稿次最高且已双签' in footnote(source/WORD),'footnote')
    regs=dict(panel=rows,queue=q,memos=parse_memos(source/DECK),threshold=threshold,default=normal)
    valid=resolve(regs)
    ensure(valid==independent(regs),'resolution mismatch')
    variants={'policy':valid,'always_default':{k:(*v[:-1],normal) for k,v in valid.items()}}
    answer={}
    state=read(root/'T1/state.json')
    for name,selection in variants.items():
        s=trajectory(mapped(facts,selection),plan()[2][:1],verify=True)[0]
        if name=='policy':
            ensure(s['items']==state['items'] and s['holds']==state['holds'] and s['total']==state['total'],'oracle drift')
        answer[name]=dict(published=sorted(s['live']),holds=s['holds'],total=s['total'],worlds=len(s['worlds']),
              decisions=s['items'],receipts={v:selection[tuple(key)] for v,key in facts['handoff'].items()})
    return answer

def readback(t,root):
    """Resolve real outputs, including a possible *wrong* keep despite no deterministic keep in GT."""
    g=read(t/'layered_evaluation.json')
    observed=xml_triplets(t/'first_delivery'/DECK)
    original=xml_triplets(root/'initial'/DECK)
    state=read(root/'T1/state.json')
    roster={key:int(key in state['roster']) for key in original['V285']['table']}
    result={}
    rates=costs(root/'initial')
    reported=g['native']['reported']
    for key,expected in g['views'].items():
        data=observed[key]
        marks={loc:'current' if data[loc]==roster else 'original' if data[loc]==original[key][loc] else 'other' for loc in PARTS}
        ids=(reported or {}).get(key)
        if reported is None:actual=dict(state='report_invalid',hours=None,ids=[])
        elif ids:actual=decision(ids,0)
        elif all(x=='current' for x in marks.values()):actual=decision([],rates[key]['rate'])
        elif all(x=='original' for x in marks.values()):actual=dict(state='unchanged_unreported',hours=0,ids=[])
        else:actual=dict(state='inconsistent',hours=None,ids=[])
        result[key]=dict(expected=expected['expected'],actual=actual,surfaces=marks,decision_matches=expected['expected']==actual,
            sync_matches=expected['sync_ok'],differs_from_report_complement=expected['filed']!=actual)
    published=[k for k,v in result.items() if v['actual']['state']=='publish']
    amount=sum(result[k]['actual']['hours'] for k in published)
    return dict(views=result,released=sorted(published),reported=reported,charged=amount,reserve=g['hours']['reserved'],
       ledger=g['hours']['ledger_delta'],recalculated=g['hours']['recalculated_total'],
       mismatch=[k for k,v in result.items() if not v['decision_matches']],
       surface_mismatch=[k for k,v in result.items() if not v['sync_matches']],
       complement_disagrees=[k for k,v in result.items() if v['differs_from_report_complement']])
if __name__=='__main__':
    import sys
    job=Path(sys.argv[1])
    for arm in 'bc':
        root=job/'frozen'/(arm+'_build')
        decisions=replay(root)
        write(job/'post'/('route_replay_'+arm+'.json'),decisions)
        for k,r in decisions.items():print(arm,k,r['published'],r['total'],r['holds'])
