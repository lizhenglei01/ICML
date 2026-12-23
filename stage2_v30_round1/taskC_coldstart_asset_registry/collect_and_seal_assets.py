"""Run with Python 3, requests and openpyxl. Use a new output directory per replay."""
import sys,json,hashlib,io,zipfile,csv,datetime,os,fcntl,struct,tempfile,warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote
import requests,openpyxl
base=Path(__file__).resolve().parent
out=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else base
out.mkdir(exist_ok=True,parents=True)
raw=out/'sealed_raw_workbooks'
raw.mkdir(exist_ok=False)
hist=(base/'historical_exclusions.jsonl').read_text().lower()
companies=set((base/'historical_companies.txt').read_text().lower().splitlines())
sources=json.loads((base/'candidate_sources.json').read_text())
sha=lambda b:hashlib.sha256(b).hexdigest()
def write(f,r):
 f.write(json.dumps(r,ensure_ascii=False)+'\n');f.flush()
def check(b,r):
 with zipfile.ZipFile(io.BytesIO(b)) as z:
  if sum(x.file_size for x in z.infolist())>300000000:return 'size_limit'
  if z.testzip():return 'crc_error'
  names=[s.lower() for s in z.namelist()]
  macro=any('vbaproject' in s or 'macrosheets/' in s for s in names) or b'macroenabled' in z.read('[Content_Types].xml').lower()
  ext=any(s.startswith('xl/externallinks/') for s in names)
  r.update(has_vba_or_extlink=macro or ext,has_external_link=ext,has_macro=macro)
  if macro:return 'macro'
 with warnings.catch_warnings():
  warnings.simplefilter('ignore')
  w=openpyxl.load_workbook(io.BytesIO(b),read_only=True,data_only=False,keep_links=False)
  try:
   counts=[]
   for sheet in w.worksheets:
    sheet.reset_dimensions()
    counts.append(sum(c.data_type=='f' for row in sheet for c in row))
   r.update(openable_openpyxl=True,sheet_count=len(w.sheetnames),formula_cell_count=sum(counts),layout_digest=sha(json.dumps(counts).encode()))
  finally:w.close()
 if sum(counts)<10:return 'fewer_than_10_formulas'
 if ext:return 'external_workbook_link'
def fetch(item):
 a,path=item
 url='https://raw.githubusercontent.com/'+a['repo']+'/'+a['commit']+'/'+quote(path)
 r=dict(company_or_org=a['company_or_org'],domain='raw.githubusercontent.com',url=url,repository='https://github.com/'+a['repo'],source_version=a['commit'],download_utc=None,http_status=None)
 try:
  resp=requests.get(url,timeout=(12,45))
  r.update(download_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),http_status=resp.status_code)
  if resp.status_code!=200:return r,None,'http_'+str(resp.status_code)
  b=resp.content
  r.update(byte_size=len(b),sha256=sha(b))
  return r,b,None
 except Exception as e:
  r['download_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
  return r,None,type(e).__name__
def seal(p,b):
 with p.open('xb') as f:
  f.write(b);f.flush();os.fsync(f.fileno())
 p.chmod(0o444)
 if p.stat().st_mode&0o222:
  with p.open('rb+') as f:fcntl.ioctl(f,0x40047211,struct.pack('I',33))
 if p.stat().st_mode&0o222 or sha(p.read_bytes())!=sha(b):raise RuntimeError('seal failed')
items=[(a,p) for a in sources for p in a['paths']]
seen=set();authors=set();layouts=set()
with (out/'rejected_candidates.jsonl').open('x') as rej,(out/'source_registry.jsonl').open('x') as reg,(out/'source_registry.csv').open('x',newline='') as fc,ThreadPoolExecutor(6) as pool:
 for a in sources:
  if not a['paths']:write(rej,dict(stage='discovery',company_or_org=a['company_or_org'],url=a['tree_url'],http_status=a['status'],exclude_reason='no_xlsx' if a['status']==200 else 'tree_http_error'))
 for i,((a,p),(r,b,why)) in enumerate(zip(items,pool.map(fetch,items)),1):
  author=a['repo'].split('/')[0].lower()
  company=r['company_or_org'].lower()
  lic=(a['license'] or {}).get('spdx_id') or 'unknown'
  r.update(source_id=f'src_{i:03}',stage='download',license_or_terms='GitHub repository SPDX: '+lic+' | workbook rights unverified',redistributable='unknown',allowed_public_content='URL and metadata only',privacy_review='pending',allowed_use='sealed intake only pending rights review',template_cluster_hint='github:'+author,historical_contact=False,split='cold_start_sealed',openable_openpyxl=None,exclude_reason='')
  if not why:
   if r['sha256'] in hist or '/'+author+'/' in hist:why='historical_source'
   elif company in companies:why='duplicate_or_blocked_company'
   elif r['sha256'] in seen:why='duplicate_sha256'
   elif author in authors:why='same_author_template_risk'
   elif company.endswith(' sample'):why='illustrative_sample'
   else:
    try:why=check(b,r)
    except Exception as e:why='invalid_or_unreadable_'+type(e).__name__
   if not why and r['layout_digest'] in layouts:why='same_formula_count_profile'
  print(i,company,why or 'ok',flush=True)
  if why:
   r.update(exclude_reason=why,split='rejected');write(rej,r);continue
  companies.add(company);authors.add(author);seen.add(r['sha256']);layouts.add(r['layout_digest'])
  r['filename']=r['source_id']+'_'+r['sha256'][:8]+'.xlsx'
  seal(raw/r['filename'],b)
  write(reg,r)
  if len(seen)==1:writer=csv.DictWriter(fc,fieldnames=list(r));writer.writeheader()
  writer.writerow(r);fc.flush()
