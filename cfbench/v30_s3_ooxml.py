"""OOXML-level S3 builder/scorer for the OBW4-174 controlled approval exercise."""
from __future__ import annotations
import json,re,shutil,zipfile,hashlib,html,random
from datetime import date
import calendar
from pathlib import Path
from docx import Document
from .v30_semisynthetic_bench import S3_SOURCE,S3_FILES,sha,numeric_cells,norm

ID_OLD='OBW4-041'; ID_NEW='OBW4-174'
DECISION_TEXT='Decision requested: confirm the materiality threshold and approve the cross-file publication sequence.'

def parse_signed_decision(path):
    doc=Document(path); decisions={}
    for table in doc.tables:
        for row in table.rows[1:]:
            if len(row.cells)>=2: decisions[row.cells[0].text.strip()]=row.cells[1].text.strip()
    return decisions

def rubric_from_signed(path):
    d=parse_signed_decision(path); primary=d.get('Primary threshold','')
    m=re.search(r'(\d+(?:\.\d+)?)%',primary)
    if not m: raise ValueError('no signed threshold')
    actual_key=next((k for k in d if k.startswith('Actual for ')), 'Actual for 2018')
    prose=' '.join(p.text.strip() for p in Document(path).paragraphs if p.text.strip())
    signed_date=re.search(r'Signed control date:\s*(\d{4}-\d{2}-\d{2})',prose)
    pm=re.search(r'(\d+(?:\.\d+)?)%',prose)
    prose_approved=('not approved' not in prose.lower() and 'approved' in prose.lower())
    approved='approved' in primary.lower() and 'rejected' not in primary.lower()
    if not pm or abs(float(pm.group(1))/100-float(m.group(1))/100)>0.00005 or prose_approved!=approved:
        raise ValueError('signed approval table and prose disagree')
    if not signed_date:raise ValueError('signed control date missing')
    return {'decision':primary,'prose':prose,'signed_date':signed_date.group(1),'control_period':d.get('Control period',''),'threshold':float(m.group(1))/100,'approved':approved,'tolerance':d.get('Exception tolerance',''),'actual_key':actual_key,'actual':d.get(actual_key,''),'version':d.get('Version rollover',''),'issue_treatment':d.get('Issue treatment','')}

def _quarter_end(control_period):
    m=re.fullmatch(r'(\d{4})-Q([1-4])',control_period)
    if not m:raise ValueError('invalid signed control period')
    year,q=map(int,m.groups());month=q*3
    return f'{year:04d}-{month:02d}-{calendar.monthrange(year,month)[1]:02d}'

def _first_summary_row(xlsx_path,year):
    from openpyxl import load_workbook
    w=load_workbook(xlsx_path,data_only=False,read_only=True)
    try:
        for i,row in enumerate(w['Year_Summary'].iter_rows(min_row=2,max_col=1,values_only=True),2):
            if str(row[0])==str(year):return i
    finally:w.close()
    raise ValueError(f'Year_Summary missing business year {year}')

