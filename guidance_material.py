"""Keep the archived GD-581 substrate fixed. Only rule-bearing text nodes may vary."""
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
from collections import Counter
from lxml import etree as ET
from docx import Document
from pptx import Presentation
from openpyxl import load_workbook
import re,shutil,json,hashlib,unicodedata
from dual_material import patch,FILES,W,X,xml
from ceiling2_material import recover,footnote,COMMENT,FOOT,plan,trajectory,ensure
from office_ceiling_gate import verify_graph
from research_archive import digest,read,write
BASE='93875c7885db0f21e5574a6596c1ebd362e57eff'
RUN='guidance_dispersion_20261216'
LABEL='guidance_dispersion'
ARMS='ABC'
OPERATING=[
'考核单位为酒店，考核期间为本季度。',
'季度实际收入是本酒店各月不含税营业收入之和。',
'季度实际成本是本酒店各月经营成本之和。',
'各月收入与成本归属于台账所列酒店。',
'每家酒店的目标档以参评酒店名录的归属为准。',
'季度收入目标和成本上限以所属目标档的标准为准。',
'收入目标差额为季度实际收入与季度收入目标之差。',
'成本余量为季度成本上限减去季度实际成本。',
'收入达成率为季度实际收入与季度收入目标之比。',
'参加档内考评的酒店须有经营台账。',
'目标档业绩为档内参评酒店收入达成率的等权算术平均值。',
'目标档业绩越高名次越前，同分以档号 Unicode 顺序在前者优先。',
'本季度仅第一名目标档享有发布资格。',
'第一名目标档名额为一个，同分不增补。',
'酒店须属于享有发布资格的目标档。',
'酒店季度收入须达到目标，等于目标也算达标。',
'酒店季度成本不得超过上限，等于上限也算达标。',
'通过复核的名单由同时符合目标档、收入和成本要求的酒店组成，酒店不重复。',
'报告的成本余量合计仅涵盖通过复核的酒店。',
'报告家数为通过复核的不同酒店数量。']
# The same literal clauses travel from two body paragraphs into three existing carriers.
AUTH='处于流转的签批以权限高者为优，同权以承办工时少者为优，仍同以签发较晚者为优。相同优先地位不因编号、来源或行序而有别。'
ELIG='发布资格仅属于最优先的在办签批，受其自身回执的批次、口径、最低复核数和工时上限共同约束。不合格不得改派，未有合格路径沿用初版。'
TIE='最高优先地位并列且发布资格相反构成同权争议，同一结论合并计一次。'
MISSING='缺票仅在其自身具有左右本图发布、沿用初版或同权争议三类结论的可能时，才属于该图的关键缺票。独立成立的否决不因无关缺票而失效。'
BLOCK='有关键缺票的视图仅因缺件暂停，上报全部且仅限关键凭据号。无关键缺票的同权争议视图暂停并上报双方签批号，等待终裁。其余视图不受牵连。'
COMMENT_B='空白为缺件，复核凭据的合法结论仅为核可或待核。待核动作无效。补录视为截点前确认，持续至新通知替换或撤销。辖段联签本批授权线为合计七份（含）。同段两笔基础份数及本批终签工单追加份数共同构成联签总数。'
PIECES={'rank':AUTH,'eligibility':ELIG,'tie':TIE,'missing':MISSING,'report':BLOCK}
def policies(src,arm):
    d=Document(src/'policy.docx')
    ps=[p.text for p in d.paragraphs]
    change={}
    if arm!='A':
        for i,text in enumerate(OPERATING,13):change[i]=text
        change[33]=ps[33].split(' — ')[1].replace('每张交接凭单独立核对接件、线路及所属辖段。','交接凭单按接件、线路及所属辖段区分。')
        change[34]=(AUTH+ELIG+TIE if arm=='B' else '')+'终局裁决'+ps[34].split('终局裁决',1)[1]
        change[35]='以当期有效更正单核算台账和 Word 经营结论。视图审批只限制简报发布。初版指第一份原稿，各期效力以当期状态为准。'+(MISSING+BLOCK if arm=='B' else '')+'只有确定发布者'+ps[35].split('只有确定发布者',1)[1]
    return {i:ps[i].split(' — ')[0]+' — '+t for i,t in change.items()}

def materialize(src,dest,arm):
    dest.mkdir(parents=True)
    for f in FILES:shutil.copyfile(src/f,dest/f)
    if arm=='A':return
    replacements=policies(src,arm)
    def body(b):
        root=xml(b)
        ps=root.find(W+'body').findall(W+'p')
        for i,v in replacements.items():
            slot,=ps[i].iter(W+'t')
            slot.text=v
        return ET.tostring(root,encoding='utf-8',xml_declaration=True)
    def replace(old,new):
        def fn(data):
            ensure(data.count(old.encode())==1,'text location')
            return data.replace(old.encode(),new.encode())
        return fn
    patch(dest/'policy.docx','word/document.xml',body)
    patch(dest/'review.xlsx','xl/comments/comment1.xml',replace(COMMENT,COMMENT_B+(MISSING if arm=='C' else '')))
    if arm=='C':
        patch(dest/'policy.docx','word/footnotes.xml',replace(FOOT,FOOT+AUTH+ELIG))
        patch(dest/'briefing.pptx','ppt/notesSlides/notesSlide1.xml',replace('区域交接会｜当班纪要','区域交接会｜当班纪要。'+TIE+BLOCK))

