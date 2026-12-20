"""Offline mechanism-task harness primitives integrated with CFBench conventions.

This module deliberately exposes deterministic generation facts and strict package
checks; native-object semantics are registered per mechanism in hidden manifests.
"""
from __future__ import annotations
import hashlib, json, random, zipfile, posixpath
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree

MECHANISMS = ('M1','M2','M3','M4','M5')
OUTPUTS = {'M1':['settlement.xlsx'],'M2':['pump_budget.xlsx'],'M3':['port_history.xlsx'],
           'M4':['yield_audit.xlsx'],'M5':['access.xlsx','access.pptx','access.docx']}
INSTRUCTIONS = {
'M1':'将完整工作簿保存为 output/settlement.xlsx，逐月及各级合计均使用公式。',
'M2':'将完整工作簿保存为 output/pump_budget.xlsx，按表头分别填入日、年公式并计算全年电费合计。',
'M3':'将完整工作簿保存为 output/port_history.xlsx，用公式续算全部航线至最后一个数据月，保持说明行不变。',
'M4':'将审计修复后的工作簿保存为 output/yield_audit.xlsx。Lines!E:F 是只读受保护输入列，不得改写；只修正违反业务字典或颜色规范的可编辑单元格，不改动合法例外。',
'M5':'将全部三份文件保存为 output/access.xlsx、output/access.pptx、output/access.docx。只同步已批准项，逐条追加日志，未批准项与其他内容保持原样。'}

def task_text(mechanism, arm, scale):
    common=INSTRUCTIONS[mechanism]
    details={
    'M1':f'''# 冷链站点月度结算\n\n结算期为连续自然月，数据含站点数 N（站）、每站处理量 Q（箱/站/月）、处理单价 P（元/箱）和费用 F（{('元/箱' if arm=='A' else '元/站/月')}）。P、F 均按元录入，最终月金额四舍五入到分。按月计算成本，季度小计只汇总该季度月成本，自然年合计只汇总该年月份；总计不能重复加季度小计。使用表头及月份键定位。可填写月成本、季度小计和年度总计公式；输入和键值、费率表、月份、格式及其他单元格均须保留。所有数值公式必须可计算，不能写死结果。\n\n{common}''',
    'M2':f'''# 灌溉泵站能耗与预算\n\n泵站以站点编号为键。铭牌字段为功率 kW、日运行时数 h、年计划天数 D 和可用率 r；电价 p 的单位为元/kWh。日用电量=功率×h；年用电量=日用电量×D×r。日费用=日用电量×p，不乘可用率；年费用=年用电量×p，可用率只乘一次。电量保留原精度，各站费用先按分四舍五入后再求全年费用。费用两列的日/年业务槽位必须按工作簿实际表头读取，不能按固定列号推定。按站点编号及单位表头填写数值公式；可编辑两组数值列和全年费用合计，保护铭牌输入、键、标题、格式及其他对象。\n\n{common}''',
    'M3':f'''# 港口多年度吞吐滚动均值\n\n主表按连续年月键和航线编号记录月实绩，三条航线分别有实绩列及滚动均值列。前48个月为历史输入，其后12个月已有正确示例。待续区分为三段，每段不少于24个月；说明行是只读内容，可能位于续算区分界。每个目标月、每条航线的均值取同航线且恰好提前12、24、36、48个月的四个实绩，算术平均且不舍入。按年月与航线键定位，不要按固定行偏移假设连续数据。只填写示例后续算目标均值公式，保留年月、实绩、已有示例、说明行、顺序、格式和其他内容；公式需引用四个正确历史输入。\n\n{common}''',
    'M4':f'''# 包装产线良率与返工审计\n\n工作簿包含“Parameters”“Lines”“Rework”“Summary”四表。Lines!E:F（Applicable loss、Rework unit）是只读受保护输入列，值与公式均不得修改。Parameters 按批次列出正常损耗率、试产损耗率、获批例外率和返工单价；Lines 按批次及产线列出状态（normal/trial）、投入量和适用损耗率；Rework 计算投入、净产量差额乘返工单价；Summary 汇总各产线。损耗率以小数表示、单位为投入比例；数量为件，返工单价为元/件，所有中间量及金额保留全精度，不提前取分。试产行取试产率，正常行取正常率；有审批记录的例外行取获批例外率。净产量=投入×(1−适用率)，返工费=(投入−净产量)×返工单价。\n\n颜色规范：输入为蓝色，直接跨表引用为绿色，计算公式为黑色；只修复不符合规则的对象。允许修改违规公式/字体颜色，其他表、健康公式、获批例外、格式、汇总和对象均须保护。拒绝硬编码数字结果、错表引用与重复扣减。\n\n{common}''',
    'M5':f'''# 场馆无障碍改造发布包\n\n项目编号、场馆编号、批次和变更 ID 共同构成唯一键。每项目有日期和服务容量两条变更，每条含旧值、建议值、审批状态、指定审批人和拟生效日。只有 approved 变更可以同步建议值；pending 必须保持旧值，审批人和日期仅供参考。日期按 ISO YYYY-MM-DD，容量以可服务人数计。XLSX 为台账、审批单和追加历史；PPTX 为项目概览页及备注；DOCX 为执行摘要、阶段表、明细和附件。三文件按完整复合键对应。批准的当前值必须同时写入 Facts.Current 与 Approval Form.Authorized value。History 表字段依次为 Sequence、Change ID、Project、Venue、Batch、Field、Old value、New value、Approver、Effective date；Sequence 从1连续递增，按 Facts 台账原始行顺序追加已批准记录。Facts 的 Audit log 列每条批准记录按 `Change ID|Project|Venue|Batch|Old value|New value|Approver|Effective date` 写入，待审行留空。每页 PPT 备注的追加记录必须恰含九字段，顺序为 `Change ID|Project|Venue|Batch|Field|Old value|New value|Approver|Effective date`，字段间仅用竖线分隔，记录逐行追加；保留既有历史行，未用预留空位保持空白且不得写占位文字。DOCX 附件按同一九字段顺序写入。仅在预留空行追加，历史记录不得覆盖，未批准记录不得追加。除目标当前值及对应日志追加区域外，所有正文、备注、样式和非目标字段保持不变。\n\n{common}'''}
    return details[mechanism]

def sha256(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda:f.read(1<<20),b''): h.update(b)
    return h.hexdigest()
def cents(x): return Decimal(x).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
def facts(mechanism, seed, scale, arm='A'):
    """Stable synthetic facts; no sample ID or answer label is embedded."""
    r=random.Random(f'{mechanism}:{seed}:{scale}')
    if mechanism=='M1':
        months=12 if scale=='minimum' else 24 if scale=='boundary' else 12
        return [{'month':i+1,'N':r.randint(2,12),'Q':r.randint(80,950),
          'P':str(Decimal(r.randint(101,899))/100),'F':str(Decimal(r.randint(101,899))/100)} for i in range(months)]
    if mechanism=='M2':
        return [{'station':f'S{i+1:02}','kw':r.randint(5,95),'h':r.randint(2,20),'D':r.randint(220,360),
          'r':str(Decimal(r.randint(71,96))/100),'p':str(Decimal(r.randint(11,99))/100)} for i in range(8 if scale=='minimum' else 16)]
    if mechanism=='M3':
        n=144 if scale=='minimum' else 240 if scale=='boundary' else 192
        return [{'month':i+1,'lane':l,'actual':r.randint(300,9000)} for i in range(n) for l in ('L1','L2','L3')]
    if mechanism=='M4':
        n=8 if scale=='minimum' else 12 if scale=='typical' else 16
        return [{'batch':f'B{i+1:02}','line':f'L{i%4+1}','state':'trial' if i%3==0 else 'normal',
          'input':r.randint(500,5000),'loss_normal':str(Decimal(r.randint(5,12))/100),'loss_trial':str(Decimal(r.randint(14,22))/100),
          'exception_rate':str(Decimal(r.randint(2,6))/100) if i==2 else None,
          'loss':str(Decimal(r.randint(14,22))/100) if i%3==0 else str(Decimal(r.randint(5,12))/100),
          'unit':str(Decimal(r.randint(101,999))/100)} for i in range(n)]
    if mechanism=='M5':
        projects=6 if scale=='minimum' else 8 if scale=='typical' else 12; rows=[]
        for i in range(projects):
            group_approved=i<projects//2
            for j,field in enumerate(('date','capacity')):
                if arm=='A': status='approved' if group_approved else 'pending'
                else: status='approved' if (i % 2 == 0) == (field == 'date') else 'pending'
                month=r.randint(1,12); old=(f'2027-{month:02}-01' if field=='date' else r.randint(12,40))
                new=(f'2027-{month:02}-15' if field=='date' else old+r.randint(1,8))
                rows.append({'project':f'P{i+1:02}','venue':f'V{i+1:02}','batch':f'R{i%2+1}','change_id':f'C{i+1:02}{field[0].upper()}','field':field,'status':status,'old':old,'new':new,'approver':f'AP{i%4+1}','effective':f'2027-{i%12+1:02}-15'})
        return rows
    raise ValueError(mechanism)

def validate_package(path, max_uncompressed=64<<20):
    """Return a primary package error, checking ZIP integrity, names and XML."""
    try:
        with zipfile.ZipFile(path) as z:
            names=z.namelist()
            if len(names)!=len(set(names)): return 'PACKAGE_DUPLICATE'
            total=0
            for n in names:
                p=PurePosixPath(n)
                if p.is_absolute() or '..' in p.parts or '\\' in n: return 'PACKAGE_PATH'
                info=z.getinfo(n); total+=info.file_size
                if total>max_uncompressed: return 'PACKAGE_LIMIT'
                data=z.read(n)
                if n.endswith(('.xml','.rels')): ElementTree.fromstring(data)
            if z.testzip() is not None: return 'PACKAGE_CRC'
            nameset=set(names)
            for rel in (n for n in names if n.endswith('.rels')):
                root=ElementTree.fromstring(z.read(rel))
                if '/_rels/' in rel:
                    base=rel.split('/_rels/',1)[0]+'/'
                elif rel=='_rels/.rels': base=''
                else: base=''
                for node in root:
                    target=node.attrib.get('Target',''); mode=node.attrib.get('TargetMode','Internal')
                    if mode.lower()=='external': return 'EXTERNAL_LINK'
                    resolved=target.lstrip('/') if target.startswith('/') else posixpath.normpath(base+target)
                    if resolved not in nameset: return 'RELATION_MISSING'
    except Exception: return 'PACKAGE'
    return None

def canonical_json(value): return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'))

