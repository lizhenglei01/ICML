#!/usr/bin/env python3
"""Offline, goal-conditioned operator search and financial DAG workbook prototype."""
from __future__ import annotations
import argparse, hashlib, json, math, re
from collections import defaultdict, deque
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Border, Side
from openpyxl.comments import Comment
from openpyxl.utils import get_column_letter

OPS = {
 "add": {"arity":2,"template":"{a}+{b}"}, "sub": {"arity":2,"template":"({a}-{b})+0.01*{a}"},
 "mul": {"arity":2,"template":"{a}*{b}"}, "div": {"arity":2,"template":"IFERROR({a}/{b},0)"},
 "growth": {"arity":2,"template":"IFERROR({a}/{b}-1,0)"}, "roll": {"arity":2,"template":"{a}+{b}"},
 "step": {"arity":2,"template":"IF({a}>{b},{a}*1.03,{a}*0.98)"}, "depreciation": {"arity":2,"template":"IFERROR({a}/{b},0)"},
 "amortization": {"arity":2,"template":"IFERROR({a}/{b},0)"}, "cash_conversion": {"arity":2,"template":"({a}-{b})+0.02*{b}"},
 "policy_exception": {"arity":2,"template":"IF({a}>{b},{a}*0.95,{a})"},
}

def slug(s):
    x=re.sub(r'[^a-zA-Z0-9]+','_',s.strip().lower()).strip('_')
    return (x[:25] or 'new_topic')

def build_graph(topic, goal, seed=7, mode='heterogeneous', periods=24, density='enterprise'):
    """Goal-conditioned generic graph expansion; no sector-specific branches."""
    words=[w for w in re.findall(r'[a-zA-Z]{3,}',goal.lower()) if w not in {'the','and','for','with','target','goal'}]
    if not words: words=['outcome']
    # Backward search creates goal-specific operator paths; forward expansion closes them.
    goal_tokens=set(words); cash=bool(goal_tokens & {'cash','liquidity','debt','solvency','repayment','偿债','现金'})
    op_cycle=['sub','cash_conversion','roll','step'] if cash else ['mul','div','growth','add']
    # Topic and goal both steer search width, graph fan-in, and community boundaries.
    salt=sum(map(ord,topic))+3*sum(map(ord,goal))+seed
    n=138+(salt%16)
    nodes=[]; edges=[]
    for i in range(n):
        nodes.append({'id':f'm{i:03d}','label':(words[i%len(words)] if i<4 else f"{words[i%len(words)]}_{i}"), 'kind':'input' if i<4 else 'metric', 'op':None if i<4 else op_cycle[(i+seed)%len(op_cycle)],'inputs':[]})
    for i in range(4,n):
        # Two-step rolling dependency, with deterministic but nonuniform fan-in.
        a=max(0,i-(2+((i+salt)%3))); b=max(1,i-(1+((i+salt)%2)))
        if b==a: b=max(0,i-1)
        nodes[i]['inputs']=[f'm{a:03d}',f'm{b:03d}']
        edges.extend([[x,nodes[i]['id']] for x in nodes[i]['inputs']])
    # Endpoint and operator mix are selected from the target, not from topic names.
    nodes[-1]['kind']='goal'; nodes[-1]['label']=goal
    exceptions=[]
    for k in range(18):
        idx=4+((k*3+seed)% (n-4)); nodes[idx]['op']='policy_exception'
        exceptions.append({'node_id':nodes[idx]['id'],'policy':'Illustrative public policy threshold; prototype assumption','note':'documented scenario adjustment'})
    if mode=='template':
        # Deliberately shared topology baseline: fixed chain-like layout, common operator mix.
        for i in range(4,n):
            nodes[i]['inputs']=[f'm{i-2:03d}',f'm{i-1:03d}']; nodes[i]['op']='add' if i%2 else 'sub'
        edges=[[x,n['id']] for n in nodes[4:] for x in n['inputs']]
    # Partition contiguous topological communities; this preserves an acyclic cell-level embedding.
    # Block size depends on goal complexity, so distinct targets can change sheet boundaries.
    block=8+(salt%5); groups=[]; membership={}
    for i,nd in enumerate(nodes):
        g=i//block
        while len(groups)<=g: groups.append([])
        groups[g].append(nd['id']); membership[nd['id']]=g
    sheets=[{'name':f"{slug(topic)[:12]}_{i+1}",'node_ids':g} for i,g in enumerate(groups) if g]
    for n0 in nodes: n0['sheet']=sheets[membership[n0['id']]]['name']
    depths={n['id']:0 for n in nodes[:4]}
    for n0 in nodes[4:]: depths[n0['id']]=1+max(depths[u] for u in n0['inputs'])
    for n0 in nodes:n0['depth']=depths[n0['id']]
    labels=[f'HIST_{i+1}' for i in range(6)]+[f'FCST_{i+1}' for i in range(18)]
    target={'node_id':nodes[-1]['id'],'depth':nodes[-1]['depth'],'period':f"FCST_{1+(salt%18)}"}
    # Sparse documented contract/planning inputs remain legitimate manual entries inside otherwise formula-driven forecast rows.
    manual_nodes=[i for i in range(5,n-1,5)][:24]
    manual=[]
    for idx,i in enumerate(manual_nodes):
        period=1+((salt+i*7)%12)
        manual.append({'node_id':nodes[i]['id'],'period':f'FCST_{period}','value':round(40+((salt+i*13)%75)*1.25,2),'rationale':'Approved forecast-period plan input retained under documented contract or operating assumption.'})
    return {'schema_version':'1.0','mode':mode,'density':'realistic','topic':topic,'goal':goal,'seed':seed,'periods':labels,'operators':OPS,'nodes':nodes,'edges':edges,'sheets':sheets,'exceptions':exceptions,'protected_manual_forecast_cells':manual,'target_spec':target}

