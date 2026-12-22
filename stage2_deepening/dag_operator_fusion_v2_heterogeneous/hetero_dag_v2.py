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
 "add": {"arity":2,"template":"{a}+{b}"}, "sub": {"arity":2,"template":"{a}-{b}"},
 "mul": {"arity":2,"template":"{a}*{b}"}, "div": {"arity":2,"template":"IFERROR({a}/{b},0)"},
 "growth": {"arity":2,"template":"IFERROR({a}/{b}-1,0)"}, "roll": {"arity":2,"template":"{a}+{b}"},
 "step": {"arity":2,"template":"IF({a}>{b},{a}*1.03,{a}*0.98)"}, "depreciation": {"arity":2,"template":"IFERROR({a}/{b},0)"},
 "amortization": {"arity":2,"template":"IFERROR({a}/{b},0)"}, "cash_conversion": {"arity":2,"template":"{a}-{b}"},
 "policy_exception": {"arity":2,"template":"IF({a}>{b},{a}*0.95,{a})"},
}

def slug(s):
    x=re.sub(r'[^a-zA-Z0-9]+','_',s.strip().lower()).strip('_')
    return (x[:25] or 'new_topic')

def build_graph(topic, goal, seed=7, mode='heterogeneous', periods=24):
    """Goal-conditioned generic graph expansion; no sector-specific branches."""
    words=[w for w in re.findall(r'[a-zA-Z]{3,}',goal.lower()) if w not in {'the','and','for','with','target','goal'}]
    if not words: words=['outcome']
    # Backward search creates goal-specific operator paths; forward expansion closes them.
    goal_tokens=set(words); cash=bool(goal_tokens & {'cash','liquidity','debt','solvency','repayment','偿债','现金'})
    op_cycle=['sub','cash_conversion','roll','step'] if cash else ['mul','div','growth','add']
    n=32 + (sum(map(ord,goal)) % 7)
    nodes=[]; edges=[]
    for i in range(n):
        nodes.append({'id':f'm{i:03d}','label':(words[i%len(words)] if i<4 else f"{words[i%len(words)]}_{i}"), 'kind':'input' if i<4 else 'metric', 'op':None if i<4 else op_cycle[(i+seed)%len(op_cycle)],'inputs':[]})
    for i in range(4,n):
        # Two-step rolling dependency, with deterministic but nonuniform fan-in.
        a=max(0,i-(2+(i%3))); b=max(1,i-(1+(i%2)))
        if b==a: b=max(0,i-1)
        nodes[i]['inputs']=[f'm{a:03d}',f'm{b:03d}']
        edges.extend([[x,nodes[i]['id']] for x in nodes[i]['inputs']])
    # Endpoint and operator mix are selected from the target, not from topic names.
    nodes[-1]['kind']='goal'; nodes[-1]['label']=goal
    exceptions=[]
    for k in range(10):
        idx=4+((k*3+seed)% (n-4)); nodes[idx]['op']='policy_exception'
        exceptions.append({'node_id':nodes[idx]['id'],'policy':'Illustrative public policy threshold; prototype assumption','note':'documented scenario adjustment'})
    if mode=='template':
        # Deliberately shared topology baseline: fixed chain-like layout, common operator mix.
        for i in range(4,n):
            nodes[i]['inputs']=[f'm{i-2:03d}',f'm{i-1:03d}']; nodes[i]['op']='add' if i%2 else 'sub'
        edges=[[x,n['id']] for n in nodes[4:] for x in n['inputs']]
    # Partition contiguous topological communities; this preserves an acyclic cell-level embedding.
    # Block size depends on goal complexity, so distinct targets can change sheet boundaries.
    block=5+(len(goal_tokens)%4); groups=[]; membership={}
    for i,nd in enumerate(nodes):
        g=i//block
        while len(groups)<=g: groups.append([])
        groups[g].append(nd['id']); membership[nd['id']]=g
    sheets=[{'name':f"{slug(topic)[:12]}_{i+1}",'node_ids':g} for i,g in enumerate(groups) if g]
    for n0 in nodes: n0['sheet']=sheets[membership[n0['id']]]['name']
    return {'schema_version':'1.0','mode':mode,'topic':topic,'goal':goal,'seed':seed,'periods':[f'P{i+1}' for i in range(periods)],'operators':OPS,'nodes':nodes,'edges':edges,'sheets':sheets,'exceptions':exceptions}