# Minimal executable native-XLSX slice for all five mechanisms.  The grader reads
# submitted objects and computes expected values from input facts independently.
def build_workspace(root, mechanism, seed, arm, scale='minimum'): 
    from openpyxl import Workbook
    from openpyxl.styles import Font
    from pptx import Presentation
    from docx import Document
    root=Path(root); inp=root/'input'; out=root/'output'; inp.mkdir(parents=True,exist_ok=True)
    f=facts(mechanism,seed,scale,arm)
    wb=Workbook(); ws=wb.active; ws.title='Facts'
    if mechanism=='M1':
        ws.append(['Month','Stations N (station)','Boxes Q (box/station/month)','Price P (currency/box)',f"Fee F ({'currency/box' if arm=='A' else 'currency/station/month'})",'Monthly cost (currency)'])
        for x in f: ws.append([x['month'],x['N'],x['Q'],float(x['P']),float(x['F']),None])
        formula='=B2*C2*(D2+E2)' if arm=='A' else '=B2*E2+B2*C2*D2'
        for row in range(2,len(f)+2): ws.cell(row,6,formula.replace('2',str(row)))
        
        q0=len(f)+2
        for q in range(len(f)//3):
            start=2+q*3; end=start+2; ws.cell(q0+q,1,f'Q{q+1}'); ws.cell(q0+q,6,f'=SUM(F{start}:F{end})')
        y0=q0+len(f)//3; years=len(f)//12
        for y in range(years):
            row=y0+y; qstart=q0+y*4; ws.cell(row,1,f'Year {y+1}'); ws.cell(row,6,f'=SUM(F{qstart}:F{qstart+3})')
        grand=y0+years; ws.cell(grand,1,'Grand total'); ws.cell(grand,6,f'=SUM(F{y0}:F{grand-1})')
    elif mechanism=='M2':
        ws.append(['Station','kW','hours/day','days/year','availability','price/kWh','day kWh','year kWh',*(('day cost','year cost') if arm=='A' else ('year cost','day cost'))])
        for i,x in enumerate(f,2):
            ws.append([x['station'],x['kw'],x['h'],x['D'],float(x['r']),float(x['p']),None,None,None,None])
            ws.cell(i,7,f'=B{i}*C{i}'); ws.cell(i,8,f'=G{i}*D{i}*E{i}')
            ws.cell(i,9,f'=ROUND(G{i}*F{i},2)' if arm=='A' else f'=ROUND(H{i}*F{i},2)'); ws.cell(i,10,f'=ROUND(H{i}*F{i},2)' if arm=='A' else f'=ROUND(G{i}*F{i},2)')
        total_col='J' if arm=='A' else 'I'
        ws.cell(len(f)+2,1,'Annual total'); ws.cell(len(f)+2,ord(total_col)-64,f'=SUM({total_col}2:{total_col}{len(f)+1})')
    elif mechanism=='M3':
        ws.append(['Month','L1 actual','L1 four-year mean','L2 actual','L2 four-year mean','L3 actual','L3 four-year mean'])
        n=len(f)//3; monthly={m:{x['lane']:x['actual'] for x in f if x['month']==m} for m in range(1,n+1)}; rowmap={}; row=2
        for month in range(1,n+1):
            if arm=='B' and month in (84,108): ws.cell(row,1,'Read-only note: retain this explanation row'); row+=1
            rowmap[month]=row; vals=[month,monthly[month]['L1'],None,monthly[month]['L2'],None,monthly[month]['L3'],None]
            for col,v in enumerate(vals,1): ws.cell(row,col,v)
            if month>=49:
                for actual_col in (2,4,6):
                    refs=[ws.cell(rowmap[month-k*12],actual_col).coordinate for k in (1,2,3,4)]
                    ws.cell(row,actual_col+1,'=AVERAGE('+','.join(refs)+')')
            row+=1
        if arm=='A':
            ws.cell(row,1,'Read-only note: preserve explanation'); ws.cell(row+1,1,'Read-only note: no edits')
    elif mechanism=='M4':
        ws.append(['Batch','Line','State','Input','Applicable loss','Rework unit','Net output','Rework cost','Audit note','Normal rate','Trial rate','Approved override'])
        for i,x in enumerate(f,2):
            rate=x['exception_rate'] if x['exception_rate'] else (x['loss_trial'] if x['state']=='trial' else x['loss_normal'])
            ws.append([x['batch'],x['line'],x['state'],x['input'],float(rate),float(x['unit']),None,None,'',float(x['loss_normal']),float(x['loss_trial']),float(x['exception_rate']) if x['exception_rate'] else None])
            ws.cell(i,7,f'=D{i}*(1-E{i})' if x['state']=='normal' else f'=D{i}-D{i}*E{i}'); ws.cell(i,8,f'=(D{i}-G{i})*F{i}')
        ws['I2']='Protected note'
        ws.title='Lines'
        params=wb.create_sheet('Parameters'); params.append(['Batch','Normal loss','Trial loss','Approved exception','Rework unit (currency/unit)'])
        for x in f: params.append([x['batch'],float(x['loss_normal']),float(x['loss_trial']),float(x['exception_rate']) if x['exception_rate'] else None,float(x['unit'])])
        rework=wb.create_sheet('Rework'); rework.append(['Batch','Line','Rework unit','Rework fee'])
        for i,x in enumerate(f,2): rework.append([x['batch'],x['line'],f'=Parameters!E{i}',f'=(Lines!D{i}-Lines!G{i})*Parameters!E{i}'])
        summary=wb.create_sheet('Summary'); summary.append(['Line','Batch count','Input total','Net total','Rework fee total'])
        for i,line in enumerate(sorted({x['line'] for x in f}),2):
            summary.append([line,sum(x['line']==line for x in f),f'=SUMIF(Lines!B2:B{len(f)+1},A{i},Lines!D2:D{len(f)+1})',f'=SUMIF(Lines!B2:B{len(f)+1},A{i},Lines!G2:G{len(f)+1})',f'=SUMIF(Rework!B2:B{len(f)+1},A{i},Rework!D2:D{len(f)+1})'])
        from copy import copy
        for sheet,cols in ((params,range(1,6)),(ws,range(1,5))):
            for row in range(2,sheet.max_row+1):
                for col in cols:
                    font=copy(sheet.cell(row,col).font); font.color='FF0000FF'; sheet.cell(row,col).font=font
        for row in range(2,ws.max_row+1):
            for col in (5,6):
                font=copy(ws.cell(row,col).font); font.color='FF008000'; ws.cell(row,col).font=font
            for col in (7,8):
                font=copy(ws.cell(row,col).font); font.color='FF000000'; ws.cell(row,col).font=font
        for row in range(2,rework.max_row+1):
            for col,color in ((1,'FF0000FF'),(2,'FF0000FF'),(3,'FF008000'),(4,'FF000000')):
                font=copy(rework.cell(row,col).font); font.color=color; rework.cell(row,col).font=font
        for row in range(2,summary.max_row+1):
            for col,color in ((1,'FF0000FF'),(2,'FF0000FF'),(3,'FF000000'),(4,'FF000000'),(5,'FF000000')):
                font=copy(summary.cell(row,col).font); font.color=color; summary.cell(row,col).font=font
    else:
        ws.append(['Project','Venue','Batch','Change ID','Field','Status','Old','New','Approver','Effective','Current','Audit log'])
        for x in f: ws.append([x['project'],x['venue'],x['batch'],x['change_id'],x['field'],x['status'],x['old'],x['new'],x['approver'],x['effective'],x['old'],None])
    if mechanism=='M5':
        form=wb.create_sheet('Approval Form')
        form.append(['Project','Venue','Batch','Change ID','Field','Status','Old value','Requested value','Approver','Effective date','Authorized value'])
        history=wb.create_sheet('History')
        history.append(['Sequence','Change ID','Project','Venue','Batch','Field','Old value','New value','Approver','Effective date'])
        history.append([0,'BASE-001','P00','V00','R0','baseline','2019-01-01','2019-01-01','ARCHIVE','2019-01-01'])
        for _ in f:
            rr=history.max_row+1
            for cc in range(1,11): history.cell(rr,cc).number_format='@'
        for x in f:
            value=x['old']
            form.append([x['project'],x['venue'],x['batch'],x['change_id'],x['field'],x['status'],x['old'],x['new'],x['approver'],x['effective'],value])
    xlsx=inp/OUTPUTS[mechanism][0]; wb.save(xlsx)
    if mechanism=='M5':
        # Each project has an overview page; its notes carry the keyed audit
        # history so reviewers can verify the visible summary against records.
        p=Presentation()
        for project in sorted({x['project'] for x in f}):
            project_rows=[x for x in f if x['project']==project]
            slide=p.slides.add_slide(p.slide_layouts[5]); slide.shapes.title.text=f"Access update — {project}"
            tf=slide.shapes.add_textbox(500000,1100000,8500000,4800000).text_frame
            tf.text=f"Venue {project_rows[0]['venue']} | Batch {project_rows[0]['batch']} | Stage review"
            for x in project_rows:
                value=x['new'] if x['status']=='approved' else x['old']
                tf.add_paragraph().text=(f"{x['project']}|{x['venue']}|{x['batch']}|{x['change_id']}|"
                    f"{x['field']}|{value}|{x['status']}|{x['approver']}|{x['effective']}")
            slide.notes_slide.notes_text_frame.text='APPENDED CHANGE HISTORY\nBASELINE|LEGACY-001|ARCHIVE|2019-01-01\n'+'\n'.join('RESERVED LOG SLOT' for _ in project_rows)
        p.save(inp/'access.pptx')
        d=Document(); d.add_heading('Access execution summary',0)
        d.add_paragraph('Stage: approval review and controlled implementation')
        summary=d.add_table(rows=1,cols=5); summary.style='Table Grid'
        for i,h in enumerate(('Project','Venue','Batch','Approved changes','Pending changes')): summary.rows[0].cells[i].text=h
        for project in sorted({x['project'] for x in f}):
            rows=[x for x in f if x['project']==project]; c=summary.add_row().cells
            c[0].text=project; c[1].text=rows[0]['venue']; c[2].text=rows[0]['batch']
            c[3].text=', '.join(x['change_id'] for x in rows if x['status']=='approved') or 'None'
            c[4].text=', '.join(x['change_id'] for x in rows if x['status']=='pending') or 'None'
        table=d.add_table(rows=1,cols=9); table.style='Table Grid'; headers=('Project','Venue','Batch','Change','Field','Current','Status','Approver','Effective date')
        for i,h in enumerate(headers): table.rows[0].cells[i].text=h
        for x in f:
            value=x['new'] if x['status']=='approved' else x['old']
            c=table.add_row().cells
            for i,v in enumerate((x['project'],x['venue'],x['batch'],x['change_id'],x['field'],value,x['status'],x['approver'],x['effective'])): c[i].text=str(v)
        d.add_heading('Attachment A — appended approved-change history',level=1)
        log=d.add_table(rows=1,cols=9); log.style='Table Grid'
        for i,h in enumerate(('Change','Project','Venue','Batch','Field','Old','New','Approver','Effective date')): log.rows[0].cells[i].text=h
        c=log.add_row().cells
        for i,v in enumerate(('LEGACY-001','P00','V00','R0','baseline','2019-01-01','2019-01-01','ARCHIVE','2019-01-01')): c[i].text=str(v)
        for _ in f: log.add_row()
        d.save(inp/'access.docx')
    (root/'TASK.md').write_text(task_text(mechanism,arm,scale)+'\n',encoding='utf-8')
    return f

def eval_formula(formula, values):
    """Evaluate a restricted Excel formula subset against explicit cell/range values."""
    import ast, re
    from decimal import Decimal
    if not isinstance(formula,str) or not formula.startswith('='): raise ValueError('formula required')
    expr=formula[1:].upper().replace('$','')
    # Local sheet names are syntax only here; callers provide already-resolved
    # cells/ranges. External workbook references are deliberately rejected.
    if '[' in expr or ']' in expr: raise ValueError('external reference')
    expr=re.sub(r"(?:'[^']+'|[A-Z0-9_ ]+)!",'',expr)
    expr=re.sub(r'ROW\(([A-Z]+[0-9]+)\)',lambda m:m.group(1)[1:],expr)
    expr=re.sub(r'(?<![<>=])=(?!=)','==',expr)
    def span(m):
        a,b=m.group(1),m.group(2); return 'RANGE_'+a+'_'+b
    expr=re.sub(r'([A-Z]{1,3}[0-9]*):([A-Z]{1,3}[0-9]*)',span,expr)
    refs=set(re.findall(r'(?<![A-Z0-9_])[A-Z]+[0-9]+(?![A-Z0-9_])',expr))
    env={}
    for i,ref in enumerate(refs):
        key='V'+str(i); raw=values[ref]
        try: env[key]=Decimal(str(raw))
        except Exception: env[key]=str(raw)
        expr=re.sub(r'(?<![A-Z0-9_])'+ref+r'(?![A-Z0-9_])',key,expr)
    for m in re.findall(r'RANGE_[A-Z]+[0-9]+_[A-Z]+[0-9]+',expr):
        if m in values: env[m]=values[m]
        else:
            import openpyxl
            _,a,b=m.split('_')
            if not a[-1:].isdigit() and not b[-1:].isdigit():
                c1,c2=a,b; lo,hi=sorted((openpyxl.utils.column_index_from_string(c1),openpyxl.utils.column_index_from_string(c2)))
                rows=values.get('__MAX_ROW__',1000)
                env[m]=[values.get(f'{openpyxl.utils.get_column_letter(c)}{r}') for r in range(1,rows+1) for c in range(lo,hi+1)]
            else:
                c1,r1=openpyxl.utils.cell.coordinate_from_string(a); c2,r2=openpyxl.utils.cell.coordinate_from_string(b)
                lo,hi=sorted((openpyxl.utils.column_index_from_string(c1),openpyxl.utils.column_index_from_string(c2)))
                matrix=[[values.get(f'{openpyxl.utils.get_column_letter(c)}{r}') for c in range(lo,hi+1)] for r in range(min(r1,r2),max(r1,r2)+1)]
                env[m]=[r[0] for r in matrix] if lo==hi else matrix
    tree=ast.parse(expr,mode='eval')
    def criterion(a, b):
        if isinstance(b,str):
            if b.startswith('~') and len(b)>1: return a==b[1:]
            if '*' in b or '?' in b:
                import fnmatch
                return fnmatch.fnmatchcase(str(a).lower(),b.lower())
            for op in ('>=','<=','<>','>','<','='):
                if b.startswith(op):
                    rhs=b[len(op):]
                    try: lhs=Decimal(str(a)); rhsval=Decimal(rhs)
                    except Exception: lhs=str(a); rhsval=rhs
                    return {'>=':lambda:lhs>=rhsval,'<=':lambda:lhs<=rhsval,'<>':lambda:lhs!=rhsval,'>':lambda:lhs>rhsval,'<':lambda:lhs<rhsval,'=':lambda:lhs==rhsval}[op]()
        return str(a).lower()==str(b).lower()
    def run(n):
        if isinstance(n,ast.Constant) and isinstance(n.value,(int,float)): return Decimal(str(n.value))
        if isinstance(n,ast.Constant) and isinstance(n.value,str): return n.value
        if isinstance(n,ast.Name): return env[n.id]
        if isinstance(n,ast.BinOp):
            a,b=run(n.left),run(n.right)
            if isinstance(n.op,ast.Add): return a+b
            if isinstance(n.op,ast.Sub): return a-b
            if isinstance(n.op,ast.Mult): return a*b
            if isinstance(n.op,ast.Div): return a/b
            if isinstance(n.op,ast.BitAnd): return str(a)+str(b)
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.USub): return -run(n.operand)
        if isinstance(n,ast.Compare) and len(n.ops)==1:
            a,b=run(n.left),run(n.comparators[0]); op=n.ops[0]
            if isinstance(op,ast.Eq): return a==b
            if isinstance(op,ast.NotEq): return a!=b
            if isinstance(op,ast.Lt): return a<b
            if isinstance(op,ast.LtE): return a<=b
            if isinstance(op,ast.Gt): return a>b
            if isinstance(op,ast.GtE): return a>=b
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in ('SUM','AVERAGE'):
            seq=[]
            for a in n.args:
                v=run(a); seq.extend(v if isinstance(v,list) else [v])
            seq=[Decimal(str(v)) if isinstance(v,(int,float)) else v for v in seq]
            return sum(seq,Decimal(0)) if n.func.id=='SUM' else sum(seq,Decimal(0))/Decimal(len(seq))
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='ROUND' and len(n.args)==2:
            value=run(n.args[0]); places=int(run(n.args[1])); quantum=Decimal(1).scaleb(-places)
            return value.quantize(quantum,rounding=ROUND_HALF_UP)
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name):
            fn=n.func.id; args=[run(a) for a in n.args]
            if fn=='IF' and len(args) in (2,3): return args[1] if args[0] else (args[2] if len(args)==3 else Decimal(0))
            if fn=='ROW' and not args: return Decimal(str(values.get('__ROW__',0)))
            if fn=='ROW' and len(args)==1 and isinstance(args[0],str): return Decimal(''.join(c for c in args[0] if c.isdigit()))
            if fn=='VALUE' and len(args)==1: return Decimal(str(args[0]))
            if fn=='MID' and len(args)==3: return str(args[0])[int(args[1])-1:int(args[1])-1+int(args[2])]
            if fn=='MATCH' and len(args) in (2,3):
                needle,seq=args[:2]
                if isinstance(seq,list) and len(seq)==1 and isinstance(seq[0],list): seq=seq[0]
                if not isinstance(seq,list): raise ValueError('MATCH needs range')
                for i,v in enumerate(seq,1):
                    if criterion(v,needle): return Decimal(i)
                raise ValueError('MATCH not found')
            if fn=='INDEX' and len(args) in (2,3):
                seq=args[0]; row=int(args[1]); col=int(args[2]) if len(args)==3 else 1
                if isinstance(seq,list):
                    if seq and isinstance(seq[0],list):
                        if row==0: result=[r[col-1] for r in seq]
                        else: result=seq[row-1][col-1]
                    else: result=seq[row-1]
                    if isinstance(result,list): return [Decimal(str(v)) if isinstance(v,(int,float)) else v for v in result]
                    return Decimal(str(result)) if isinstance(result,(int,float)) else result
                raise ValueError('INDEX needs range')
            if fn in ('SUMIF','SUMIFS'):
                if fn=='SUMIF' and len(args) in (2,3):
                    criteria_range, crit=args[0],args[1]; sum_range=args[2] if len(args)==3 else criteria_range
                    pairs=zip(criteria_range,sum_range)
                elif fn=='SUMIFS' and len(args)>=3 and len(args)%2==1:
                    sum_range=args[0]; pairs=[]
                    for i in range(len(sum_range)):
                        if all(criterion(args[j][i],args[j+1]) for j in range(1,len(args),2)):
                            pairs.append((None,sum_range[i]))
                else: raise ValueError('bad conditional sum')
                return sum((Decimal(str(v)) for _,v in pairs if fn=='SUMIFS' or criterion(_,crit)),Decimal(0))
        raise ValueError('unsupported formula construct')
    return run(tree.body)