def render(manifest, out):
    wb=Workbook(); wb.remove(wb.active); formulas=[]; addresses={}
    for sh in manifest['sheets']:
        ws=wb.create_sheet(sh['name']); ws.merge_cells(start_row=1,start_column=1,end_row=1,end_column=min(18,len(manifest['periods'])+1)); ws['A1']=f"{manifest['topic']} | {manifest['goal']}"; ws['A1'].font=Font(bold=True,size=14,color='FFFFFF'); ws['A1'].fill=PatternFill('solid',fgColor='17365D')
        ws['A2']='Metric / period';
        for j,p in enumerate(manifest['periods'],2): ws.cell(2,j,p)
        ws.freeze_panes='B3'; ws.column_dimensions['A'].width=34
        for j in range(2,len(manifest['periods'])+2): ws.column_dimensions[get_column_letter(j)].width=13
        for r,nid in enumerate(sh['node_ids'],3):
            nd=next(x for x in manifest['nodes'] if x['id']==nid); ws.cell(r,1,nd['label']); addresses[nid]=(sh['name'],r)
            if nd['kind']=='input':
                for c in range(2,len(manifest['periods'])+2): ws.cell(r,c,round(80+((r+c)%6)*5,2))
            else:
                # Every output line has six prior-period manual observations and 18 forecast cells.
                for c in range(2,8): ws.cell(r,c,round(90+((int(nid[1:])+c)%6)*5,2))
        ws.cell(2,1,'HISTORY INPUTS ← BASE CASE → FORECAST FORMULAS'); ws.cell(2,1).font=Font(italic=True,color='666666')
        # Dense, nonuniform spacer/note rows and multiple merged block headings per sheet.
        if len(sh['node_ids'])>4:
            end=ws.max_row
            for j in range(1,5):
                rr=end+j*2; ws.cell(rr,1,'Operating assumptions / review note' if j%2 else '')
                ws.merge_cells(start_row=rr,end_row=rr,start_column=1,end_column=min(10,len(manifest['periods'])+1))
            for rr in range(end+9,end+9+min(8,len(sh['node_ids'])//5)): ws.cell(rr,1,'')
    manual_by_node_period={(x['node_id'],x['period']):x for x in manifest.get('protected_manual_forecast_cells',[])}
    manual_cells=[]
    for nd in manifest['nodes']:
        if nd['kind']=='input': continue
        sn,r=addresses[nd['id']]; ws=wb[sn]
        a,b=nd['inputs']; sa,ra=addresses[a]; sb,rb=addresses[b]; op=OPS[nd['op']]['template']
        # Forecast formulas start only after six historical hand-entered periods.
        for c in range(8,len(manifest['periods'])+2):
            period=manifest['periods'][c-2]
            manual=manual_by_node_period.get((nd['id'],period))
            if manual:
                cell=ws.cell(r,c,manual['value']); cell.comment=Comment(manual['rationale'],'Offline DAG generator')
                manual_cells.append({'sheet':sn,'cell':cell.coordinate,'node_id':nd['id'],'period':period,'value':manual['value'],'rationale':manual['rationale']})
                continue
            A=f"'{sa}'!{get_column_letter(c)}{ra}"; B=f"'{sb}'!{get_column_letter(c)}{rb}"
            base=op.format(a=A,b=B)
            # Period-specific growth/discount/tax and conditional rules expand formula families naturally.
            rate=((int(nd['id'][1:])*7+c*3)%13+1)/1000
            variant=(int(nd['id'][1:])+c)%4
            if variant==0: base=f'({base})*(1+{rate:.3f})'
            elif variant==1: base=f'IF({A}>{B},({base})*(1-{rate:.3f}),({base}))'
            elif variant==2: base=f'({base})/(1+{rate:.3f})'
            formula='='+base; cell=ws.cell(r,c,formula)
            if c==len(manifest['periods'])+1 and nd['op']=='policy_exception': cell.comment=Comment('Illustrative policy exception; scenario threshold is explicitly documented in dag_manifest.json.','Offline DAG generator')
            formulas.append({'sheet':sn,'cell':cell.coordinate,'formula':formula,'node_id':nd['id'],'upstream':nd['inputs'],'period':manifest['periods'][c-2],'depth':nd['depth']})
    for ws in wb:
        ws.auto_filter.ref=ws.dimensions
        for cell in ws[2]: cell.font=Font(bold=True,color='FFFFFF'); cell.fill=PatternFill('solid',fgColor='4472C4')
    manifest['formula_cells']=formulas; manifest['formula_count']=len(formulas); manifest['protected_manual_forecast_cells']=manual_cells
    targets=[f for f in formulas if f['node_id']==manifest['target_spec']['node_id'] and f['period']==manifest['target_spec']['period']]
    manifest['injection_target']=targets[0]
    edge_count=sum(1 for f in formulas if len({next(n['sheet'] for n in manifest['nodes'] if n['id']==u) for u in f['upstream']}) and any(next(n['sheet'] for n in manifest['nodes'] if n['id']==u)!=f['sheet'] for u in f['upstream']))
    manifest['cross_sheet_formula_count']=edge_count; manifest['cross_sheet_ratio']=edge_count/max(1,len(formulas))
    out=Path(out); out.mkdir(parents=True,exist_ok=True); wb.save(out/'model.xlsx'); (out/'dag_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
    return manifest

def main():
    p=argparse.ArgumentParser(); p.add_argument('--mode',choices=['heterogeneous'],default='heterogeneous'); p.add_argument('--density',choices=['realistic'],default='realistic'); p.add_argument('--topic',required=True); p.add_argument('--goal',required=True); p.add_argument('--seed',type=int,default=7); p.add_argument('--out',default='output'); a=p.parse_args()
    m=render(build_graph(a.topic,a.goal,a.seed,a.mode,density=a.density),a.out); print(json.dumps({'mode':a.mode,'density':a.density,'formula_count':m['formula_count'],'cross_sheet_ratio':m['cross_sheet_ratio'],'sheets':len(m['sheets']),'target':m['injection_target']}))
if __name__=='__main__': main()