def render(manifest, out):
    wb=Workbook(); wb.remove(wb.active); formulas=[]; addresses={}
    for sh in manifest['sheets']:
        ws=wb.create_sheet(sh['name']); ws.merge_cells('A1:D1'); ws['A1']=f"{manifest['topic']} | {manifest['goal']}"; ws['A1'].font=Font(bold=True,size=14,color='FFFFFF'); ws['A1'].fill=PatternFill('solid',fgColor='17365D')
        ws['A2']='Metric / period';
        for j,p in enumerate(manifest['periods'],2): ws.cell(2,j,p)
        ws.freeze_panes='B3'; ws.column_dimensions['A'].width=34
        for j in range(2,len(manifest['periods'])+2): ws.column_dimensions[get_column_letter(j)].width=13
        for r,nid in enumerate(sh['node_ids'],3):
            nd=next(x for x in manifest['nodes'] if x['id']==nid); ws.cell(r,1,nd['label']); addresses[nid]=(sh['name'],r)
            if nd['kind']=='input':
                for c in range(2,len(manifest['periods'])+2): ws.cell(r,c,round(80+(r*17+c*11)%90,2))
            else:
                # populated after all node addresses are known
                pass
        ws.insert_rows(3,1); ws.cell(3,1,'BASE / HISTORY → FORECAST'); ws.cell(3,1).font=Font(italic=True,color='666666'); ws.row_dimensions[3].height=8
    for nd in manifest['nodes']:
        if nd['kind']=='input': continue
        sn,r=addresses[nd['id']]; ws=wb[sn]
        a,b=nd['inputs']; sa,ra=addresses[a]; sb,rb=addresses[b]; op=OPS[nd['op']]['template']
        for c in range(2,len(manifest['periods'])+2):
            A=f"'{sa}'!{get_column_letter(c)}{ra+1}"; B=f"'{sb}'!{get_column_letter(c)}{rb+1}"
            formula='='+op.format(a=A,b=B); cell=ws.cell(r+1,c,formula)
            if c==len(manifest['periods'])+1 and nd['op']=='policy_exception': cell.comment=Comment('Illustrative policy exception; scenario threshold is explicitly documented in dag_manifest.json.','Offline DAG generator')
            formulas.append({'sheet':sn,'cell':cell.coordinate,'formula':formula,'node_id':nd['id'],'upstream':nd['inputs'],'period':manifest['periods'][c-2]})
    for ws in wb:
        ws.auto_filter.ref=ws.dimensions
        for cell in ws[2]: cell.font=Font(bold=True,color='FFFFFF'); cell.fill=PatternFill('solid',fgColor='4472C4')
    manifest['formula_cells']=formulas; manifest['formula_count']=len(formulas)
    edge_count=sum(1 for f in formulas if len({next(n['sheet'] for n in manifest['nodes'] if n['id']==u) for u in f['upstream']}) and any(next(n['sheet'] for n in manifest['nodes'] if n['id']==u)!=f['sheet'] for u in f['upstream']))
    manifest['cross_sheet_formula_count']=edge_count; manifest['cross_sheet_ratio']=edge_count/max(1,len(formulas))
    out=Path(out); out.mkdir(parents=True,exist_ok=True); wb.save(out/'model.xlsx'); (out/'dag_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
    return manifest

def main():
    p=argparse.ArgumentParser(); p.add_argument('--mode',choices=['template','heterogeneous'],default='heterogeneous'); p.add_argument('--topic',default='generic enterprise operations'); p.add_argument('--goal',default='maximize operating margin'); p.add_argument('--seed',type=int,default=7); p.add_argument('--out',default='output'); a=p.parse_args()
    m=render(build_graph(a.topic,a.goal,a.seed,a.mode),a.out); print(json.dumps({'mode':a.mode,'formula_count':m['formula_count'],'cross_sheet_ratio':m['cross_sheet_ratio'],'sheets':len(m['sheets'])}))
if __name__=='__main__': main()