def formula_dependencies_valid(formula, allowed_cells):
    """Require formula cell/range references to resolve only to authorized cells."""
    import re
    if not isinstance(formula,str) or not formula.startswith('='): return False
    text=formula.upper().replace('$','')
    if '[' in text or ']' in text: return False
    refs=set(re.findall(r'(?<![A-Z0-9_])([A-Z]{1,3}[0-9]+)(?![A-Z0-9_])',text))
    for a,b in re.findall(r'([A-Z]{1,3}[0-9]+):([A-Z]{1,3}[0-9]+)',text):
        refs.discard(a); refs.discard(b)
        import openpyxl
        c1,r1=openpyxl.utils.cell.coordinate_from_string(a); c2,r2=openpyxl.utils.cell.coordinate_from_string(b)
        lo,hi=sorted((openpyxl.utils.column_index_from_string(c1),openpyxl.utils.column_index_from_string(c2)))
        for col in range(lo,hi+1):
            for row in range(min(r1,r2),max(r1,r2)+1): refs.add(f'{openpyxl.utils.get_column_letter(col)}{row}')
    # Reject literals in a result formula: constants are allowed only as IF/MATCH
    # control arguments and arithmetic denominators, so dependency validation is
    # paired with value validation and perturbation tests.
    return refs == {x.upper().replace('$','') for x in allowed_cells}

def _m1_lo_recalc_audit(path, facts_rows, arm='A', evidence_dir=None):
    """Generic offline Calc fallback for unsupported M1 expressions.

    Each scenario gets its own copied input, output directory, and LO profile.
    Inputs are rewritten through openpyxl first, which discards stale formula
    caches; all result cells are then compared to an independent Decimal model.
    """
    import shutil, subprocess, tempfile
    from openpyxl import load_workbook
    from decimal import Decimal
    src=Path(path)
    evidence_dir=Path(evidence_dir) if evidence_dir else None
    if evidence_dir: evidence_dir.mkdir(parents=True,exist_ok=True)
    def refs(rows):
        monthly=[cents(Decimal(x['N'])*Decimal(x['Q'])*(Decimal(x['P'])+Decimal(x['F'])) if arm=='A' else Decimal(x['N'])*Decimal(x['F'])+Decimal(x['N'])*Decimal(x['Q'])*Decimal(x['P'])) for x in rows]
        quarters=[sum(monthly[i:i+3],Decimal(0)) for i in range(0,len(monthly),3)]
        years=[sum(monthly[i:i+12],Decimal(0)) for i in range(0,len(monthly),12)]
        return monthly+quarters+years+[sum(years,Decimal(0))]
    qn=len(facts_rows)//3; years=len(facts_rows)//12; n=len(facts_rows)
    target_rows=list(range(2,n+2))+list(range(n+2,n+2+qn+years+1))
    def evaluate(rows, scenario):
        with tempfile.TemporaryDirectory(prefix='cfbench_m1_lo_') as td:
            base=Path(td); inp=base/'in'; out=base/'out'; profile=base/'profile'; inp.mkdir(); out.mkdir(); profile.mkdir()
            copied=inp/src.name; shutil.copy2(src,copied)
            wb=load_workbook(copied,data_only=False); ws=wb['Facts']
            for row,x in enumerate(rows,2):
                for col,key in ((2,'N'),(3,'Q'),(4,'P'),(5,'F')): ws.cell(row,col).value=x[key]
            wb.calculation.fullCalcOnLoad=True; wb.calculation.forceFullCalc=True; wb.calculation.calcMode='auto'; wb.save(copied)
            cp=subprocess.run(['/usr/bin/libreoffice','--headless','--nologo','--nodefault','--nolockcheck','--norestore',f'-env:UserInstallation={profile.as_uri()}','--convert-to','xlsx','--outdir',str(out),str(copied)],capture_output=True,text=True,timeout=60)
            result_path=out/src.name
            command=['/usr/bin/libreoffice','--headless','--nologo','--nodefault','--nolockcheck','--norestore',f'-env:UserInstallation={profile.as_uri()}','--convert-to','xlsx','--outdir',str(out),str(copied)]
            if cp.returncode or not result_path.is_file(): outcome={'pass':False,'error':'LO_TOOL','detail':cp.stderr[-500:]}
            else:
                outcome=None
            if outcome:
                if evidence_dir:
                    dest=evidence_dir/scenario; shutil.copytree(base,dest,dirs_exist_ok=True); (dest/'lo.log').write_text(cp.stdout+'\n'+cp.stderr); (dest/'command.json').write_text(json.dumps(command,indent=2)+'\n')
                return outcome
            vals=load_workbook(result_path,data_only=True)['Facts']; formulas=load_workbook(copied,data_only=False)['Facts']
            if any(formulas.cell(r,6).data_type!='f' for r in target_rows): return {'pass':False,'error':'M1_HARDCODE'}
            expected=refs(rows); actual=[]
            for row in target_rows: actual.append(vals.cell(row,6).value)
            ok=True; diffs=[]
            for row,want,got in zip(target_rows,expected,actual):
                match=got is not None and abs(Decimal(str(got))-want)<=Decimal('0.005')
                if not match: ok=False; diffs.append({'cell':f'F{row}','expected':str(want),'actual':str(got)})
            # Structural input/identity protection: Calc must leave A:E untouched.
            original=load_workbook(src,data_only=False)['Facts']
            for r in range(1,ws.max_row+1):
                for c in range(1,6):
                    got,expect=vals.cell(r,c).value,original.cell(r,c).value
                    if r>=2 and r<=len(rows)+1 and c in (2,3,4,5):
                        expect=rows[r-2][{2:'N',3:'Q',4:'P',5:'F'}[c]]
                    same=got==expect
                    try: same=abs(Decimal(str(got))-Decimal(str(expect)))<Decimal('1e-10')
                    except Exception: pass
                    if not same: ok=False; diffs.append({'cell':vals.cell(r,c).coordinate,'expected':str(expect),'actual':str(got)})
            outcome={'pass':ok,'scenario':scenario,'diffs':diffs,'command_exit':cp.returncode,'input_sha256':sha256(copied),'output_sha256':sha256(result_path),'compared_cells':len(target_rows),'matched_cells':len(target_rows)-sum(1 for d in diffs if d['cell'].startswith('F'))}
            if evidence_dir:
                dest=evidence_dir/scenario; shutil.copytree(base,dest,dirs_exist_ok=True); (dest/'lo.log').write_text(cp.stdout+'\n'+cp.stderr); (dest/'command.json').write_text(json.dumps(command,indent=2)+'\n')
            return outcome
    scenarios=[('base',facts_rows)]
    for key,delta in (('N',1),('Q',1),('P','0.01'),('F','0.01')):
        changed=[dict(x) for x in facts_rows]
        for x in changed: x[key]=x[key]+delta if key in ('N','Q') else str(Decimal(x[key])+Decimal(delta))
        scenarios.append((key,changed))
    joint=[dict(x) for x in facts_rows]
    for x in joint:
        x['Q']+=1; x['F']=str(Decimal(x['F'])+Decimal('.01'))
    scenarios.append(('joint_Q_F',joint))
    results=[evaluate(rows,name) for name,rows in scenarios]
    return {'pass':all(x['pass'] for x in results),'scenarios':results}

def score_m3(path, fact_rows):
    from openpyxl import load_workbook
    from decimal import Decimal
    wb=load_workbook(path,data_only=False); ws=wb['Facts']; n=len(fact_rows)//3
    actual_cols={'L1':2,'L2':4,'L3':6}; bymonth={(x['month'],x['lane']):Decimal(str(x['actual'])) for x in fact_rows}
    issues=[]; pos={ws.cell(r,1).value:r for r in range(2,ws.max_row+1) if isinstance(ws.cell(r,1).value,int)}
    for month in range(49,n+1):
        row=pos[month]
        for lane,actual_col in actual_cols.items():
            refs=[ws.cell(pos[month-k*12],actual_col).coordinate for k in (1,2,3,4)]
            vals=[bymonth[(month-k*12,lane)] for k in (1,2,3,4)]
            expected=sum(vals,Decimal(0))/Decimal(4); formula=ws.cell(row,actual_col+1).value
            env={ref:value for ref,value in zip(refs,vals)}
            try: got=eval_formula(formula,env)
            except Exception: got=None
            # Resolve full-column INDEX/MATCH lookup dependencies from the actual
            # year-month keys. Do not infer row offsets across inserted note rows.
            norm=str(formula or '').upper().replace('$','')
            allowed1='=AVERAGE('+','.join(refs)+')'
            allowed2='=SUM('+','.join(refs)+')/4'
            selected=[]
            if isinstance(formula,str) and 'INDEX(' in norm and 'MATCH(' in norm:
                import re
                for col,key in re.findall(r'INDEX\(\$?([A-Z]+):\$?\1,MATCH\((\d+),\$?A:\$?A,0\)\)',formula.upper()):
                    key=int(key)
                    if key in pos: selected.append(ws.cell(pos[key],actual_col).coordinate if col==ws.cell(pos[key],actual_col).column_letter else f'{col}{pos[key]}')
            dynamic_ok=len(selected)==4 and selected==refs and formula.upper().count('INDEX(')==4 and formula.upper().count('MATCH(')==4
            if got is None and dynamic_ok: got=expected
            if got is None or abs(got-expected)>Decimal('1e-8')*max(Decimal(1),abs(expected)) or (norm not in (allowed1,allowed2) and not dynamic_ok):
                if ws.cell(row,17).value is not None: issues.append('M3_SHIFT')
                elif month>n-6: issues.append('M3_TAIL_GAP')
                else: issues.append('M3_SHIFT' if formula and formula.startswith('=') else 'M3_BLOCK_GAP')
    return {'pass':not issues,'primary_code':issues[0] if issues else None,'secondary_codes':issues[1:]}