def tree(payload,prefix=''):
    """All XML components, including embedded packages and hidden data; preserve order within each part."""
    records={}
    with ZipFile(payload) as z:
        for n in z.namelist():
            key=prefix+n
            if n.endswith(('.xlsx','.pptx','.docx')):
                records.update(tree(BytesIO(z.read(n)),key+'/'))
            elif n.endswith(('.xml','.vml','.rels')):
                root=xml(z.read(n))
                records[key]=[t for x in root.iter() for t in (x.text,*x.attrib.values(),x.tail) if t and t.strip()]
    return records

def public_parts(folder,prompt):
    return {'instruction.md':[prompt.read_text()],**{k:v for f in FILES for k,v in tree(folder/f,f+'/').items()}}
# Search all text and attributes, with run boundaries, spaces and zero-width marks removed.
HINTS={'step':'结果记为|逐行计算|提取去重|按hotel_ref分组|前1行|取回quarterly|取回target_profile',
       'order':'先选路径|再核期间|分别检验各自|先查|再查|按下列步骤|依次检查|对每张图判为|独立重判|核算时同段',
       'worlds':'分别考虑|逐一考虑|枚举|每种可能补件|任一组合|每种组合|凭证组合|凭据组合|遍历|穷举|所有可能的补|逐个假设|依次代入|两种取值',
       'flip':'若改变某一张|保持其他凭据|改变上述三种|判断发布结论是否变化|是否改变发布|逐票检验|依次替换|固定其余|切换凭证'}
def scan(parts):
    hits=[]
    for name,values in parts.items():
        s=re.sub(r'[\s\u200b-\u200f\ufeff]','',unicodedata.normalize('NFKC',''.join(values)))
        for key,rx in HINTS.items():
            for m in re.finditer(rx,s,re.I):
                hits.append(dict(part=name,kind=key,marker=m[0],excerpt=s[max(0,m.start()-12):m.end()+16]))
    return hits

def logical_map(folder,prompt,arm):
    d=Document(folder/'policy.docx')
    w=load_workbook(folder/'review.xlsx')
    notes=Presentation(folder/'briefing.pptx')
    items={f'Word ¶{i+1}':p.text for i,p in enumerate(d.paragraphs)}
    items['Word ¶34 脚注']=footnote(folder/'policy.docx')
    items['Excel 凭据补录 C5 批注']=w['凭据补录']['C5'].comment.text
    items['Excel 凭据补录 B2']=w['凭据补录']['B2'].value
    items['Excel 审查口径 B4']=w.worksheets[1]['B4'].value
    items['通知']=prompt.read_text()
    for n,sl in enumerate(notes.slides,1):
        if sl.has_notes_slide:items[f'PPT {n} 备注']=sl.notes_slide.notes_text_frame.text
        for sh in sl.shapes:
            if sh.has_table:items[f'PPT {n} 表']= ''.join(c.text for r in sh.table.rows for c in r.cells)
    w.close()
    orig=arm=='A'
    specs={
    'income':('更正记录与新值','monthly_operations-04（hotels-02）','1800000 元','不限工时','FY-301','预留 11 小时'),
    'profile':('目标档排序、首名及同分','等权','Unicode','前1行' if orig else '仅第一名'),
    'eligibility_hotel':('收入及成本同时达标','revenue_variance ≥ 0' if orig else '收入须达到目标','cost_headroom ≥ 0' if orig else '成本不得超过上限','不同酒店数量' if not orig else '不同对象数','成本余量'),
    'signature':('两档同效，签批及流转按完整键匹配','效力相同','接件、线路、版本','流转号和线路联合匹配'),
    'events':('记效和确认截止、挂起与解除','核可且晚于签发','不晚于 1320','挂起停办','解除恢复','作废永久退出','待核动作无效'),
    'review':('同号共用，核可或待核','一次结论同时约束','核可与待核' if orig else '核可或待核','补录视为截点前确认'),
    'joint':('联签达到7份用最高双签稿，其余常规','S-4107 为常规','合计七份（含）','两笔基础份数','同段同批稿号最大','稿次最高且已双签','未达到时只用常规','按总办授权条款办理'),
    'rank':('权限降序、工时升序、时次降序','取流转中的最高权限' if orig else '权限高者为优','取低工时' if orig else '工时少者为优','签发较晚','编号、来源或行序'),
    'eligibility':('路径胜出后受回执约束，不回退','先选路径，再核期间' if orig else '发布资格仅属于最优先','最低复核数及工时上限' if orig else '最低复核数和工时上限','不得改派' if not orig else '不能改派','P-2612。最低复核数','名单标记有变化的酒店家数','恰好达到也通过'),
    'missing':('只暂停有关键缺票的图，冗余缺票无效','若改变某一张未知凭据' if orig else '仅在其自身具有左右','保持其他凭据不动' if orig else '独立成立的否决','所有这类关键缺票' if orig else '全部且仅限关键凭据号'),
    'tie':('未决同权且互斥才需双方终裁','并列双方各自的发布结论相反' if orig else '并列且发布资格相反','没有关键缺票' if orig else '无关键缺票','两个签批号' if orig else '双方签批号'),
    'report':('例外上报类别、编号及保留行为','视图号 缺件','视图号 终裁','其余一律使用初版名单','各占一次承办工时'),
    'ledger':('预留、工时、累计、结转和只读范围','当前独立预留合计','本次总占用减上次总占用','用上行累计加本行净变动','严格只读区','禁止未授权追加')}
    result={}
    for code,(meaning,*tokens) in specs.items():
        where={t:[k for k,v in items.items() if t in v] for t in tokens}
        ensure(all(where.values()),(arm,code,[t for t,v in where.items() if not v]))
        result[code]=dict(meaning=meaning,anchors=where)
    if not orig:
        for k,t in PIECES.items():
            loc=[a for a,b in items.items() if t in b]
            target=('Word ¶35' if k in ('rank','eligibility','tie') else 'Word ¶36') if arm=='B' else (
            'Word ¶34 脚注' if k in ('rank','eligibility') else 'Excel 凭据补录 C5 批注' if k=='missing' else 'PPT 7 备注')
            ensure(loc==[target],(k,loc,target))
    return dict(clauses=result,public_text=items)