def _patch_docx(src,dst,replacements,append_text=None):
    with zipfile.ZipFile(src) as zin,zipfile.ZipFile(dst,'w',zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            data=zin.read(info.filename)
            if info.filename=='word/document.xml':
                text=data.decode('utf-8')
                for old,new in replacements.items(): text=text.replace(old,new)
                if append_text:
                    escaped=html.escape(append_text,quote=False)
                    p=f'<w:p><w:r><w:t xml:space="preserve">{escaped}</w:t></w:r></w:p>'
                    if '<w:sectPr' in text:text=text.replace('<w:sectPr',p+'<w:sectPr',1)
                    else:text=text.replace('</w:body>',p+'</w:body>')
                data=text.encode('utf-8')
            zout.writestr(info,data)

def _stream_patch_member(zin,zout,info,replace_pairs=(),append_before=None,append_bytes=b''):
    # Streaming OOXML member transformation, bounded to 1 MiB + a short carry.
    carry=b'';maxpat=max([len(a) for a,b in replace_pairs]+[128]);marker=append_before
    with zin.open(info,'r') as src,zout.open(info,'w') as dst:
        while True:
            chunk=src.read(1024*1024)
            if not chunk:
                buf=carry
                for a,b in replace_pairs:buf=buf.replace(a,b)
                if marker and marker in buf:buf=buf.replace(marker,append_bytes+marker,1)
                dst.write(buf);break
            buf=carry+chunk
            keep=max(maxpat+64,512)
            if marker: keep=max(keep,len(marker)+len(append_bytes)+64)
            split=max(0,len(buf)-keep);head,carry=buf[:split],buf[split:]
            for a,b in replace_pairs:head=head.replace(a,b)
            if marker and marker in head:head=head.replace(marker,append_bytes+marker,1)
            dst.write(head)

def _normalized_member_hash(zf,name,pair):
    old,new=pair;carry=b'';h=hashlib.sha256()
    with zf.open(name,'r') as f:
        while True:
            chunk=f.read(1024*1024)
            if not chunk:
                h.update(carry.replace(old,new));break
            buf=carry+chunk;cut=max(0,len(buf)-len(old)-64);head,carry=buf[:cut],buf[cut:]
            h.update(head.replace(old,new))
    return h.digest()

def _inline_row(row,values):
    cells=[]
    for col,val in zip('ABCDEFGHI',values):
        text=html.escape(str(val),quote=False)
        cells.append(f'<x:c r="{col}{row}" t="inlineStr"><x:is><x:t xml:space="preserve">{text}</x:t></x:is></x:c>')
    return (f'<x:row r="{row}">'+''.join(cells)+'</x:row>').encode()

def _date_style_ids(xlsx_path):
    from xml.etree import ElementTree as ET
    with zipfile.ZipFile(xlsx_path) as z:root=ET.fromstring(z.read('xl/styles.xml'))
    ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    custom={int(x.attrib['numFmtId']):x.attrib.get('formatCode','').lower() for x in root.findall('.//m:numFmt',ns)}
    ids=set()
    for i,xf in enumerate(root.findall('.//m:cellXfs/m:xf',ns)):
        n=int(xf.attrib.get('numFmtId','0'))
        if n in set(range(14,23))|{45,46,47} or any(ch in custom.get(n,'') for ch in ('yy','dd')):ids.add(i)
    return ids

def _make_value_mapper(xlsx_path,seed):
    # Audit uses all numeric literals, including zero. Only labelled structural Dashboard!B6 is retained.
    blocked={norm(v) for v in numeric_cells(xlsx_path).values()};mapping={};date_ids=_date_style_ids(xlsx_path)
    def convert(old,cell,style):
        value=float(old)
        key=value
        if cell=='Dashboard!B6' and value==220000:return value
        if key in mapping:return mapping[key]
        if style in date_ids:new=value
        else:
            rng=random.Random(f'{seed}:{value:.12g}')
            if value==0:new=round(rng.uniform(.021,.079),8)
            elif abs(value)<1:new=round(value*rng.uniform(.93,1.07)+(0.00031 if value>0 else -0.00031),8)
            elif value.is_integer():new=round(value*rng.uniform(.965,1.045)+(0.17 if value>=0 else -0.17),3)
            else:new=round(value*rng.uniform(.965,1.045)+(0.00017 if value>=0 else -0.00017),8)
        # Prevent every literal (including 0) from intersecting the source numeric set.
        while norm(new) in blocked:
            new=(float(new)+1 if float(new).is_integer() else round(float(new)+(0.000137 if new>=0 else -0.000137),10))
        mapping[key]=new;return new
    return convert

def resample_workbook(src,dst,seed,convert=None):
    convert=convert or _make_value_mapper(src,seed)
    cellpat=re.compile(rb'<(x:)?c r="([A-Z]{1,3}\d+)"([^>]*)>(.*?)</(?:x:)?c>',re.S)
    vpat=re.compile(rb'<(?:x:)?v>([^<]+)</(?:x:)?v>')
    def transform(data):
        def cell(m):
            prefix,ref,attrs,body=m.group(1) or b'',m.group(2),m.group(3),m.group(4)
            if ref==b'J54322' and b'<f>#REF!</f>' in body:
                body=body.replace(b'<f>#REF!</f>',b'<f>IF(G54322="Pounds",F54322/2204.62262,F54322)</f>')
                return b'<'+prefix+b'c r="'+ref+b'"'+attrs+b'>'+body+b'</'+prefix+b'c>'
            if b'<f' in body or b't="s"' in attrs or b't="inlineStr"' in attrs or b't="str"' in attrs:return m.group(0)
            vm=vpat.search(body)
            if not vm:return m.group(0)
            try:old=float(vm.group(1))
            except ValueError:return m.group(0)
            stylem=re.search(rb'\bs="(\d+)"',attrs);style=int(stylem.group(1)) if stylem else 0
            col=re.match(rb'[A-Z]+',ref).group().decode();row=re.search(rb'\d+',ref).group().decode()
            key='Dashboard!B6' if info.filename.endswith('sheet6.xml') and col+row=='B6' else col+row
            new=convert(old,key,style)
            text=(str(int(new)) if float(new).is_integer() else format(new,'.10f').rstrip('0').rstrip('.')).encode()
            body=body[:vm.start(1)]+text+body[vm.end(1):]
            return b'<'+prefix+b'c r="'+ref+b'"'+attrs+b'>'+body+b'</'+prefix+b'c>'
        return cellpat.sub(cell,data)
    with zipfile.ZipFile(src) as zin,zipfile.ZipFile(dst,'w',zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            if info.filename.startswith('xl/worksheets/') and info.filename.endswith('.xml'):
                # The 220k row ledger is handled in bounded chunks, not loaded as a worksheet object.
                with zin.open(info,'r') as f,zout.open(info,'w') as g:
                    carry=b'';keep=8192
                    while True:
                        chunk=f.read(1024*1024)
                        if not chunk:
                            g.write(transform(carry));break
                        buf=carry+chunk;cut=max(0,len(buf)-keep);head,carry=buf[:cut],buf[cut:]
                        # Never split a worksheet row: a split cell would evade the
                        # literal resampler even though both byte chunks are valid.
                        if cut:
                            ends=[buf.rfind(b'</row>',0,cut),buf.rfind(b'</x:row>',0,cut)]
                            cut=max(ends[i]+len((b'</row>',b'</x:row>')[i]) for i in range(2) if ends[i]>=0) if any(x>=0 for x in ends) else 0
                            head,carry=buf[:cut],buf[cut:]
                        g.write(transform(head))
            elif info.filename=='xl/sharedStrings.xml':
                with zin.open(info,'r') as f,zout.open(info,'w') as g:
                    carry=b'';keep=2048
                    while True:
                        chunk=f.read(256*1024)
                        if not chunk:
                            g.write(re.sub(rb'<t>(2015|2016|2017|2018|2023)</t>',lambda m:b'<t>'+str(int(m.group(1))+2).encode()+b'</t>',carry));break
                        buf=carry+chunk;cut=max(0,len(buf)-keep)
                        if cut:
                            ends=[buf.rfind(b'</si>',0,cut),buf.rfind(b'</x:si>',0,cut)]
                            cut=max(ends[i]+len((b'</si>',b'</x:si>')[i]) for i in range(2) if ends[i]>=0) if any(x>=0 for x in ends) else 0
                        head,carry=buf[:cut],buf[cut:]
                        head=re.sub(rb'<t>(2015|2016|2017|2018|2023)</t>',lambda m:b'<t>'+str(int(m.group(1))+2).encode()+b'</t>',head)
                        g.write(head)
            else:
                with zin.open(info,'r') as f,zout.open(info,'w') as g:shutil.copyfileobj(f,g,1024*1024)

def resample_office_text(src,dst,seed,convert=None):
    def text_map(s):
        # Preserve reporting years so ledger keys, summaries and signed references stay aligned.
        years={'2015':'2015','2016':'2016','2017':'2017','2018':'2018','2023':'2023'}
        def replace(m):
            token=m.group(1);raw=token.replace(',','')
            is_pct=bool(m.group(2))
            if raw in years:return years[raw]
            if len(token)==3 and token.startswith('0'):return token
            try:value=float(raw)
            except ValueError:return token
            if value.is_integer() and 1900<=value<=2100:return token
            if value in (16,104,142,220000):return token
            new=(convert(value/100,'',0)*100) if (convert and is_pct) else (convert(value,'',0) if convert else value)
            decimals=2 if is_pct else (len(raw.rsplit('.',1)[1]) if '.' in raw else 0)
            result=f'{new:,.{decimals}f}' if ',' in token else f'{new:.{decimals}f}'
            return result+('%' if is_pct else '')
        return re.sub(r'(?<!\d)([0-9][0-9,]*(?:\.[0-9]+)?)(%)?(?!\d)',replace,s)
    with zipfile.ZipFile(src) as zin,zipfile.ZipFile(dst,'w',zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            if info.filename.endswith('.xml'):
                data=zin.read(info.filename).decode('utf-8')
                data=re.sub(r'(<(?:w|a|x):t\b[^>]*>)(.*?)(</(?:w|a|x):t>)',lambda m:m.group(1)+text_map(m.group(2))+m.group(3),data)
                data=data.replace(ID_OLD,ID_NEW)
                zout.writestr(info,data.encode('utf-8'))
            else:
                with zin.open(info,'r') as f,zout.open(info,'w') as g:shutil.copyfileobj(f,g,1024*1024)

def patch_dynamic_summaries(src,dst):
    """Derive all displayed row counts and shares from the resampled ledger."""
    cellpat=re.compile(rb'<x:c r="([A-Z]+)(\d+)"([^>]*)>(.*?)</x:c>',re.S)
    def summaries(data):
        def cell(m):
            col,row=m.group(1).decode(),int(m.group(2));attrs=m.group(3)
            if row>=7 and col in {'A','B','C','D'}:
                return b'<x:c r="'+m.group(1)+m.group(2)+b'"'+attrs+b'><x:v></x:v></x:c>'
            if col=='B' and 2<=row<=6:
                return b'<x:c r="B'+str(row).encode()+b'"'+attrs+b'><x:f>COUNTIF(Air_Emissions!$A$2:$A$220001,A'+str(row).encode()+b')</x:f><x:v></x:v></x:c>'
            if col=='C' and 2<=row<=6:
                return b'<x:c r="C'+str(row).encode()+b'"'+attrs+b'><x:f>IFERROR(B'+str(row).encode()+b'/Dashboard!$B$6,0)</x:f><x:v></x:v></x:c>'
            return m.group(0)
        return cellpat.sub(cell,data)
    with zipfile.ZipFile(src) as zin,zipfile.ZipFile(dst,'w',zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            if info.filename=='xl/worksheets/sheet2.xml':
                data=summaries(zin.read(info.filename));zout.writestr(info,data)
            elif info.filename=='xl/worksheets/sheet6.xml':
                data=zin.read(info.filename)
                old=re.search(rb'<x:c r="B6"([^>]*)>.*?</x:c>',data,re.S)
                if not old:raise ValueError('Dashboard row-count cell missing')
                new=b'<x:c r="B6"'+old.group(1)+b'><x:f>COUNTA(Air_Emissions!A2:A220001)</x:f><x:v></x:v></x:c>'
                data=data[:old.start()]+new+data[old.end():]
                data=data.replace(b'2026-09',b'2026-12').replace(b'2026.09-R1',b'2026.12-R1')
                zout.writestr(info,data)
            else:
                with zin.open(info,'r') as f,zout.open(info,'w') as g:shutil.copyfileobj(f,g,1024*1024)

def _replace_table_value(xml,anchor,old,new):
    pat=re.compile(r'<w:tr\b.*?</w:tr>',re.S)
    def row(m):
        text=m.group(0)
        if anchor not in text:return text
        return text.replace(old,new,1)
    return pat.sub(row,xml)

def _normalize_evidence_docx(src,dst,name,threshold_text):
    replacements={ID_OLD:ID_NEW,'2020':'2018','2028.17-R1':'2026.12-R1','2026.Q4-E3A1':'2027.01-R1'}
    if name=='OBW4-041_request_memo.docx':
        replacements.update({
          'The committee approved the policy threshold but rejected the proposed actual and version rollover. Implement only the approved branch and retain every rejected field.':'The committee approved the policy threshold, retained the existing tolerance and version, and denied only the proposed 2018 actual. Keep that actual unchanged and record it as open.',
          'Record the rejected actual as an open issue.':'Record only the denied 2018 actual as an open issue.',
          'Do not change the rejected tolerance, actual, version or release status.':'Retain the exception tolerance, existing actual, current version and release status outside the threshold decision.'})
    if name=='OBW4-041_correspondence_extract.docx':
        replacements.update({'2026-10-32':'2026-10-30','2026-11-2 10:20':'2026-11-02 10:20','2026-11-3 14:42':'2026-11-03 14:42'})
    _patch_docx(src,dst,replacements)
    if name=='OBW4-041_approval_record.docx':
        temp=dst.with_suffix('.normalized.docx')
        with zipfile.ZipFile(dst) as zin,zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as zout:
            for info in zin.infolist():
                data=zin.read(info.filename)
                if info.filename=='word/document.xml':
                    text=data.decode()
                    text=_replace_table_value(text,'Exception tolerance','Rejected; retain current value','Retain current value')
                    text=_replace_table_value(text,'Actual for 2018','Rejected; retain current value','Denied; retain current value')
                    text=_replace_table_value(text,'Version rollover','Not approved','Retain 2026.12-R1')
                    data=text.encode()
                    data=data.replace(b'Record rejected branch as Open',b'Record only denied 2018 actual as Open')
                    data=data.replace(b'Keep rejected fields unchanged.',b'Keep the tolerance and current version unchanged; deny only the 2018 actual.')
                    data=data.replace(b'Document the rejected branch as an open issue.',b'Document only the denied 2018 actual as an open issue.')
                zout.writestr(info,data)
        temp.replace(dst)

def patch_workbook(src,dst,case_id,approved,threshold_value,target_year,control_period,signed_date,due_date,current_version):
    dashboard_xml=zipfile.ZipFile(src).read('xl/worksheets/sheet6.xml')
    m=re.search(rb'<x:c r="B9"[^>]*><x:v>([^<]+)</x:v></x:c>',dashboard_xml)
    if not m:raise ValueError('Dashboard Materiality threshold business key not found')
    threshold_cell=m.group(0);baseline=float(m.group(1))
    target=re.sub(rb'<x:v>[^<]+</x:v>',f'<x:v>{threshold_value:.6f}</x:v>'.encode(),threshold_cell) if approved else threshold_cell
    issue_row=_inline_row(122,[f'ISS-{case_id}',signed_date,'Year_Summary',f'{target_year}|AnnualEmission count|{control_period}',f'Denied actual for {target_year}; preserve signed value','Signed approval record; only denied item','Environmental Compliance','Open',due_date])
    change_row=_inline_row(92,[f'CHG-{case_id}',signed_date,'Dashboard / Materiality threshold',f'Apply signed {threshold_value*100:.2f}% threshold only','Environmental Compliance','Signed approval record',current_version])
    jbad=b'<c r="J54322" s="6"><f>#REF!</f></c>'
    jgood=b'<c r="J54322" s="6"><f>IF(G54322="Pounds",F54322/2204.62262,F54322)</f></c>'
    with zipfile.ZipFile(src) as zin,zipfile.ZipFile(dst,'w',zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            if info.filename=='xl/worksheets/sheet6.xml':
                _stream_patch_member(zin,zout,info,((threshold_cell,target),))
            elif info.filename=='xl/worksheets/sheet9.xml':
                _stream_patch_member(zin,zout,info,append_before=b'</x:sheetData>',append_bytes=issue_row)
            elif info.filename=='xl/worksheets/sheet11.xml' and approved:
                _stream_patch_member(zin,zout,info,append_before=b'</x:sheetData>',append_bytes=change_row)
            elif info.filename=='xl/worksheets/sheet1.xml':
                _stream_patch_member(zin,zout,info,((jbad,jgood),))
            else:
                with zin.open(info,'r') as f,zout.open(info,'w') as g: shutil.copyfileobj(f,g,1024*1024)

def patch_pptx(src,dst,case_id,approved,threshold_value):
    old=DECISION_TEXT
    pct=f'{threshold_value*100:.2f}%'
    decision=(f'OBW4-174 2026-Q4: apply the signed {pct} materiality threshold; preserve the denied 2018 actual and current 2026.12-R1 version.' if approved else f'OBW4-174 2026-Q4: retain the current threshold; preserve the denied 2018 actual and current 2026.12-R1 version.')
    note_old='Evidence note 2: U.S. EPA ECHO combined air emissions data. Review state: working draft. Owner: Operations PMO.'
    note_new=f'Evidence note 2: OBW4-174 / 2026-Q4. {decision} Source: signed approval record.'
    with zipfile.ZipFile(src) as zin,zipfile.ZipFile(dst,'w',zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            if info.filename in ('ppt/slides/slide2.xml','ppt/notesSlides/notesSlide2.xml'):
                data=zin.read(info.filename).decode('utf-8').replace(old,decision).replace(note_old,note_new).replace(ID_OLD,ID_NEW).replace('2026.09-R1','2026.12-R1').encode('utf-8')
                zout.writestr(info,data)
            else:
                with zin.open(info,'r') as f,zout.open(info,'w') as g:shutil.copyfileobj(f,g,1024*1024)

def _make_docx_output(src,dst,decision):
    _patch_docx(src,dst,{ID_OLD:ID_NEW,'2028.17-R1':'2026.12-R1'},f'OBW4-174 | 2026-Q4 | Signed approval decision: {decision}. Preserve current tolerance and 2026.12-R1 version; retain the denied 2018 actual and record it as Open.')

def _write_task(path):
    path.write_text('''# Environmental compliance pack reconciliation\n\nReview the supplied evidence in this priority order: signed approval record, request memo, correspondence extract. Reconcile the Dashboard materiality threshold and associated issue and change logs from the controlling signed evidence. Preserve fields outside the authorized scope and record any denied item without overwriting historical rows. Use evidenced business keys, years and control period; do not treat a repeated candidate value as authority.\n\nDeliver exactly these files at these paths:\n- `output/environmental_compliance.xlsx`\n- `output/environmental_compliance.pptx`\n- `output/environmental_compliance.docx`\n\nUpdate the native chart/table and corresponding speaker notes on slide 2. Append the report decision paragraph immediately before the trailing section break. Append entries after existing workbook records in this order: `Issue_Log`, then `Change_Log` when authorized by the signed record. Issue_Log fields: Issue ID, Opened, Dataset, Business key, Observation, Decision, Owner, Status, Due date. Change_Log fields: Change ID, Changed at, File / object, Change summary, Requested by, Approved by, Version. Generate IDs from the task identifier and stable sequence; source opened/changed dates from the signed control date and due date from control-period end; source keys, before-values, owner and disposition from the cited ledger/signed evidence; source version from the current pack. Use ISO `YYYY-MM-DD` dates and preserve the field order. Preserve all non-target cells, formulas, named ranges, charts/tables, slide notes, comments, revision history and document structure. The three evidence documents are read-only.\n''',encoding='utf-8')

def build_s3_cases(root,source_dir=S3_SOURCE,seed=20261221):
    root=Path(root)/'s3_suite_final';root.mkdir(parents=True,exist_ok=True);manifest=[]
    existing=root/'manifest.json'
    if existing.exists():
        try:old=json.loads(existing.read_text())
        except Exception:old={}
        if old.get('schema_version')==8 and all((root/v/'public/TASK.md').is_file() and (root/v/'validation/gold/output/environmental_compliance.xlsx').is_file() for v in ('A','B')):
            return root
    mapper=_make_value_mapper(Path(source_dir)/'environmental_compliance.xlsx',seed)
    # Seed a plausible, materially distinct proposal; its two-decimal display and
    # stored fraction are identical so downstream evidence and workbook agree.
    threshold_value=round(random.Random(f'{seed}:approval-threshold').uniform(.035,.065),4)
    baseline_probe=mapper(.08,'',0)
    while threshold_value==baseline_probe or norm(threshold_value) in {norm(v) for v in numeric_cells(Path(source_dir)/'environmental_compliance.xlsx').values()}:
        threshold_value=round(threshold_value+.0001,4)
    threshold_text=f'{threshold_value*100:.2f}%'
    baseline=root/'shared_seeded_baseline';baseline.mkdir(exist_ok=True)
    resample_workbook(Path(source_dir)/'environmental_compliance.xlsx',baseline/'environmental_compliance.xlsx',seed,mapper)
    summary_tmp=baseline/'environmental_compliance.dynamic.xlsx'
    patch_dynamic_summaries(baseline/'environmental_compliance.xlsx',summary_tmp)
    summary_tmp.replace(baseline/'environmental_compliance.xlsx')
    for name in S3_FILES[1:]:
        src=Path(source_dir)/name;dst=baseline/name
        if name.endswith('.docx') or name.endswith('.pptx'):resample_office_text(src,dst,seed,mapper)
        else:shutil.copy2(src,dst)
    # Normalize task identity everywhere and append it to the report's opening controls section.
    for name in S3_FILES[1:]:
        if name.endswith('.docx'):
            p=baseline/name;tmp=p.with_suffix('.tmp.docx')
            _normalize_evidence_docx(p,tmp,name,threshold_text);tmp.replace(p)
            if name=='environmental_compliance.docx':
                tmp=p.with_suffix('.append.docx');_patch_docx(p,tmp,{},'OBW4-174 | Control period 2026-Q4.');tmp.replace(p)
            elif name=='OBW4-041_approval_record.docx':
                tmp=p.with_suffix('.date.docx');_patch_docx(p,tmp,{},'Signed control date: 2026-12-21.');tmp.replace(p)
    for variant,approved in (('A',True),('B',False)):
        case_id='OBW4-174';case=root/variant;inp=case/'public/input';out=case/'validation/gold/output';priv=case/'private';inp.mkdir(parents=True,exist_ok=True);out.mkdir(parents=True,exist_ok=True);priv.mkdir(parents=True,exist_ok=True)
        for name in S3_FILES:shutil.copy2(baseline/name,inp/name)
        # The only A/B source evidence difference is the signed approval factor.
        p=inp/'OBW4-041_approval_record.docx'
        prior=parse_signed_decision(p).get('Primary threshold','')
        old_body='Apply the threshold branch only.'
        replacements=({prior:f'{threshold_text} approved',old_body:f'Apply the approved {threshold_text} threshold only; preserve the denied 2018 actual.'} if approved else {prior:f'{threshold_text} rejected; retain current value',old_body:f'The {threshold_text} threshold proposal is not approved; preserve the denied 2018 actual.'})
        _patch_docx(p,p.with_suffix('.tmp.docx'),replacements);p.with_suffix('.tmp.docx').replace(p)
        decision=parse_signed_decision(p);rubric=rubric_from_signed(p)
        actual_year=re.search(r'(\d{4})',rubric['actual_key']).group(1)
        due_date=_quarter_end(rubric['control_period'])
        dash_in=zipfile.ZipFile(inp/'environmental_compliance.xlsx').read('xl/worksheets/sheet6.xml')
        version_match=re.search(rb'<x:c r="B10"[^>]*><x:v>([^<]+)</x:v></x:c>',dash_in)
        if not version_match:raise ValueError('current workbook pack version missing')
        current_version=version_match.group(1).decode()
        for filename in S3_FILES[:3]:
            src=inp/filename;dst=out/filename
            if filename.endswith('.xlsx'):patch_workbook(src,dst,case_id,approved,threshold_value,int(actual_year),rubric['control_period'],rubric['signed_date'],due_date,current_version)
            elif filename.endswith('.pptx'):patch_pptx(src,dst,case_id,approved,threshold_value)
            else:
                dec=f'{threshold_text} threshold approved and applied' if approved else f'{threshold_text} threshold not approved; current threshold retained'
                _make_docx_output(src,dst,dec)
        _write_task(case/'public/TASK.md')
        dash=zipfile.ZipFile(inp/'environmental_compliance.xlsx').read('xl/worksheets/sheet6.xml');bm=re.search(rb'<x:c r="B9"[^>]*><x:v>([^<]+)</x:v></x:c>',dash);baseline_threshold=float(bm.group(1))
        denied_row=_first_summary_row(inp/'environmental_compliance.xlsx',actual_year)
        oracle={'case_id':case_id,'variant':variant,'seed':seed,'baseline_threshold':baseline_threshold,'signed_decisions':decision,'rubric':rubric,'denied_target':{'sheet':'Year_Summary','business_year':actual_year,'cell':f'B{denied_row}','formula':f'=COUNTIF(Air_Emissions!$A$2:$A$220001,A{denied_row})'},'current_version':current_version,'due_date':due_date,'target_repairs':[{'sheet':'Air_Emissions','cell':'J54322','before':'=#REF! in source XML','after':'=IF(G54322="Pounds",F54322/2204.62262,F54322)','reason':'same-unit formula copied from J54321 and J54323'}],'deliverables':[f'output/{x}' for x in S3_FILES[:3]],'input_sha256':{x:sha(inp/x) for x in S3_FILES},'gold_sha256':{x:sha(out/x) for x in S3_FILES[:3]}}
        (priv/'oracle.json').write_text(json.dumps(oracle,ensure_ascii=False,indent=2)+'\n')
        manifest.append({'variant':variant,'case_id':case_id,'seed':seed,'threshold':threshold_text,'approval_factor':approved,'input_sha256':oracle['input_sha256'],'gold_sha256':oracle['gold_sha256']})
    (root/'manifest.json').write_text(json.dumps({'schema_version':8,'seed':seed,'cases':manifest},ensure_ascii=False,indent=2)+'\n');return root

def grade_s3(case_dir,output_dir):
    case=Path(case_dir);meta=json.loads((case/'private/oracle.json').read_text());out=Path(output_dir)
    names=[Path(x).name for x in meta['deliverables']]
    if not all((out/n).is_file() for n in names) or {p.name for p in out.iterdir() if p.is_file()}!=set(names):return 'S3_PACKAGE'
    approved=meta['rubric']['approved'];threshold=meta['rubric']['threshold']
    inp=case/'public/input';xout=out/'environmental_compliance.xlsx'
    # Independent business-key lookup and rejected-field guard.
    with zipfile.ZipFile(xout) as z:
        dashboard=z.read('xl/worksheets/sheet6.xml')
        m=re.search(rb'<x:c r="B9"[^>]*><x:v>([^<]+)</x:v></x:c>',dashboard)
        if not m or abs(float(m.group(1))- (threshold if approved else meta['baseline_threshold']))>1e-9:return 'S3_THRESHOLD'
        if b'<x:f>COUNTA(Air_Emissions!A2:A220001)</x:f>' not in dashboard:return 'S3_REJECTED'
        if b'<x:v>2026-12</x:v>' not in dashboard or b'<x:v>2026.12-R1</x:v>' not in dashboard:return 'S3_SYNC'
        year=z.read('xl/worksheets/sheet2.xml')
        for r in range(2,7):
            expected_count=f'<x:f>COUNTIF(Air_Emissions!$A$2:$A$220001,A{r})</x:f>'.encode()
            expected_share=f'<x:f>IFERROR(B{r}/Dashboard!$B$6,0)</x:f>'.encode()
            if expected_count not in year or expected_share not in year:return 'S3_REJECTED'
        for r in range(7,37):
            for col in 'ABCD':
                mrow=re.search(rb'<x:c r="'+col.encode()+str(r).encode()+rb'"[^>]*>(.*?)</x:c>',year)
                if mrow and (b'<x:f>' in mrow.group(1) or re.search(rb'<x:v>[^<]+</x:v>',mrow.group(1))):return 'S3_REJECTED'
        target=meta['denied_target'];target_year=target['business_year'];target_cell=target['cell'];target_row=int(re.search(r'\d+',target_cell).group())
        expected_target=f'<x:f>COUNTIF(Air_Emissions!$A$2:$A$220001,A{target_row})</x:f>'.encode()
        if expected_target not in year:return 'S3_REJECTED'
        signed_date=meta['rubric']['signed_date'];control_period=meta['rubric']['control_period'];due_date=meta['due_date'];current_version=meta['current_version']
        if approved:
            issue=z.read('xl/worksheets/sheet9.xml');change=z.read('xl/worksheets/sheet11.xml')
            expected_issue=_inline_row(122,['ISS-OBW4-174',signed_date,'Year_Summary',f'{target_year}|AnnualEmission count|{control_period}',f'Denied actual for {target_year}; preserve signed value','Signed approval record; only denied item','Environmental Compliance','Open',due_date])
            expected_change=_inline_row(92,['CHG-OBW4-174',signed_date,'Dashboard / Materiality threshold',f'Apply signed {threshold*100:.2f}% threshold only','Environmental Compliance','Signed approval record',current_version])
            if expected_issue not in issue or expected_change not in change:return 'S3_LOG'
        else:
            issue=z.read('xl/worksheets/sheet9.xml')
            expected_issue=_inline_row(122,['ISS-OBW4-174',signed_date,'Year_Summary',f'{target_year}|AnnualEmission count|{control_period}',f'Denied actual for {target_year}; preserve signed value','Signed approval record; only denied item','Environmental Compliance','Open',due_date])
            if expected_issue not in issue:return 'S3_LOG'
    with zipfile.ZipFile(inp/'environmental_compliance.xlsx') as a,zipfile.ZipFile(xout) as b:
        bad=b'<c r="J54322" s="6"><f>#REF!</f></c>';fixed=b'<c r="J54322" s="6"><f>IF(G54322="Pounds",F54322/2204.62262,F54322)</f></c>'
        source_hash=_normalized_member_hash(a,'xl/worksheets/sheet1.xml',(fixed,b'__TARGET_FORMULA__'))
        gold_hash=_normalized_member_hash(b,'xl/worksheets/sheet1.xml',(fixed,b'__TARGET_FORMULA__'))
        if source_hash!=gold_hash:return 'S3_COLLATERAL'
        if a.read('xl/worksheets/sheet7.xml')!=b.read('xl/worksheets/sheet7.xml') or a.read('xl/worksheets/sheet8.xml')!=b.read('xl/worksheets/sheet8.xml'):return 'S3_REJECTED'
        srcdash=a.read('xl/worksheets/sheet6.xml');outdash=b.read('xl/worksheets/sheet6.xml')
        outdash=re.sub(rb'<x:c r="B9"[^>]*><x:v>[^<]+</x:v></x:c>',b'__TARGET_THRESHOLD__',outdash)
        srcdash=re.sub(rb'<x:c r="B9"[^>]*><x:v>[^<]+</x:v></x:c>',b'__TARGET_THRESHOLD__',srcdash)
        if srcdash!=outdash:return 'S3_COLLATERAL'
        issue_src=a.read('xl/worksheets/sheet9.xml');issue_out=b.read('xl/worksheets/sheet9.xml')
        issue_out=re.sub(rb'<x:row r="122">.*?</x:row>',b'',issue_out)
        if issue_src!=issue_out:return 'S3_COLLATERAL'
        change_src=a.read('xl/worksheets/sheet11.xml');change_out=b.read('xl/worksheets/sheet11.xml')
        if approved:change_out=re.sub(rb'<x:row r="92">.*?</x:row>',b'',change_out)
        if change_src!=change_out:return 'S3_COLLATERAL'
    # Signed decision sync to native slide text, notes and report prose.
    with zipfile.ZipFile(out/'environmental_compliance.pptx') as z:
        slide=z.read('ppt/slides/slide2.xml').decode('utf-8');notes=z.read('ppt/notesSlides/notesSlide2.xml').decode('utf-8')
        pct=f'{threshold*100:.2f}%';phrase=f'apply the signed {pct} materiality threshold' if approved else 'retain the current threshold'
        if phrase not in slide or f'denied {target_year} actual' not in slide or current_version not in slide or 'OBW4-174' not in slide or control_period not in slide or 'OBW4-174' not in notes or control_period not in notes:return 'S3_SYNC'
    with zipfile.ZipFile(out/'environmental_compliance.docx') as z:
        doc=z.read('word/document.xml').decode('utf-8')
        phrase=f'{threshold*100:.2f}% threshold approved and applied' if approved else f'{threshold*100:.2f}% threshold not approved; current threshold retained'
        if 'OBW4-174' not in doc or phrase not in doc or f'Preserve current tolerance and {current_version} version; retain the denied {target_year} actual' not in doc:return 'S3_SYNC'
    # Snapshot every non-target OOXML part and every non-target workbook worksheet.
    xparts={'xl/worksheets/sheet1.xml','xl/worksheets/sheet6.xml','xl/worksheets/sheet9.xml','xl/worksheets/sheet11.xml'}
    for filename in names:
        with zipfile.ZipFile(inp/filename) as a,zipfile.ZipFile(out/filename) as b:
            for part in set(a.namelist()) & set(b.namelist()):
                skip=(filename.endswith('.xlsx') and part in xparts) or (filename.endswith('.pptx') and part in {'ppt/slides/slide2.xml','ppt/notesSlides/notesSlide2.xml'}) or (filename.endswith('.docx') and part=='word/document.xml')
                if not skip and hashlib.sha256(a.read(part)).digest()!=hashlib.sha256(b.read(part)).digest():return 'S3_COLLATERAL'
            if filename.endswith('.xlsx'):
                for part in xparts:
                    if part not in a.namelist() or part not in b.namelist():return 'S3_COLLATERAL'
                # Issue/Change additions must be appended after existing row sequences.
                issue=b.read('xl/worksheets/sheet9.xml')
                if b'ISS-OBW4-174' not in issue:return 'S3_LOG'
    return 'PASS'