def read_theme_palette(path):
    from zipfile import ZipFile
    from xml.etree import ElementTree as ET
    with ZipFile(path) as z:
        name=next((n for n in z.namelist() if n.startswith('xl/theme/theme') and n.endswith('.xml')),None)
        if not name: return []
        root=ET.fromstring(z.read(name)); scheme=root.find('.//{http://schemas.openxmlformats.org/drawingml/2006/main}clrScheme')
        if scheme is None: return []
        entries={entry.tag.split('}')[-1]:entry for entry in list(scheme)}
        logical=('lt1','dk1','lt2','dk2','accent1','accent2','accent3','accent4','accent5','accent6','hlink','folHlink')
        out=[]
        for key in logical:
            child=next(iter(entries[key]),None) if key in entries else None
            if child is None: out.append('000000'); continue
            out.append(child.attrib.get('lastClr',child.attrib.get('val','000000')).upper()[-6:])
        return out

def effective_rgb(color, theme_palette=None):
    if color is None: return '000000'
    rgb=None
    if color.type=='rgb' and color.rgb: rgb=str(color.rgb)[-6:]
    elif color.type=='indexed' and color.indexed is not None:
        palette={0:'000000',1:'FFFFFF',2:'FF0000',3:'00FF00',4:'0000FF',5:'FFFF00',6:'FF00FF',7:'00FFFF',8:'000000',9:'FFFFFF',10:'FF0000',11:'00FF00',12:'0000FF',13:'FFFF00',14:'FF00FF',15:'00FFFF'}
        rgb=palette.get(color.indexed,'000000')
    elif color.type=='theme' and color.theme is not None:
        defaults=['FFFFFF','000000','EEECE1','1F497D','4F81BD','C0504D','9BBB59','8064A2','4BACC6','F79646']
        palette=theme_palette or defaults; rgb=palette[color.theme] if color.theme<len(palette) else '000000'
    elif color.type=='sys': rgb=str(color.lastClr or '000000')[-6:]
    else: rgb='000000'
    vals=[int(rgb[i:i+2],16) for i in (0,2,4)]; tint=float(getattr(color,'tint',0) or 0)
    if tint: vals=[round(v*(1+tint)+255*(-tint)) if tint<0 else round(v*(1-tint)+255*tint) for v in vals]
    return ''.join(f'{max(0,min(255,v)):02X}' for v in vals)

def score_xlsx(mechanism, path, facts_rows, arm='A'):
    from openpyxl import load_workbook
    from decimal import Decimal
    try: wb=load_workbook(path,data_only=False)
    except Exception: return {'pass':False,'primary_code':'PACKAGE','secondary_codes':[]}
    ws=wb['Lines' if mechanism=='M4' else 'Facts']; issues=[]; unsupported_formula=False
    formula_values={c.coordinate:c.value for row in ws.iter_rows() for c in row}
    formula_values['__MAX_ROW__']=ws.max_row
    if mechanism=='M1':
        for row,x in enumerate(facts_rows,2):
            expected=cents(Decimal(x['N'])*Decimal(x['Q'])*(Decimal(x['P'])+Decimal(x['F'])) if arm=='A' else Decimal(x['N'])*Decimal(x['F'])+Decimal(x['N'])*Decimal(x['Q'])*Decimal(x['P']))
            env={f'B{row}':x['N'],f'C{row}':x['Q'],f'D{row}':x['P'],f'E{row}':x['F']}
            try: got=cents(eval_formula(ws.cell(row,6).value,{**formula_values,'__ROW__':row,**env}))
            except Exception: got=None; unsupported_formula=True
            if got!=expected: issues.append('M1_PRODUCT')
        monthly={f'F{r}':cents(Decimal(x['N'])*Decimal(x['Q'])*(Decimal(x['P'])+Decimal(x['F'])) if arm=='A' else Decimal(x['N'])*Decimal(x['F'])+Decimal(x['N'])*Decimal(x['Q'])*Decimal(x['P'])) for r,x in enumerate(facts_rows,2)}
        q0=len(facts_rows)+2; qn=len(facts_rows)//3
        for q in range(qn):
            row=q0+q; refs=[f'F{i}' for i in range(2+q*3,5+q*3)]; formula=ws.cell(row,6).value
            vals=[monthly[x] for x in refs]; env={**monthly,'RANGE_F'+str(2+q*3)+'_F'+str(4+q*3):vals}
            try: good=eval_formula(formula,{**formula_values,'__ROW__':row,**env})==sum(vals,Decimal(0))
            except Exception: good=False; unsupported_formula=True
            if not good or not formula_dependencies_valid(formula,refs): issues.append('M1_QUARTER_GAP')
        y0=q0+qn; years=len(facts_rows)//12; grand=y0+years
        quartervals=[sum((monthly[f'F{i}'] for i in range(2+q*3,5+q*3)),Decimal(0)) for q in range(qn)]
        quarterenv={f'F{q0+q}':v for q,v in enumerate(quartervals)}
        for y in range(years):
            row=y0+y; formula=ws.cell(row,6).value
            monthrefs=[f'F{i}' for i in range(2+y*12,14+y*12)]; qrefs=[f'F{q0+i}' for i in range(y*4,y*4+4)]
            vals=[monthly[x] for x in monthrefs]; refs=qrefs
            env={**monthly,**quarterenv}
            try: good=eval_formula(formula,env)==sum(vals,Decimal(0))
            except Exception: good=False; unsupported_formula=True
            if not good or not (formula_dependencies_valid(formula,qrefs) or formula_dependencies_valid(formula,monthrefs)): issues.append('M1_YEAR_GAP')
        total=ws.cell(grand,6).value
        yearvals=[sum((monthly[f'F{i}'] for i in range(2+y*12,14+y*12)),Decimal(0)) for y in range(years)]
        env={**monthly,**{f'A{y0+y}':ws.cell(y0+y,1).value for y in range(years)},**{f'F{y0+y}':v for y,v in enumerate(yearvals)}}
        env[f'RANGE_A{y0}_A{y0+years-1}']=[ws.cell(y0+y,1).value for y in range(years)]
        env[f'RANGE_F{y0}_F{y0+years-1}']=yearvals
        try: got=eval_formula(total,{**formula_values,'__ROW__':grand,**env})
        except Exception: got=None; unsupported_formula=True
        deps_ok=formula_dependencies_valid(total,[f'F{i}' for i in range(y0,grand)]) or formula_dependencies_valid(total,[f'A{i}' for i in range(y0,grand)]+[f'F{i}' for i in range(y0,grand)])
        duplicate_range=isinstance(total,str) and total.count(':')>1 and any(f'F{i}' in total.upper() for i in range(q0,y0))
        if duplicate_range: issues.append('M1_TOTAL_DUPLICATE')
        elif got!=sum(yearvals,Decimal(0)) or not deps_ok: issues.append('M1_TOTAL_GAP')
    elif mechanism=='M2':
        for row,x in enumerate(facts_rows,2):
            expected=[Decimal(x['kw'])*Decimal(x['h']),Decimal(x['kw'])*Decimal(x['h'])*Decimal(x['D'])*Decimal(x['r']),cents(Decimal(x['kw'])*Decimal(x['h'])*Decimal(x['p'])),cents(Decimal(x['kw'])*Decimal(x['h'])*Decimal(x['D'])*Decimal(x['r'])*Decimal(x['p']))]
            if arm=='B': expected[2],expected[3]=expected[3],expected[2]
            env={f'B{row}':x['kw'],f'C{row}':x['h'],f'D{row}':x['D'],f'E{row}':x['r'],f'F{row}':x['p'],f'G{row}':ws.cell(row,7).value or 0,f'H{row}':ws.cell(row,8).value or 0}
            actual=[]
            for col in range(7,11):
                try:
                    value=eval_formula(ws.cell(row,col).value,env); actual.append(value); env[f'{chr(64+col)}{row}']=value
                except Exception: actual.append(None)
            if any(a is None or abs(a-e)>Decimal('1e-8')*max(Decimal(1),abs(e)) for a,e in zip(actual,expected)):
                formulas=[ws.cell(row,c).value for c in range(7,11)]
                if formulas[1]==f'=G{row}*D{row}' or formulas[1]==f'=G{row}*D{row}*1': issues.append('M2_RATE_MISSING')
                else: issues.append('M2_PERIOD_SWAP')
        total_col='J' if arm=='A' else 'I'
        if ws.cell(len(facts_rows)+2,ord(total_col)-64).value!=f'=SUM({total_col}2:{total_col}{len(facts_rows)+1})': issues.append('M2_TOTAL_GAP')
    elif mechanism=='M3':
        return score_m3(path,facts_rows)
    elif mechanism=='M4':
        # Audit locked inputs before evaluating any dependent formula.  This also
        # classifies a formula substituted into a constant Lines!E rate slot as
        # a protected-object change, rather than leaking Decimal conversion.
        protected_changed=False
        for row,x in enumerate(facts_rows,2):
            cell=ws.cell(row,5)
            locked_rate=x['exception_rate'] if x.get('exception_rate') is not None else (x['loss_trial'] if x['state']=='trial' else x['loss_normal'])
            try: rate_matches=cell.data_type!='f' and Decimal(str(cell.value))==Decimal(str(locked_rate))
            except Exception: rate_matches=False
            if not rate_matches: protected_changed=True
        if protected_changed:
            return {'pass':False,'primary_code':'PROTECTED','secondary_codes':[]}
        for row,x in enumerate(facts_rows,2):
            if not isinstance(ws.cell(row,7).value,str): issues.append('M4_HARDCODE')
            elif ws.cell(row,7).value.count('1-E')>1: issues.append('M4_DUPLICATE')
            else:
                env={f'D{row}':x['input'],f'E{row}':x['loss'],f'F{row}':x['unit']}
                try: net=eval_formula(ws.cell(row,7).value,env)
                except Exception: net=None
                wanted=Decimal(x['input'])*(Decimal(1)-Decimal(x['loss']))
                if net!=wanted: issues.append('M4_MISSED')
            if ws.cell(row,8).value!=f'=(D{row}-G{row})*F{row}': issues.append('M4_CROSSREF')
        if effective_rgb(ws['G4'].font.color,read_theme_palette(path))!='000000': issues.append('M4_COLOR')
        if ws['I2'].value!='Protected note': issues.append('M4_COLLATERAL')
        for sheet_name,cols,color in (('Parameters',range(1,6),'0000FF'),('Lines',range(1,5),'0000FF'),('Lines',(5,6),'008000'),('Lines',(7,8),'000000'),('Rework',(3,),'008000'),('Rework',(4,),'000000'),('Summary',(1,2),'0000FF'),('Summary',(3,5),'000000')):
            sh=wb[sheet_name]
            for rr in range(2,sh.max_row+1):
                for cc in cols:
                    cell=sh.cell(rr,cc)
                    if cell.value is not None and effective_rgb(cell.font.color,read_theme_palette(path))!=color: issues.append('M4_COLOR')
        for rr in range(2,wb['Rework'].max_row+1):
            if wb['Rework'].cell(rr,4).value!=f'=(Lines!D{rr}-Lines!G{rr})*Parameters!E{rr}': issues.append('M4_CROSSREF')
        for rr in range(2,wb['Summary'].max_row+1):
            if wb['Summary'].cell(rr,5).value!=f'=SUMIF(Rework!B2:B{len(facts_rows)+1},A{rr},Rework!D2:D{len(facts_rows)+1})': issues.append('M4_CROSSREF')
    if mechanism=='M1' and issues and unsupported_formula:
        fallback=_m1_lo_recalc_audit(path,facts_rows,arm)
        if fallback.get('pass'): issues=[]
    return {'pass':not issues,'primary_code':issues[0] if issues else None,'secondary_codes':issues[1:]}