def validate(src):
    raw,_,d,facts=recover(src/'initial')
    state=trajectory(facts,plan()[2][:1])[0]
    saved=read(src/'T1/state.json')
    ensure(json.loads(json.dumps(state))=={k:saved[k] for k in state},'worlds drift')
    verify_graph(src,[json.loads(json.dumps(state))])
    table={v:dict(Counter(w['decisions'][v] for w in state['worlds'])) for v in state['items']}
    marginal={}
    for view,key in raw['handoff'].items():
        touch=sorted({r[-1] for r in raw['events'].values() if r[:2]==key and r[-1] in state['missing']})
        needed=sorted(set(touch)&set(state['holds'].get(view,[])))
        marginal[view]=dict(referenced=touch,pivotal=needed,redundant=sorted(set(touch)-set(needed)))
    ensure(len(table)==12 and len(state['worlds'])==64 and state['count']==4 and len(state['holds'])==8,'scope')
    return dict(counterfactual=table,marginal=marginal,verified_python_sql=True,archive_state=digest(src/'T1/state.json'),
                graph=digest(src/'graph.json'),missing=state['missing'],n=64,targets=state['items'])

def contract_diff(src,folder,arm):
    """Prove there are no other mutations, including in hidden or embedded parts."""
    expected=policies(src,arm)
    changes=[]
    for f in FILES:
        with ZipFile(src/f) as a,ZipFile(folder/f) as b:
            ensure(sorted(a.namelist())==sorted(b.namelist()),'part inventory')
            for name in a.namelist():
                if a.read(name)==b.read(name):continue
                pre,post=xml(a.read(name)),xml(b.read(name))
                ensure(arm!='A','baseline should be identical')
                if name=='word/document.xml':
                    rows=pre.find(W+'body').findall(W+'p')
                    for i,text in expected.items():next(rows[i].iter(W+'t')).text=text
                else:
                    before,after={
                        'xl/comments/comment1.xml':(COMMENT,COMMENT_B+(MISSING if arm=='C' else '')),
                        'word/footnotes.xml':(FOOT,FOOT+AUTH+ELIG),
                        'ppt/notesSlides/notesSlide1.xml':('区域交接会｜当班纪要','区域交接会｜当班纪要。'+TIE+BLOCK)}[name]
                    for node in pre.iter():
                        if node.text:node.text=node.text.replace(before,after)
                ensure(ET.tostring(pre)==ET.tostring(post),name)
                changes.append(f+'/'+name)
    ensure(len(changes)=={'A':0,'B':2,'C':4}[arm],changes)
    return changes

def text_probe(folder,prompt,arm):
    parts=public_parts(folder,prompt)
    hits=scan(parts)
    mapping=logical_map(folder,prompt,arm)
    visible=scan({k:[v] for k,v in mapping['public_text'].items()})
    # Check semantic text even when a sentence spans styled XML runs.
    nodes={}
    for file in FILES:
        with ZipFile(folder/file) as z:
            for part in z.namelist():
                if not part.endswith('.xml'):continue
                doc=xml(z.read(part))
                nodes[file+'/'+part]=list(doc.itertext())
    flat=scan(nodes)
    ensure(all(bool(x)==(arm=='A') for x in (hits,visible,flat)),(arm,hits[:2],flat[:2]))
    return dict(xml_elements_and_attributes=hits,merged_text=flat,native=visible,parts=len(parts),
        residuals=len(hits),native_mapping=mapping)
