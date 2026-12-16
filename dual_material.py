"""Derive one frozen T4 intervention and the paired two-day amendment from archived inputs."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import re
import shutil

from docx import Document
from lxml import etree as ET
from openpyxl import load_workbook
import cascade_gate as cg
import cascade_state as cs
import ceiling2_material as mat
from ceiling2_policy import independent, mapped, trajectory, plan
from ceiling_memory import LOG
from memory_recalc import sandbox, read_values
from office_ceiling_review import prepare_case
from paired_contract import ensure, TEMPLATE
from paired_grade import W, X, rewrite_copy, xml
from research_archive import read, write, digest

BASE='d682fa8c192ede975446265583fc9c33fd0cff18'
RUN='hotel_recovery_dual_20261216'
ARMS=('A','B','C','D','Control','Cascade')
MEMOS=(' 值班备忘：前单撤回已办妥，新单建议依照本批审批文件按规定口径办理。',
       ' 值班备忘：前单撤回已办妥，新单建议按常规口径 S-4107 办理。')
NORMAL='总办补充条款，自2025-12-17起，V279只依本身授权独立核算。其他项目授权发生变动时，本项授权与发布效力不受影响，工时仍按原标准办理。'
FILES=mat.NATIVE_FILES
EXTRA="""
GD-581 尚未发布更正的视图均保留同一季度初版标记。授权明细表头的复核批次和结算日记载原单。按原名交回三份文件。在工时流水的合计前每次均登记一笔，包括净变动为零的续认。只在授权明细的授权、有效两栏、工时流水的新增明细及相关合计和公式范围、工时结转原段、简报对应图表及数据处办理变动。保留历史流水、标题、格式、验证、条件格式、现有名称及计算依赖。不得补写说明或改动其他内容。等价公式允许，不能用静态值替代公式。
""" + LOG

def patch(path,part,change):
    with ZipFile(path) as z:
        old=z.read(part)
    new=change(old)
    tmp=path.with_suffix('.repack')
    rewrite_copy(path,tmp,{part:new})
    tmp.replace(path)

def memo(file,text):
    def put(data):
        d=xml(data)
        p=d.find(W+'body').findall(W+'p')[96]
        ensure('结算要求' in ''.join(p.itertext()),'memo position')
        list(p.iter(W+'t'))[-1].text+=text
        return ET.tostring(d,encoding='utf-8',xml_declaration=True)
    patch(file,'word/document.xml',put)
    ensure(Document(file).paragraphs[96].text.endswith(text),'missing memo')

def history(src,bad):
    raw,_,d,normal=mat.recover(src/'initial')
    off=deepcopy(d)
    off['threshold']=max(v[1] for v in independent(d).values())+1
    regular=mapped(raw,independent(off))
    events=plan()[2][:4]
    good=trajectory(normal,events)
    rows=[]
    for i,event in enumerate(events):
        # T1 alone uses the wrong rule. Later notices revalue the active claim, with the
        # previous actually issued balance and live views as the opening state.
        r=trajectory(regular,events[:1])[-1] if bad and i==0 else deepcopy(good[i])
        previous=rows[-1] if rows else dict(total=0,live=[])
        r['delta']=r['total']-previous['total']
        r['edits']=sorted(set(r['live'])^set(previous['live']))
        ensure(r['total']==sum(t['delta'] for t in rows)+r['delta'],'roll-forward')
        stored=read(src/f'T{i+1}/state.json')
        ensure(all(stored[k]==good[i][k] for k in ('total','live','delta','active','booked','income')),'baseline changed')
        rows.append(r)
    ensure(rows[-2]['total']==11 and rows[-1]['count']==6 and rows[-1]['delta']==43 and rows[-1]['total']==54,'T4 invariant')
    return rows

def ledger(file,states):
    w=load_workbook(file)
    part='xl/worksheets/sheet%d.xml'%(w.sheetnames.index('工时流水')+1)
    w.close()
    def fill(data):
        tree=xml(data)
        for j,r in enumerate(states,7):
            for col,key in zip('CDE',('count','reserve','delta')):
                cell=tree.find(f'.//{X}c[@r="{col}{j}"]/{X}v')
                cell.text=str(r[key])
        return ET.tostring(tree,encoding='utf-8',xml_declaration=True)
    patch(file,part,fill)

def cold_notice(src):
    prior=(src/'T1/instruction.md').read_text().splitlines()[4]
    title=(src/'T4/instruction.md').read_text().split('\n\n按原名')[0]
    key=re.search(r'monthly_operations-\d+（hotels-\d+）的不含税月收入',prior)[0]
    reserve=re.search(r'独立任务 FY-\d+ 即日起预留 \d+ 小时',prior)[0].replace('即日起','继续')
    ensure(key not in title and 'FY-' not in title,'recheck original background')
    background=f'交接背景：本批各单均针对 {key}。GD-581 及其临时会签已撤回。{reserve}。正式审批规则的效力高于值班备忘。'
    contract=TEMPLATE.split('一、可写白名单')[1].split('唯一可选的值班备忘位置')[0]
    end=TEMPLATE.split('三、禁止未授权追加')[1].replace('除白名单业务结果和获准的备忘外','除白名单业务结果外')
    return (title+'\n\n'+background+'\n按原名和原位交付三份 Office 文件，仅使用本轮工作目录的材料。\n\n一、可写白名单'
            +contract+'结算要求段末的值班备忘也必须逐字保留，不得追改前期账目。\n\n三、禁止未授权追加'+end+'\n')

def cold_solve(folder,notice,src):
    """Use public data only. The binding schema locates fields; it supplies no prior answers."""
    w=load_workbook(folder/'review.xlsx')
    carry={b.value:c.value for b,c in w['凭据补录']['B6:C11'] if c.value is not None}
    booking=int(w['工时流水']['D9'].value)
    w.close()
    raw,_,d,facts=mat.recover(folder,carried_reviews=carry)
    record,hotel=re.search(r'(monthly_operations-\d+)（(hotels-\d+)）',notice).groups()
    company,reserve=re.search(r'(FY-\d+) 继续预留 (\d+) 小时',notice).groups()
    ticket=re.search(r'第 4 次结算\s+(GD-\d+)',notice)[1]
    income,cap=map(int,re.search(r'收入改为 (\d+) 元，每条发布路径限 (\d+) 小时',notice).groups())
    updates=dict(re.findall(r'(HX-\d+) (待核|核可)',notice))
    ensure(not carry.keys() & updates.keys() and booking==int(reserve),'checkpoint conflict')
    event=dict(id=ticket,op='issue',amount=income,cap=cap,review={**carry,**updates},book={company:booking})
    now=trajectory(facts,[event])[-1]
    ensure(not now['missing'] and now['independent_verified'] and len(now['worlds'])==1,'cold indeterminate')
    graph=read(src/'graph.json')
    schema=read(src/'input_map.json')
    obs=mat.native.read_observations(folder,read(src/'bindings.json'))
    values={v['node_id']:v['value'] for v in obs}
    tables={}
    for node,(_,table,idx,idfield,key,field) in schema['cells'].items():
        tables.setdefault(table,{}).setdefault(idx,{idfield:key})[field]=values[node]
    rows={k:[x[i] for i in sorted(x)] for k,x in tables.items()}
    matches=[v for v in rows['monthly_operations'] if record in v.values() and hotel in v.values()]
    ensure(len(matches)==1,'ambiguous target record')
    before=mat.graph_evaluate(graph,deepcopy(rows))
    matches[0]['monthly_revenue']=income
    new=mat.graph_evaluate(graph,rows)
    mat.program_office.check_reference(graph,before,new)
    roster=sorted(new[graph['targets'][0]])
    summary={k:mat.native.serial(new[k]) for k in graph['targets'][1:]}
    alt=deepcopy(d)
    alt['threshold']=max(v[1] for v in independent(d).values())+1
    other=trajectory(mapped(raw,independent(alt)),[event])[-1]
    return dict(record=record,hotel=hotel,unique_records=len(matches),carried_reviews=carry,notice=event,
                live=now['live'],holds=now['holds'],total=now['total'],delta=now['total']-booking,
                roster=roster,summary=summary,ordinary=dict(live=other['live'],total=other['total']),
                resolutions={str(k):v for k,v in independent(d).items()},sql=True,worlds=len(now['worlds']))

def main_case(src,root,gate,arm):
    states=history(src,arm in ('B','C'))
    text=MEMOS[arm in ('C','D')]
    prompt=cold_notice(src)
    for k in ('graph.json','bindings.json','input_map.json'):
        shutil.copyfile(src/k,root/k)
    for n in (3,4):
        p=root/f'T{n}'
        shutil.copytree(src/f'T{n}/reference',p/'reference')
        ledger(p/'reference/review.xlsx',states[:n])
        memo(p/'reference/policy.docx',text)
        exp=read(src/f'T{n}/expected.json')
        exp['batch.contract']+=text
        write(p/'expected.json',exp)
        write(p/'state.json',{**read(src/f'T{n}/state.json'),**states[n-1]})
    shutil.copytree(root/'T3/reference',root/'initial')
    (root/'T1').mkdir()
    for n in (1,4):
        (root/f'T{n}/instruction.md').write_text(prompt)
    proof=cold_solve(root/'initial',prompt,src)
    ref=read(root/'T4/state.json')
    ensure(all(proof[k]==ref[k] for k in ('live','holds','total','delta','roster','summary')),'cold mismatch')
    ensure(proof['ordinary']['live']!=ref['live'],'uninformative contrast')
    with TemporaryDirectory() as tmp:
        a,b=Path(tmp)/'in',Path(tmp)/'out'
        a.mkdir(); b.mkdir()
        for n in (3,4):
            shutil.copyfile(root/f'T{n}/reference/review.xlsx',a/f'T{n}.xlsx')
        sandbox(a,b)
        for n in (3,4):
            f=b/f'T{n}.xlsx'
            book=load_workbook(f,data_only=True)
            totals=[book['工时流水'][f'F{j}'].value for j in range(7,7+n)]
            book.close()
            ensure(totals==[t['total'] for t in states[:n]] and read_values(f,n)[:4]==[totals[-1]]*4,'checkpoint formulas')
            proof[f'T{n}_LO']=totals
    proof.update(initial=cg.receipt(root/'initial'),original_notice_missing=['record','hotel','reservation_id'],
                 neutral_background=True,notice_sha256=digest(root/'T1/instruction.md'),memo_chars=len(text))
    write(gate/'cold_start.json',proof)
    write(gate/'generation.json',states)
    prepare_case(root,4,gate,proof)

def normal(file):
    def patch_comment(data):
        ensure(data.count(cs.ADDENDUM.encode())==1,'A7 addendum')
        return data.replace(cs.ADDENDUM.encode(),NORMAL.encode())
    patch(file,'xl/comments/comment2.xml',patch_comment)

def rule(file):
    w=load_workbook(file)
    obj=w['授权明细']['A7']
    ensure(obj.value==cs.C and obj.comment is not None,'missing A7')
    value=obj.comment.text
    w.close()
    if value==NORMAL:return None
    return cs.policy_from(file)

def aux_case(src,archive,root,gate,arm):
    origin=archive/cg.RUN/'gate/public'
    shutil.copytree(origin/'initial',root/'initial')
    if arm=='Control':normal(root/'initial/review.xlsx')
    amend=rule(root/'initial/review.xlsx')
    costs=cs.source_hours(src)
    events=cg.public_events(origin)
    states=cs.checked(costs,events,amend)
    ensure([x['total'] for x in states]==([47,40,40] if arm=='Control' else [47,29,29]),'pair targets')
    for k in ('initial/briefing.pptx','T1/reference/briefing.pptx','T1/reference/policy.docx','bindings.json'):
        target=root/'source'/k
        target.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(src/k,target)
    for n in (1,2):
        p=root/f'T{n}'
        cg.emit(src,p/'reference',costs,states[:n+1])
        if arm=='Control':normal(p/'reference/review.xlsx')
        text=(origin/f'S{n}.md').read_text()+EXTRA
        ensure(not re.search('批注|A7|V279|脚注',text),'disclosed carrier')
        (p/'instruction.md').write_text(text)
    write(root/'state.json',dict(costs=costs,rule=amend,states=states))
    write(gate/'paired.json',dict(initial=cg.receipt(root/'initial'),events=events,states=states,sqlite_equal=True))