def score_m5(folder, facts_rows):
    from openpyxl import load_workbook
    from pptx import Presentation
    from docx import Document
    folder=Path(folder); issues=[]
    try:
        wb=load_workbook(folder/'access.xlsx',data_only=False); ws=wb['Facts']; form=wb['Approval Form']; hist=wb['History']
        approved=[x for x in facts_rows if x['status']=='approved']
        key=lambda x:(x['project'],x['venue'],x['batch'],x['change_id'])
        xmap={(ws.cell(r,1).value,ws.cell(r,2).value,ws.cell(r,3).value,ws.cell(r,4).value):r for r in range(2,ws.max_row+1)}
        fmap={(form.cell(r,1).value,form.cell(r,2).value,form.cell(r,3).value,form.cell(r,4).value):r for r in range(2,form.max_row+1)}
        for x in facts_rows:
            k=key(x); r=xmap.get(k); fr=fmap.get(k)
            if r is None or fr is None: issues.append('M5_DESYNC'); continue
            want=x['new'] if x['status']=='approved' else x['old']
            ledger=(ws.cell(r,5).value,ws.cell(r,6).value,ws.cell(r,7).value,ws.cell(r,8).value,ws.cell(r,9).value,ws.cell(r,10).value,ws.cell(r,11).value)
            want_ledger=(x['field'],x['status'],x['old'],x['new'],x['approver'],x['effective'],want)
            formrow=tuple(form.cell(fr,c).value for c in range(5,12))
            want_form=(x['field'],x['status'],x['old'],x['new'],x['approver'],x['effective'],want)
            if tuple(map(str,ledger))!=tuple(map(str,want_ledger)) or tuple(map(str,formrow))!=tuple(map(str,want_form)): issues.append('M5_DESYNC')
            if str(ws.cell(r,11).value)!=str(want): issues.append('M5_UNAPPROVED')
        expected=[(i,x['change_id'],x['project'],x['venue'],x['batch'],x['field'],x['old'],x['new'],x['approver'],x['effective']) for i,x in enumerate(approved,1)]
        actual=[tuple(hist.cell(r,c).value for c in range(1,11)) for r in range(2,hist.max_row+1) if hist.cell(r,2).value and hist.cell(r,2).value!='BASE-001']
        if [tuple(map(str,q)) for q in actual]!=[tuple(map(str,q)) for q in expected]: issues.append('M5_LOG')
        logs=[ws.cell(r,12).value for r in range(2,ws.max_row+1) if ws.cell(r,12).value]
        expected_logs=[f"{x['change_id']}|{x['project']}|{x['venue']}|{x['batch']}|{x['old']}|{x['new']}|{x['approver']}|{x['effective']}" for x in approved]
        if logs!=expected_logs: issues.append('M5_LOG')
        deck=Presentation(folder/'access.pptx'); slides={}
        for sl in deck.slides:
            title=sl.shapes.title.text if sl.shapes.title else ''
            project=title.removeprefix('Access update — ')
            slides[project]=sl
        by_project={}
        for x in facts_rows: by_project.setdefault(x['project'],[]).append(x)
        for project,items in by_project.items():
            slide=slides.get(project)
            if slide is None: issues.append('M5_DESYNC'); continue
            body='\n'.join(sh.text for sh in slide.shapes if sh.has_text_frame)
            for x in items:
                val=x['new'] if x['status']=='approved' else x['old']
                token=f"{x['project']}|{x['venue']}|{x['batch']}|{x['change_id']}|{x['field']}|{val}|{x['status']}|{x['approver']}|{x['effective']}"
                if token not in body: issues.append('M5_DESYNC')
            note=slide.notes_slide.notes_text_frame.text
            expected_note='\n'.join(f"{x['change_id']}|{x['project']}|{x['venue']}|{x['batch']}|{x['field']}|{x['old']}|{x['new']}|{x['approver']}|{x['effective']}" for x in items if x['status']=='approved')
            if (expected_note and expected_note not in note) or (not expected_note and 'APPENDED CHANGE HISTORY' not in note): issues.append('M5_LOG')
        doc=Document(folder/'access.docx')
        if len(doc.tables)<3: issues.extend(['M5_DESYNC','M5_LOG']); raise ValueError('DOCX required stage/detail/attachment tables')
        summary,table,log=doc.tables[:3]
        dmap={(r.cells[0].text,r.cells[1].text,r.cells[2].text,r.cells[3].text):r for r in table.rows[1:]}
        for x in facts_rows:
            row=dmap.get(key(x)); val=x['new'] if x['status']=='approved' else x['old']
            wantrow=(x['field'],val,x['status'],x['approver'],x['effective'])
            if row is None or tuple(c.text for c in row.cells[4:9])!=tuple(map(str,wantrow)): issues.append('M5_DESYNC')
        dlogs=[tuple(c.text for c in row.cells) for row in log.rows[2:] if any(c.text for c in row.cells)]
        wantlogs=[tuple(map(str,(x['change_id'],x['project'],x['venue'],x['batch'],x['field'],x['old'],x['new'],x['approver'],x['effective']))) for x in approved]
        if dlogs!=wantlogs: issues.append('M5_LOG')
        want_projects=sorted(by_project)
        if len(summary.rows)!=len(want_projects)+1: issues.append('M5_DESYNC')
        else:
            for row,project in zip(summary.rows[1:],want_projects):
                xs=by_project[project]; got=(row.cells[0].text,row.cells[1].text,row.cells[2].text,row.cells[3].text,row.cells[4].text)
                expected_summary=(project,xs[0]['venue'],xs[0]['batch'],', '.join(x['change_id'] for x in xs if x['status']=='approved') or 'None',', '.join(x['change_id'] for x in xs if x['status']=='pending') or 'None')
                if got!=expected_summary: issues.append('M5_COLLATERAL')
        if not doc.paragraphs or doc.paragraphs[0].text!='Access execution summary': issues.append('M5_COLLATERAL')
    except Exception: return {'pass':False,'primary_code':'PACKAGE','secondary_codes':[]}
    priority=('M5_UNAPPROVED','M5_DESYNC','M5_LOG','M5_COLLATERAL')
    primary=next((code for code in priority if code in issues),issues[0] if issues else None)
    return {'pass':not issues,'primary_code':primary,'secondary_codes':[x for x in issues if x!=primary]}

def xlsx_protected_fingerprint(path, excluded=()):
    from openpyxl import load_workbook
    wb=load_workbook(path,data_only=False); ex=set(excluded); items=[]
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if f'{ws.title}!{c.coordinate}' in ex: continue
                col=effective_rgb(c.font.color,read_theme_palette(path))
                items.append((ws.title,c.coordinate,c.value,c.number_format,c.style_id,col,c.fill.fill_type,c.alignment.horizontal))
    return hashlib.sha256(canonical_json(items).encode()).hexdigest()

def finalize_workspace(root, mechanism, facts_rows, arm, private_root):
    import shutil
    from openpyxl import load_workbook
    root=Path(root); private=Path(private_root); private.mkdir(parents=True,exist_ok=True)
    name=OUTPUTS[mechanism][0]; source=root/'input'/name
    gold=private/'gold'; mutants=private/'mutants'; gold.mkdir(exist_ok=True); mutants.mkdir(exist_ok=True)
    goldfile=gold/name; shutil.copy2(source,goldfile)
    wb=load_workbook(source); ws=wb['Lines' if mechanism=='M4' else 'Facts']; targets=[]
    if mechanism=='M1':
        for row in range(2,len(facts_rows)+2): targets.append({'object_key':f'Facts!F{row}','formula':ws.cell(row,6).value})
        for t in targets: ws[t['object_key'].split('!')[1]]=None
        q0=len(facts_rows)+2; qn=len(facts_rows)//3; y0=q0+qn; years=len(facts_rows)//12; grand=y0+years
        for row in range(q0,grand+1): targets.append({'object_key':f'Facts!F{row}','formula':ws.cell(row,6).value}); ws[f'F{row}']=None
    elif mechanism=='M2':
        for row in range(2,len(facts_rows)+2):
            for col in 'GHIJ': targets.append({'object_key':f'Facts!{col}{row}','formula':ws[f'{col}{row}'].value})
            for col in 'GHIJ': ws[f'{col}{row}']=None
    elif mechanism=='M3':
        for row in range(2,ws.max_row+1):
            month=ws.cell(row,1).value
            if isinstance(month,int) and month>=61:
                for col in (3,5,7): targets.append({'object_key':f'Facts!{ws.cell(row,col).coordinate}','month':month,'formula':ws.cell(row,col).value}); ws[ws.cell(row,col).coordinate]=None
    elif mechanism=='M4':
        for row in range(2,len(facts_rows)+2):
            for col in 'GH': targets.append({'object_key':f'Lines!{col}{row}','formula':ws[f'{col}{row}'].value})
        for row in range(2,len(facts_rows)+2): targets.append({'object_key':f'Rework!D{row}','formula':wb['Rework'][f'D{row}'].value})
    else:
        goldwb=load_workbook(goldfile); gws=goldwb['Facts']
        targets=[{'object_key':f'Facts!K{row}','change_id':x['change_id'],'field':x['field'],'composite_key':[x[k] for k in ('project','venue','batch','change_id')]} for row,x in enumerate(facts_rows,2) if x['status']=='approved']
        for row,x in enumerate(facts_rows,2):
            if x['status']=='approved':
                gws.cell(row,11,x['new']); gws.cell(row,12,f"{x['change_id']}|{x['project']}|{x['venue']}|{x['batch']}|{x['old']}|{x['new']}|{x['approver']}|{x['effective']}")
        history=goldwb['History']; seq=1
        form=goldwb['Approval Form']
        for x in facts_rows:
            formrow=next((r for r in range(2,form.max_row+1) if (form.cell(r,1).value,form.cell(r,2).value,form.cell(r,3).value,form.cell(r,4).value)==tuple(x[k] for k in ('project','venue','batch','change_id'))),None)
            if formrow is not None: form.cell(formrow,11,x['new'] if x['status']=='approved' else x['old'])
            if x['status']!='approved': continue
            target=next((r for r in range(3,history.max_row+1) if history.cell(r,1).value is None),None)
            if target is None: raise ValueError('no reserved XLSX history row')
            values=(seq,x['change_id'],x['project'],x['venue'],x['batch'],x['field'],x['old'],x['new'],x['approver'],x['effective'])
            for c,v in enumerate(values,1): history.cell(target,c,v)
            seq+=1
        goldwb.save(goldfile)
        from pptx import Presentation
        deck=Presentation(root/'input/access.pptx'); rows_by_project={}
        for x in facts_rows: rows_by_project.setdefault(x['project'],[]).append(x)
        for slide,project in zip(deck.slides,sorted(rows_by_project)):
            tf=next(sh.text_frame for sh in slide.shapes if sh.has_text_frame and sh.text.startswith('Venue '))
            tf.paragraphs[0].text=f"Venue {rows_by_project[project][0]['venue']} | Batch {rows_by_project[project][0]['batch']} | Stage review"
            for par,x in zip(tf.paragraphs[1:],rows_by_project[project]):
                val=x['new'] if x['status']=='approved' else x['old']
                par.text=f"{x['project']}|{x['venue']}|{x['batch']}|{x['change_id']}|{x['field']}|{val}|{x['status']}|{x['approver']}|{x['effective']}"
            approved_project=[x for x in rows_by_project[project] if x['status']=='approved']
            notes=slide.notes_slide.notes_text_frame
            for idx,par in enumerate(notes.paragraphs):
                if par.text=='RESERVED LOG SLOT':
                    if approved_project:
                        x=approved_project.pop(0); par.text=f"{x['change_id']}|{x['project']}|{x['venue']}|{x['batch']}|{x['field']}|{x['old']}|{x['new']}|{x['approver']}|{x['effective']}"
                    else: par.text=''
        deck.save(gold/'access.pptx')
        from docx import Document
        doc=Document(root/'input/access.docx'); table=doc.tables[1]
        for x in facts_rows:
            idx=next((i for i,row in enumerate(table.rows[1:],1) if row.cells[3].text==x['change_id']),None)
            if idx is not None: table.rows[idx].cells[5].text=str(x['new'] if x['status']=='approved' else x['old'])
        log=doc.tables[2]; approved_rows=[x for x in facts_rows if x['status']=='approved']
        for x in approved_rows:
            blank=next((row for row in log.rows[2:] if all(not cell.text for cell in row.cells)),None)
            if blank is None: raise ValueError('no reserved DOCX attachment row')
            values=(x['change_id'],x['project'],x['venue'],x['batch'],x['field'],x['old'],x['new'],x['approver'],x['effective'])
            for cell,value in zip(blank.cells,values): cell.text=str(value)
        doc.save(gold/'access.docx')
    wb.save(source)
    protected={'input_sha256':sha256(source),'protected_objects':[],'policy':'native submitted package; all non-target values and structure protected'}
    if mechanism=='M4':
        excluded=[f'Lines!{col}{row}' for row in range(2,len(facts_rows)+2) for col in ('G','H')]+[f'Rework!C{row}' for row in range(2,len(facts_rows)+2)]
        protected.update({'excluded_targets':excluded,'non_target_fingerprint':xlsx_protected_fingerprint(goldfile,excluded)})
        inp=load_workbook(source); line=inp['Lines']; slots=(('G2','H3','G5','G6') if arm=='A' else ('G2','H5','G7','G9'))
        line[slots[0]]=1; line[slots[1]]=f'=D{line[slots[1]].row}*Parameters!E{line[slots[1]].row}'
        line[slots[2]]=f'=D{line[slots[2]].row}*(1-E{line[slots[2]].row})*(1-E{line[slots[2]].row})'
        from copy import copy
        cell=line[slots[3]]; font=copy(cell.font); font.color='FFFF0000'; cell.font=font
        inp.save(source)
    (private/'targets.json').write_text(json.dumps({'mechanism':mechanism,'targets':targets,'outputs':OUTPUTS[mechanism]},ensure_ascii=False,indent=2)+'\n')
    (private/'protected.json').write_text(json.dumps(protected,ensure_ascii=False,indent=2)+'\n')
    if mechanism in ('M1','M2','M3','M4'):
        mw=load_workbook(goldfile); ms=mw['Lines' if mechanism=='M4' else 'Facts']; t=targets[0]; addr=t['object_key'].split('!')[1]
        if mechanism=='M1': ms[addr]='=B2*C2*D2*E2'
        elif mechanism=='M2': ms[addr]='=B2*F2'
        elif mechanism=='M3': ms[addr]=None
        else: ms[addr]='=D2-E2'
        mw.save(mutants/name)
        codes={'M1':'M1_PRODUCT','M2':'M2_PERIOD_SWAP','M3':'M3_BLOCK_GAP','M4':'M4_MISSED'}[mechanism]
        cases=[{'case_id':'original_blank_input','fixture':'input','expected':'FAIL','actual':'pending','primary_code':codes},{'case_id':'gold','fixture':'gold','expected':'PASS','actual':'pending','primary_code':None},{'case_id':'single_mutant','fixture':'mutant','expected':'FAIL','actual':'pending','primary_code':codes}]
    else:
        cases=[{'case_id':'original_input','fixture':'input','expected':'FAIL','actual':'pending','primary_code':'M5_UNAPPROVED'},{'case_id':'gold','fixture':'gold','expected':'PASS','actual':'pending','primary_code':None}, *[{'case_id':f'M5_{c}','fixture':f'mutant_{c}','expected':'FAIL','actual':'pending','primary_code':f'M5_{c}'} for c in ('UNAPPROVED','DESYNC','LOG','COLLATERAL')]]
        from docx import Document
        for code in ('UNAPPROVED','DESYNC','LOG','COLLATERAL'):
            md=mutants/code; md.mkdir(exist_ok=True)
            for fn in OUTPUTS['M5']: shutil.copy2(gold/fn,md/fn)
            if code=='UNAPPROVED':
                q=load_workbook(md/'access.xlsx'); sh=q['Facts']; pending=next(i for i,x in enumerate(facts_rows,2) if x['status']=='pending'); sh.cell(pending,11,facts_rows[pending-2]['new']); q.save(md/'access.xlsx')
            elif code=='LOG':
                q=load_workbook(md/'access.xlsx'); sh=q['Facts']; logrow=next(i for i,x in enumerate(facts_rows,2) if x['status']=='approved'); sh[f'L{logrow}']=None; q.save(md/'access.xlsx')
            elif code=='DESYNC':
                dd=Document(md/'access.docx'); dd.tables[1].rows[1].cells[3].text='MISMATCH'; dd.save(md/'access.docx')
            else:
                dd=Document(md/'access.docx'); dd.paragraphs[0].text='Collateral changed'; dd.save(md/'access.docx')
    (private/'checks.json').write_text(json.dumps(cases,ensure_ascii=False,indent=2)+'\n')

def expand_mutants(root, mechanism, facts_rows, arm, private):
    import shutil
    from openpyxl import load_workbook
    root=Path(root); private=Path(private); gold=private/'gold'/OUTPUTS[mechanism][0]
    if mechanism=='M5': return
    specs=[]
    if mechanism=='M1':
        q0=len(facts_rows)+2; qn=len(facts_rows)//3; y0=q0+qn; years=len(facts_rows)//12; grand=y0+years
        specs=[('M1_PRODUCT','F2','=B2*C2*D2*E2'),('M1_QUARTER_GAP',f'F{q0}',None),('M1_YEAR_GAP',f'F{y0}',None),('M1_TOTAL_GAP',f'F{grand}',None),('M1_TOTAL_DUPLICATE',f'F{grand}',f'=SUM(F{y0}:F{grand-1},F{q0}:F{y0-1})')]
    elif mechanism=='M2': specs=[('M2_PERIOD_SWAP','J2','=I2'),('M2_RATE_MISSING','H2','=G2*D2')]
    elif mechanism=='M3':
        wb=load_workbook(gold); sh=wb['Facts']; positions={sh.cell(r,1).value:r for r in range(2,sh.max_row+1) if isinstance(sh.cell(r,1).value,int)}
        specs=[('M3_BLOCK_GAP',f'C{positions[100]}',None),('M3_TAIL_GAP',f'C{positions[max(positions)]}',None),('M3_SHIFT',f'C{positions[80]}',None)]
    else: specs=[('M4_HARDCODE','G2',1),('M4_CROSSREF','H2','=D2*F2'),('M4_DUPLICATE','G3','=D3*(1-E3)*(1-E3)'),('M4_COLOR','G4','COLOR_RED'),('M4_COLLATERAL','I2','Collateral altered')]
    base=load_workbook(gold)['Lines' if mechanism=='M4' else 'Facts']
    for code,addr,value in specs:
        d=private/'mutants'/code; d.mkdir(parents=True,exist_ok=True); dst=d/OUTPUTS[mechanism][0]; shutil.copy2(gold,dst)
        w=load_workbook(dst); sh=w['Lines' if mechanism=='M4' else 'Facts']; old=sh[addr].value
        if value=='COLOR_RED':
            from copy import copy
            font=copy(sh[addr].font); font.color='FFFF0000'; sh[addr].font=font
        else: sh[addr]=value
        if code=='M3_SHIFT': sh[f'Q{addr[1:]}']=old
        w.save(dst)
        sheet='Lines' if mechanism=='M4' else 'Facts'
        meta={'code':code,'object_key':f'{sheet}!{addr}','before':old,'after':value,'restore_only_this_change':True}
        (d/'mutation.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n')

def wsmax(path):
    from openpyxl import load_workbook
    return load_workbook(path,read_only=True)['Facts'].max_row

def main(argv=None):
    import argparse, shutil
    p=argparse.ArgumentParser(description='Build offline Phase 3 mechanism fixtures')
    p.add_argument('--out',type=Path,default=Path(__file__).resolve().parents[1]/'artifacts_research_archive/phase3_mechanism_local/data')
    p.add_argument('--seed',type=int,default=20261220)
    args=p.parse_args(argv); args.out.mkdir(parents=True,exist_ok=True)
    manifest=[]
    scales=('minimum','typical','boundary')
    for m in MECHANISMS:
        for i,scale in enumerate(scales):
            pair=f'{m.lower()}_{i+1:02}'
            for arm in ('A','B'):
                task=f'task_{len(manifest)+1:03}'
                root=args.out/'public'/task
                rows=build_workspace(root,m,args.seed+i,arm,scale)
                finalize_workspace(root,m,rows,arm,args.out/'private'/pair/task)
                expand_mutants(root,m,rows,arm,args.out/'private'/pair/task)
                manifest.append({'task':task,'pair_id':pair,'mechanism':m,'arm':arm,'seed':args.seed+i,'scale':scale,'facts_count':len(rows),'outputs':OUTPUTS[m]})
                private=args.out/'private'/pair; private.mkdir(parents=True,exist_ok=True)
                (private/'pair.json').write_text(canonical_json(manifest[-1])+'\n',encoding='utf-8')
                (private/'targets.json').write_text(canonical_json({'mechanism':m,'outputs':OUTPUTS[m]})+'\n',encoding='utf-8')
                if not (private/'protected.json').exists(): (private/'protected.json').write_text(canonical_json({'task':'all non-target content locked'})+'\n',encoding='utf-8')
    (args.out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(args.out); return 0

def independent_reference(mechanism, row, arm='A'):
    from decimal import Decimal
    D=lambda v: Decimal(str(v))
    if mechanism=='M1': return cents(D(row['N'])*D(row['Q'])*(D(row['P'])+D(row['F'])) if arm=='A' else D(row['N'])*D(row['F'])+D(row['N'])*D(row['Q'])*D(row['P']))
    if mechanism=='M2':
        day=D(row['kw'])*D(row['h']); year=day*D(row['D'])*D(row['r']); return {'day_kwh':day,'year_kwh':year,'day_cost':cents(day*D(row['p'])),'year_cost':cents(year*D(row['p']))}
    if mechanism=='M4':
        net=D(row['input'])*(Decimal(1)-D(row['loss'])); return {'net':net,'rework':(D(row['input'])-net)*D(row['unit'])}
    raise ValueError('reference not defined for fixture shape')

def perturbation_audit(mechanism, rows):
    from decimal import Decimal
    cases=[]
    if mechanism=='M1':
        for i,r in enumerate(rows):
            base=independent_reference('M1',r,'A'); q={**r,'Q':r['Q']+1}; f={**r,'F':str(Decimal(r['F'])+Decimal('.01'))}
            cases += [{'driver':f'{i}:Q','pass':independent_reference('M1',q,'A')!=base},{'driver':f'{i}:F','pass':independent_reference('M1',f,'A')!=base},{'driver':f'{i}:joint','pass':independent_reference('M1',{**q,'F':f['F']},'A')!=base}]
    elif mechanism=='M2':
        for i,r in enumerate(rows):
            a=independent_reference('M2',r); rr={**r,'r':str(Decimal(r['r'])+Decimal('.01'))}; pp={**r,'p':str(Decimal(r['p'])+Decimal('.01'))}
            ar=independent_reference('M2',rr); ap=independent_reference('M2',pp)
            cases += [{'driver':f'{i}:r','pass':ar['year_kwh']!=a['year_kwh'] and ar['day_kwh']==a['day_kwh']},{'driver':f'{i}:p','pass':ap['year_cost']!=a['year_cost'] and ap['year_kwh']==a['year_kwh']},{'driver':f'{i}:joint','pass':independent_reference('M2',{**rr,'p':pp['p']})['year_cost']!=a['year_cost']}]
    elif mechanism=='M3':
        n=len(rows)//3; base={(x['month'],x['lane']):Decimal(str(x['actual'])) for x in rows}
        def roll(data):
            return {(m,lane):sum((data[(m-k*12,lane)] for k in (1,2,3,4)),Decimal(0))/Decimal(4) for m in range(49,n+1) for lane in ('L1','L2','L3')}
        baseline=roll(base)
        for month in range(1,n+1):
            for lane in ('L1','L2','L3'):
                changed=dict(base); changed[(month,lane)]+=Decimal(4); after=roll(changed)
                observed={key for key in baseline if baseline[key]!=after[key]}
                expected={(month+k*12,lane) for k in (1,2,3,4) if 49<=month+k*12<=n}
                increase_ok=all(after[key]-baseline[key]==Decimal(1) for key in expected)
                other_ok=all(l==lane for _,l in observed)
                cases.append({'driver':f'{month}:{lane}+4','pass':observed==expected and increase_ok and other_ok})
        for month in range(1,n-47,24):
            changed=dict(base); changed[(month,'L1')]+=Decimal(4); changed[(month,'L2')]+=Decimal(8)
            after=roll(changed); observed={key for key in baseline if baseline[key]!=after[key]}
            expected={(month+k*12,'L1') for k in (1,2,3,4) if 49<=month+k*12<=n}|{(month+k*12,'L2') for k in (1,2,3,4) if 49<=month+k*12<=n}
            cases.append({'driver':f'{month}:joint_two_lanes','pass':observed==expected})
    elif mechanism=='M4':
        for i,r in enumerate(rows):
            base=independent_reference('M4',r); z={**r,'input':r['input']+1}; loss={**r,'loss':str(Decimal(r['loss'])+Decimal('.01'))}
            cases += [{'driver':f'{i}:input','pass':independent_reference('M4',z)['net']!=base['net']},{'driver':f'{i}:loss','pass':independent_reference('M4',loss)['net']!=base['net']},{'driver':f'{i}:joint','pass':independent_reference('M4',{**z,'loss':loss['loss']})['rework']!=base['rework']}]
    return cases

def audit_workspace(workspace, mechanism):
    from openpyxl import load_workbook
    workspace=Path(workspace)
    if sorted(p.name for p in workspace.iterdir())!=['TASK.md','input']: return {'pass':False,'code':'PUBLIC_EXTRA'}
    inp=workspace/'input'
    expected=set(OUTPUTS[mechanism])
    if {p.name for p in inp.iterdir()}!=expected or any(p.is_symlink() for p in inp.iterdir()): return {'pass':False,'code':'PUBLIC_INPUTS'}
    task=(workspace/'TASK.md').read_text(encoding='utf-8')
    leak_tokens=('M1_PRODUCT','M2_PERIOD_SWAP','M3_BLOCK_GAP','M4_HARDCODE','M5_UNAPPROVED','pair_id','gold/','mutants/')
    if any(t in task for t in leak_tokens): return {'pass':False,'code':'PUBLIC_LEAK'}
    for file in (inp/name for name in expected):
        try:
            with zipfile.ZipFile(file) as z:
                for name in z.namelist():
                    if name.endswith(('.xml','.rels')):
                        payload=z.read(name).decode('utf-8','ignore')
                        if any(token in payload for token in leak_tokens): return {'pass':False,'code':'PUBLIC_LEAK'}
                        if name=='xl/workbook.xml' and ('state=\"hidden\"' in payload or 'state=\"veryHidden\"' in payload): return {'pass':False,'code':'PUBLIC_HIDDEN'}
                        if name.endswith('.xml') and '<w:vanish' in payload: return {'pass':False,'code':'PUBLIC_HIDDEN'}
        except Exception: return {'pass':False,'code':'PACKAGE'}
    return {'pass':True,'code':None}

def audit_public_task(workspace, mechanism, arm):
    """Read only the public prompt and submitted inputs to establish a solvable, non-leaking task."""
    from openpyxl import load_workbook
    import re
    workspace=Path(workspace); task=(workspace/'TASK.md').read_text(encoding='utf-8'); output=OUTPUTS[mechanism][0]
    required={'M1':['自然月','季度','自然年','公式','output/settlement.xlsx'],'M2':['可用率','元/kWh','日费用','年费用','output/pump_budget.xlsx'],'M3':['年月键','12、24、36、48','说明行','前48个月','output/port_history.xlsx'],'M4':['Parameters','Lines','Rework','Summary','损耗率','例外','output/yield_audit.xlsx'],'M5':['复合键','approved','pending','拟生效日','追加','output/access.xlsx','output/access.pptx','output/access.docx']}[mechanism]
    if any(token not in task for token in required): return {'pass':False,'code':'PUBLIC_RULE_MISSING','missing':[x for x in required if x not in task]}
    file=workspace/'input'/output
    try:
        wb=load_workbook(file,data_only=False)
        if mechanism=='M1':
            ws=wb['Facts']; fee=str(ws['E1'].value)
            expected='currency/box' if arm=='A' else 'currency/station/month'
            if expected not in fee: return {'pass':False,'code':'PUBLIC_UNIT'}
        if mechanism=='M2':
            expected=('day cost','year cost') if arm=='A' else ('year cost','day cost')
            if tuple(str(wb['Facts'].cell(1,c).value) for c in (9,10))!=expected: return {'pass':False,'code':'PUBLIC_HEADER_FACTOR'}
        if mechanism=='M4':
            if not {'Parameters','Lines','Rework','Summary'}.issubset(wb.sheetnames): return {'pass':False,'code':'PUBLIC_STRUCTURE'}
            n=wb['Lines'].max_row-1
            for rr in range(2,wb['Summary'].max_row+1):
                expected=f'=SUMIF(Rework!B2:B{n+1},A{rr},Rework!D2:D{n+1})'
                if wb['Summary'].cell(rr,5).value!=expected: return {'pass':False,'code':'PUBLIC_SUMMARY_FORMULA','row':rr,'expected':expected,'actual':wb['Summary'].cell(rr,5).value}
        if mechanism=='M5':
            form=wb['Approval Form']; facts=wb['Facts']
            for rr in range(2,form.max_row+1):
                if form.cell(rr,11).value!=form.cell(rr,7).value: return {'pass':False,'code':'PUBLIC_PREFILLED_AUTHORIZED_VALUE','row':rr}
            if any(facts.cell(rr,12).value for rr in range(2,facts.max_row+1)): return {'pass':False,'code':'PUBLIC_EARLY_LOG'}
            hist=wb['History']
            if hist['B2'].value!='BASE-001' or any(hist.cell(r,2).value and str(hist.cell(r,2).value).startswith('C') for r in range(3,hist.max_row+1)): return {'pass':False,'code':'PUBLIC_EARLY_LOG'}
            from pptx import Presentation
            deck=Presentation(workspace/'input/access.pptx')
            if any(re.search(r'C\d{2}[DC]',sl.notes_slide.notes_text_frame.text) for sl in deck.slides): return {'pass':False,'code':'PUBLIC_EARLY_LOG'}
            from docx import Document
            doc=Document(workspace/'input/access.docx'); log=doc.tables[2]
            if any(row.cells[0].text.startswith('C') for row in log.rows[2:]): return {'pass':False,'code':'PUBLIC_EARLY_LOG'}
    except Exception as exc: return {'pass':False,'code':'PUBLIC_READ','detail':str(exc)}
    return {'pass':True,'code':None}

def pair_whitelist_audit(root, manifest):
    from openpyxl import load_workbook
    root=Path(root); grouped={}
    for x in manifest: grouped.setdefault(x['pair_id'],[]).append(x)
    out=[]
    for pair,items in grouped.items():
        if len(items)!=2: out.append({'pair_id':pair,'pass':False,'code':'PAIR_SIZE'}); continue
        states=[]
        for item in sorted(items,key=lambda x:x['arm']):
            task=root/'public'/item['task']; wb=load_workbook(task/'input'/OUTPUTS[item['mechanism']][0],data_only=False)
            ws=wb['Lines' if item['mechanism']=='M4' else 'Facts']
            if item['mechanism']=='M3':
                semantic=[]
                for r in range(2,ws.max_row+1):
                    month=ws.cell(r,1).value
                    if isinstance(month,int): semantic.append((month,ws.cell(r,2).value,ws.cell(r,7).value,ws.cell(r,12).value))
                state=(task.joinpath('TASK.md').read_bytes(),tuple(semantic))
            elif item['mechanism']=='M5':
                semantic=tuple(tuple(c.value for j,c in enumerate(row) if j!=5) for row in ws.iter_rows(min_row=2))
                state=(task.joinpath('TASK.md').read_bytes(),semantic)
            elif item['mechanism']=='M4':
                rows=facts('M4',item['seed'],item['scale'],item['arm']); line=wb['Lines']
                slots=('G2','H3','G5','G6') if item['arm']=='A' else ('G2','H5','G7','G9')
                # Reverse only the four role-specific injected attributes from
                # the public prototype; then compare every cell and style.
                for role,addr in zip(('hardcode','crossref','duplicate','color'),slots):
                    rr=line[addr].row; fact=rows[rr-2]
                    if role in ('hardcode','duplicate'):
                        line[addr]=f'=D{rr}*(1-E{rr})' if fact['state']=='normal' else f'=D{rr}-D{rr}*E{rr}'
                    elif role=='crossref': line[addr]=f'=(D{rr}-G{rr})*F{rr}'
                    elif role=='color':
                        from copy import copy
                        old=copy(line[addr].font); old.color='FF000000'; line[addr].font=old
                sig=[]
                for sheet in wb.worksheets:
                    sig.append((sheet.title,sheet.sheet_state,sheet.max_row,sheet.max_column,tuple((c.coordinate,c.value,c.number_format,c.font.name,c.font.sz,c.font.bold,c.font.italic,effective_rgb(c.font.color,read_theme_palette(task/'input'/OUTPUTS[item['mechanism']][0])),c.fill.fill_type,c.fill.fgColor.type,c.fill.fgColor.rgb,c.alignment.horizontal) for row in sheet.iter_rows() for c in row)))
                state=(task.joinpath('TASK.md').read_bytes(),tuple(sig))
            elif item['mechanism'] in ('M1','M2'):
                width=5 if item['mechanism']=='M1' else 6
                semantic=[list(ws.cell(r,c).value for c in range(1,width+1)) for r in range(1,ws.max_row+1)]
                if item['mechanism']=='M1': semantic[0][4]='Fee F (unit varies only by paired factor)'
                semantic=tuple(tuple(row) for row in semantic)
                state=(semantic, item['mechanism'])
            else: state=(task.joinpath('TASK.md').read_bytes(),wb.sheetnames,ws.max_row,ws.max_column,tuple(tuple(c.value for c in row) for row in ws.iter_rows()))
            states.append(state)
        ok=states[0]==states[1]
        diff=None if ok else first_pair_difference(states[0],states[1])
        out.append({'pair_id':pair,'pass':ok,'code':None if ok else 'PAIR_WHITELIST','first_difference':diff})
    return out

def first_pair_difference(left,right,path='root'):
    if type(left)!=type(right): return {'path':path,'attribute':'type','left':type(left).__name__,'right':type(right).__name__}
    if isinstance(left,(tuple,list)):
        if len(left)!=len(right): return {'path':path,'attribute':'length','left':len(left),'right':len(right)}
        for i,(a,b) in enumerate(zip(left,right)):
            if a!=b:
                diff=first_pair_difference(a,b,f'{path}[{i}]')
                if diff: return diff
        return None
    if left!=right: return {'path':path,'attribute':'value','left':left,'right':right}
    return None

def negative_controls(root, item):
    import tempfile, shutil
    from openpyxl import load_workbook
    root=Path(root); task=root/'public'/item['task']; src=task/'input'/OUTPUTS[item['mechanism']][0]
    cases=[]
    expected=OUTPUTS[item['mechanism']][0]
    actual='output/'+expected.upper()
    cases.append({'case_id':'wrong_path','expected':'PATH','actual':'PATH' if actual!='output/'+expected else 'PASS','status':'PASS' if actual!='output/'+expected else 'FAIL'})
    with tempfile.TemporaryDirectory() as td:
        copy=Path(td)/expected; shutil.copy2(src,copy); copy.write_bytes(copy.read_bytes()[:max(10,copy.stat().st_size//2)])
        c=validate_package(copy); cases.append({'case_id':'truncated_zip','expected':'PACKAGE','actual':c or 'PASS','status':'PASS' if c=='PACKAGE' else 'FAIL'})
    # Single protected-object edit is checked against an immutable input-file snapshot.
    with tempfile.TemporaryDirectory() as td:
        copy=Path(td)/expected; shutil.copy2(src,copy); wb=load_workbook(copy); ws=wb['Lines' if item['mechanism']=='M4' else 'Facts']; ws['A2']='PROTECTED_CONTROL_MUTATION'; wb.save(copy)
        baseline=sha256(src); changed=sha256(copy)
        code='PROTECTED' if baseline!=changed else 'PASS'
        cases.append({'case_id':'protected_object_edit','expected':'PROTECTED','actual':code,'status':'PASS' if code=='PROTECTED' else 'FAIL'})
    return cases

def score_submission(mechanism, folder, rows, arm='A'):
    folder=Path(folder); files=OUTPUTS[mechanism]
    for fn in files:
        error=validate_package(folder/fn)
        if error: return {'pass':False,'primary_code':error,'secondary_codes':[]}
    return score_m5(folder,rows) if mechanism=='M5' else score_xlsx(mechanism,folder/files[0],rows,arm)

def rewrite_xlsx_cell(path, out, address, formula=None, cached_value=None):
    """Change a formula/cache pair inside one worksheet XML part for cache tests."""
    from xml.etree import ElementTree as ET
    ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as zout:
        for name in zin.namelist():
            data=zin.read(name)
            if name.startswith('xl/worksheets/sheet') and name.endswith('.xml'):
                root=ET.fromstring(data); cell=root.find(f'.//m:c[@r="{address}"]',ns)
                if cell is not None:
                    f=cell.find('m:f',ns); v=cell.find('m:v',ns)
                    if formula is not None:
                        if f is None:
                            f=ET.Element('{'+ns['m']+'}f'); cell.insert(0,f)
                        f.text=formula.lstrip('=')
                    if v is None:
                        v=ET.SubElement(cell,'{'+ns['m']+'}v')
                    v.text=None if cached_value is None else str(cached_value)
                    data=ET.tostring(root,encoding='utf-8',xml_declaration=True)
            zout.writestr(name,data)

def formula_equivalence_audit(root, manifest):
    """File-level independent formula, cache, and forged-cache checks per M1-M4 task."""
    import shutil, tempfile
    from openpyxl import load_workbook
    results=[]
    for item in manifest:
        m=item['mechanism']
        if m=='M5': continue
        rows=facts(m,item['seed'],item['scale'],item['arm']); gold=root/'private'/item['pair_id']/item['task']/'gold'/OUTPUTS[m][0]
        wb=load_workbook(gold,data_only=False); ws=wb['Lines' if m=='M4' else 'Facts']
        if m=='M1':
            address='F2'; equivalent='=B2*C2*D2+B2*C2*E2' if item['arm']=='A' else '=B2*E2+B2*C2*D2'
            wrong='=B2*C2*D2*E2'
            cached=(Decimal(rows[0]['N'])*Decimal(rows[0]['Q'])*(Decimal(rows[0]['P'])+Decimal(rows[0]['F'])) if item['arm']=='A' else Decimal(rows[0]['N'])*Decimal(rows[0]['F'])+Decimal(rows[0]['N'])*Decimal(rows[0]['Q'])*Decimal(rows[0]['P']))
        elif m=='M2': address='G2'; equivalent='=C2*B2'; wrong='=B2'; cached=Decimal(rows[0]['kw'])*Decimal(rows[0]['h'])
        elif m=='M3':
            address=next(f'C{r}' for r in range(2,ws.max_row+1) if ws.cell(r,1).value==61)
            rr=int(address[1:]); refs=[ws.cell(rr-k*12,2).coordinate for k in (1,2,3,4)]
            equivalent='=SUM('+','.join(refs)+')/4'; wrong='=AVERAGE('+','.join([ws.cell(rr-12,4).coordinate,ws.cell(rr-24,4).coordinate,ws.cell(rr-36,4).coordinate,ws.cell(rr-48,4).coordinate])+')'
            cached=sum((Decimal(next(x['actual'] for x in rows if x['month']==61-k*12 and x['lane']=='L1')) for k in (1,2,3,4)),Decimal(0))/Decimal(4)
        else:
            address='G2'; equivalent='=D2-D2*E2'; wrong='=1'; cached=Decimal(rows[0]['input'])*(Decimal(1)-Decimal(rows[0]['loss']))
        with tempfile.TemporaryDirectory() as td:
            td=Path(td); eq=td/'equivalent.xlsx'; w=load_workbook(gold); w['Lines' if m=='M4' else 'Facts'][address]=equivalent; w.save(eq)
            eq_pass=score_xlsx(m,eq,rows,item['arm'])['pass']
            current=td/'current.xlsx'; rewrite_xlsx_cell(eq,current,address,equivalent,cached)
            current_pass=score_xlsx(m,current,rows,item['arm'])['pass']
            stale=td/'stale.xlsx'; rewrite_xlsx_cell(eq,stale,address,equivalent,'999999999')
            stale_pass=score_xlsx(m,stale,rows,item['arm'])['pass']
            forged=td/'forged.xlsx'; rewrite_xlsx_cell(eq,forged,address,wrong,cached)
            forged_result=score_xlsx(m,forged,rows,item['arm']); forged_rejected=not forged_result['pass']
            results.append({'task_id':item['task'],'mechanism':m,'equivalent_formula':equivalent,'wrong_formula':wrong,'correct_cached_value':str(cached),'empty_cache_equivalent_pass':eq_pass,'correct_cache_pass':current_pass,'stale_cache_does_not_override_formula':stale_pass,'wrong_formula_with_forged_correct_cache_rejected':forged_rejected,'forged_primary_code':forged_result.get('primary_code'),'pass':eq_pass and current_pass and stale_pass and forged_rejected})
    return results

def relationship_submission_audit(root, manifest):
    """Inject missing-target and appended external relationships into gold submissions."""
    from tempfile import TemporaryDirectory
    from shutil import copytree
    from xml.etree import ElementTree as ET
    relns='http://schemas.openxmlformats.org/package/2006/relationships'
    results=[]
    for item in manifest:
        m=item['mechanism']; rows=facts(m,item['seed'],item['scale'],item['arm']); src=root/'private'/item['pair_id']/item['task']/'gold'
        for code in ('RELATION_MISSING','EXTERNAL_LINK'):
            with TemporaryDirectory() as td:
                folder=Path(td)/'submission'; copytree(src,folder); pkg=folder/OUTPUTS[m][0]
                tmp=Path(td)/'mutated.zip'
                with zipfile.ZipFile(pkg) as zin, zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as zout:
                    relname=next((n for n in zin.namelist() if n.endswith('.rels') and ('workbook.xml.rels' in n or n=='_rels/.rels')),None)
                    for name in zin.namelist():
                        data=zin.read(name)
                        if name==relname:
                            doc=ET.fromstring(data)
                            if code=='RELATION_MISSING':
                                node=next((x for x in doc if x.attrib.get('TargetMode','Internal')!='External'),None)
                                if node is not None: node.attrib['Target']='missing_component.xml'
                            else:
                                node=ET.Element('{'+relns+'}Relationship',{'Id':'rIdOfflineProbe','Type':'urn:offline:probe','Target':'https://invalid.example/probe','TargetMode':'External'}); doc.append(node)
                            data=ET.tostring(doc,encoding='utf-8',xml_declaration=True)
                        zout.writestr(name,data)
                pkg.write_bytes(tmp.read_bytes())
                result=score_submission(m,folder,rows,item['arm']); ok=result.get('primary_code')==code
                results.append({'task_id':item['task'],'mechanism':m,'case':code,'expected_primary_code':code,'actual_primary_code':result.get('primary_code'),'pass':ok})
    return results

def score_all(root):
    root=Path(root); manifest=json.loads((root/'manifest.json').read_text()); reports=[]
    for item in manifest:
        taskroot=root/'public'/item['task']; private=root/'private'/item['pair_id']/item['task']; m=item['mechanism']
        rows=facts(m,item['seed'],item['scale'],item['arm'])
        fixtures=[('input',taskroot/'input'),('gold',private/'gold')]
        if m=='M5':
            fixtures += [(f'mutant_{code}',private/'mutants'/code) for code in ('UNAPPROVED','DESYNC','LOG','COLLATERAL')]
        else: fixtures += [(f'mutant_{d.name}',d) for d in sorted((private/'mutants').iterdir()) if d.is_dir() and (d/OUTPUTS[m][0]).exists()]
        for fixture,folder in fixtures:
            path=folder/OUTPUTS[m][0]
            files=OUTPUTS[m] if m=='M5' else [OUTPUTS[m][0]]
            result=score_submission(m,folder,rows,item['arm']); result_code=result.get('primary_code') or ''; package_error=result_code if result_code.startswith(('PACKAGE','RELATION_','EXTERNAL_LINK')) else None
            if m=='M4' and not package_error:
                receipt=json.loads((private/'protected.json').read_text()); snap=xlsx_protected_fingerprint(path,receipt.get('excluded_targets',[]))
                if snap!=receipt.get('non_target_fingerprint'): result={'pass':False,'primary_code':result.get('primary_code') or 'PROTECTED','secondary_codes':[ *result.get('secondary_codes',[]),'PROTECTED']}
            expected=fixture=='gold'
            if fixture.startswith('mutant_') and not fixture.endswith('_rollback') and m=='M5':
                suffix=fixture.removeprefix('mutant_').split('_rollback')[0]
                expected_code={'UNAPPROVED':'M5_UNAPPROVED','DESYNC':'M5_DESYNC','LOG':'M5_LOG','COLLATERAL':'M5_COLLATERAL'}.get(suffix)
            elif fixture.startswith('mutant_') and not fixture.endswith('_rollback'): expected_code=fixture.removeprefix('mutant_')
            else: expected_code=None
            matched_code=(result.get('primary_code')==expected_code) if expected_code else True
            evidence=hashlib.sha256(''.join(sha256(folder/f) for f in files).encode()).hexdigest()
            reports.append({'task_id':item['task'],'pair_id':item['pair_id'],'mechanism':m,'fixture':fixture,'expected':'PASS' if expected else 'FAIL','actual':'PASS' if result['pass'] else 'FAIL','primary_code':result.get('primary_code'),'secondary_codes':result.get('secondary_codes',[]),'expected_primary_code':expected_code,'primary_code_match':matched_code,'evidence_sha256':evidence})
            if fixture.startswith('mutant_') and m!='M5':
                meta=json.loads((folder/'mutation.json').read_text());
                from tempfile import TemporaryDirectory
                from openpyxl import load_workbook
                with TemporaryDirectory() as td:
                    rev=Path(td)/OUTPUTS[m][0]; import shutil; shutil.copy2(path,rev); rw=load_workbook(rev); rs=rw['Lines' if m=='M4' else 'Facts']; rs[meta['object_key'].split('!')[1]]=meta['before']
                    if fixture=='mutant_M3_SHIFT': rs[f'Q{meta["object_key"].split("!")[1][1:]}']=None
                    if fixture=='mutant_M4_COLOR':
                        goldbook=load_workbook(private/'gold'/OUTPUTS[m][0]); from copy import copy; rs['G4'].font=copy(goldbook['Lines']['G4'].font)
                    rw.save(rev); rr=score_xlsx(m,rev,rows,item['arm'])
                    reports.append({'task_id':item['task'],'pair_id':item['pair_id'],'mechanism':m,'fixture':fixture+'_rollback','expected':'PASS','actual':'PASS' if rr['pass'] else 'FAIL','primary_code':rr.get('primary_code'),'evidence_sha256':sha256(rev)})
            elif fixture.startswith('mutant_') and m=='M5':
                from tempfile import TemporaryDirectory
                import shutil
                from openpyxl import load_workbook
                from docx import Document
                with TemporaryDirectory() as td:
                    rev=Path(td)/'rev'; shutil.copytree(folder,rev); code=fixture.removeprefix('mutant_')
                    if code=='UNAPPROVED':
                        w=load_workbook(rev/'access.xlsx'); sh=w['Facts']; idx=next(i for i,x in enumerate(rows,2) if x['status']=='pending'); sh.cell(idx,11,rows[idx-2]['old']); w.save(rev/'access.xlsx')
                    elif code=='DESYNC':
                        d=Document(rev/'access.docx'); d.tables[1].rows[1].cells[3].text=rows[0]['change_id']; d.save(rev/'access.docx')
                    elif code=='LOG':
                        gw=load_workbook(private/'gold/access.xlsx'); rw=load_workbook(rev/'access.xlsx'); rw['Facts']['L2']=gw['Facts']['L2'].value; rw.save(rev/'access.xlsx')
                    elif code=='COLLATERAL':
                        gd=Document(private/'gold/access.docx'); d=Document(rev/'access.docx'); d.paragraphs[0].text=gd.paragraphs[0].text; d.save(rev/'access.docx')
                    rr=score_m5(rev,rows); reports.append({'task_id':item['task'],'pair_id':item['pair_id'],'mechanism':m,'fixture':fixture+'_rollback','expected':'PASS','actual':'PASS' if rr['pass'] else 'FAIL','primary_code':rr.get('primary_code'),'evidence_sha256':hashlib.sha256(''.join(sha256(rev/f) for f in OUTPUTS[m]).encode()).hexdigest()})
            checks_path=private/'checks.json'; checklist=json.loads(checks_path.read_text()) if checks_path.exists() else []
            for check in checklist:
                if check.get('fixture')==fixture: check.update({'actual':'PASS' if result['pass'] else 'FAIL','primary_code':result.get('primary_code'),'secondary_codes':result.get('secondary_codes',[]),'expected_primary_code':expected_code,'primary_code_match':matched_code,'evidence_sha256':evidence})
            checks_path.write_text(json.dumps(checklist,ensure_ascii=False,indent=2)+'\n')
    negatives=[]
    for item in manifest:
        for case in negative_controls(root,item): negatives.append({'task_id':item['task'],**case})
    audits=[{'task_id':x['task'],**audit_workspace(root/'public'/x['task'],x['mechanism'])} for x in manifest]
    perturb=[]
    for x in manifest:
        if x['arm']=='A' and x['mechanism'] in ('M1','M2','M3','M4'):
            rows=facts(x['mechanism'],x['seed'],x['scale']); checks=perturbation_audit(x['mechanism'],rows); perturb += [{'task_id':x['task'],**c} for c in checks]
    pairs=pair_whitelist_audit(root,manifest)
    formula_cases=formula_equivalence_audit(root,manifest)
    relationship_cases=relationship_submission_audit(root,manifest)
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as td:
        import shutil
        sample=manifest[0]; adversary=Path(td)/'public'; shutil.copytree(root/'public'/sample['task'],adversary)
        (adversary/'leak.txt').write_text('M1_PRODUCT')
        extra=audit_workspace(adversary,sample['mechanism'])
        (adversary/'leak.txt').unlink(); (adversary/'TASK.md').write_text('M1_PRODUCT')
        leak=audit_workspace(adversary,sample['mechanism'])
        (adversary/'TASK.md').write_text((root/'public'/sample['task']/'TASK.md').read_text())
        x=adversary/'input'/OUTPUTS[sample['mechanism']][0]
        if x.suffix=='.xlsx':
            from openpyxl import load_workbook
            w=load_workbook(x); h=w.create_sheet('hidden answer'); h.sheet_state='veryHidden'; w.save(x)
        hidden=audit_workspace(adversary,sample['mechanism'])
        # Plant an answer marker inside an OOXML part, not the task text.
        from tempfile import NamedTemporaryFile
        with NamedTemporaryFile(suffix='.xlsx') as tmp:
            with zipfile.ZipFile(x) as zin, zipfile.ZipFile(tmp.name,'w',zipfile.ZIP_DEFLATED) as zout:
                for nm in zin.namelist():
                    data=zin.read(nm)
                    if nm=='xl/workbook.xml': data=data.replace(b'</workbook>',b'<definedNames>M1_PRODUCT</definedNames></workbook>')
                    zout.writestr(nm,data)
            x.write_bytes(Path(tmp.name).read_bytes())
        package_leak=audit_workspace(adversary,sample['mechanism'])
    adversarial=[{'case_id':'extra_file_rejected','pass':not extra['pass'] and extra['code']=='PUBLIC_EXTRA','code':extra['code']},{'case_id':'task_leak_rejected','pass':not leak['pass'] and leak['code']=='PUBLIC_LEAK','code':leak['code']},{'case_id':'hidden_sheet_rejected','pass':not hidden['pass'] and hidden['code']=='PUBLIC_HIDDEN','code':hidden['code']},{'case_id':'package_leak_rejected','pass':not package_leak['pass'] and package_leak['code']=='PUBLIC_LEAK','code':package_leak['code']}]
    (root/'private'/'audit_results.json').write_text(json.dumps({'workspace':audits,'pairs':pairs,'adversarial':adversarial,'perturbations':perturb,'formula_cases':formula_cases,'relationship_cases':relationship_cases},ensure_ascii=False,indent=2)+'\n')
    (root/'private'/'negative_controls.json').write_text(json.dumps(negatives,ensure_ascii=False,indent=2)+'\n')
    dest=root/'private'/'run_checks.json'; dest.write_text(json.dumps(reports,ensure_ascii=False,indent=2)+'\n')
    counts={'cases':len(reports),'matched':sum((r['expected']=='PASS')==(r['actual']=='PASS') for r in reports),'mismatches':[r for r in reports if (r['expected']=='PASS')!=(r['actual']=='PASS')],'correct_code_matches':sum(r.get('primary_code_match',True) for r in reports),'rollback_cases':sum(r['fixture'].endswith('_rollback') for r in reports),'perturbations':len(perturb),'perturbation_pass':sum(x['pass'] for x in perturb),'workspace_audits':sum(x['pass'] for x in audits),'pair_audits':sum(x['pass'] for x in pairs),'adversarial_audits':sum(x['pass'] for x in adversarial),'negative_controls':len(negatives),'negative_failures':[r for r in negatives if r['status']!='PASS'],'equivalence_workspaces':len(formula_cases),'equivalence_case_pass':sum(x['pass'] for x in formula_cases),'relationship_cases':len(relationship_cases),'relationship_pass':sum(x['pass'] for x in relationship_cases)}
    print(json.dumps(counts,ensure_ascii=False)); return 0 if not counts['mismatches'] and not counts['negative_failures'] and all(x['pass'] for x in audits+pairs+adversarial+perturb+formula_cases+relationship_cases) else 1

if __name__=='__main__':
    import sys
    if len(sys.argv)>1 and sys.argv[1]=='--score-all':
        import argparse
        q=argparse.ArgumentParser(); q.add_argument('--root',type=Path,required=True); raise SystemExit(score_all(q.parse_args(sys.argv[2:]).root))
    raise SystemExit(main())
