from pathlib import Path
import hashlib,json,requests,collections,concurrent.futures,zipfile,re,io,openpyxl,sys,time
from openpyxl.formula import Tokenizer
from openpyxl.utils import column_index_from_string as col
P=Path('private_enron_raw')
def sha(b):return hashlib.sha256(b).hexdigest()
def dump(p,x): Path(p).write_text(json.dumps(x,indent=2))
prot=json.load(open('enron_selection_protocol.json'))
idx=(P/'index').read_bytes()
assert hashlib.sha1(b'blob '+str(len(idx)).encode()+b'\0'+idx).hexdigest()==prot['index_git_blob']
D=json.loads(idx)
sensitive=re.compile(r'payroll|salary|salaries|employee|phone list|address book|contact|social security|\bssn\b|[\w.-]+@[\w.-]+\.[a-z]+',re.I)
X=sorted([x for x in D if x['file'].endswith('.xlsx') and 10000<=x['size']<=32000 and not sensitive.search(x['file'])],key=lambda x:sha(x['md5'].encode()))
def fetch(x):
 p=P/(x['md5']+'.xlsx')
 b=(P/'mirror/sheets'/x['file']).read_bytes()
 assert len(b)==x['size'] and hashlib.md5(b).hexdigest()==x['md5']
 p.write_bytes(b);return b
def metrics(b):
 with zipfile.ZipFile(io.BytesIO(b)) as z:
  if any(re.search('vba|externalLinks|macrosheets',n,re.I) for n in z.namelist()):return 'external_macro'
 w=openpyxl.load_workbook(io.BytesIO(b))
 if len(w.worksheets)<2:return 'single'
 fs={}
 for s in w:
  if sensitive.search(s.title):return 'privacy'
  for c in s._cells.values():
   if c.data_type=='f':fs[s.title.upper(),c.coordinate]=c
   elif isinstance(c.value,str) and sensitive.search(c.value):return 'privacy'
 if len(fs)<50:return 'few_formula'
 pats=set();edges={};cross=0
 for k,c in fs.items():
  cross+=int('!' in c.value);e=set();parts=[]
  def sub(m):
   a,x,d,y=m.groups()
   return 'C'+(a+x if a else str(col(x)-c.column))+'R'+(d+y if d else str(int(y)-c.row))
  for t in Tokenizer(c.value).items:
   v=t.value.upper()
   if t.subtype=='RANGE':
    sheet,sep,ref=v.rpartition('!')
    if ':' not in ref:e.add((sheet.strip("'").replace("''","'") if sep else k[0],ref.replace('$','')))
    v=('S!' if sep else '')+re.sub(r'(\$?)([A-Z]{1,3})(\$?)([1-9]\d*)',sub,ref)
   elif t.subtype in ('NUMBER','TEXT'):v=t.subtype
   parts.append(v)
  pats.add(tuple(parts));edges[k]=e & fs.keys()
 if len(pats)<5:return 'few_patterns'
 memo={}
 def dep(k,stack):
  if k in stack:raise ValueError()
  if k not in memo:memo[k]=max([1+dep(j,stack|{k}) for j in edges[k]] or [0])
  return memo[k]
 depth=max(dep(k,set()) for k in edges)
 if depth<2:return 'shallow'
 ph=sha(json.dumps(sorted(pats)).encode())
 return dict(sheet_count=len(w.worksheets),formula_count=len(fs),unique_formula_templates=len(pats),max_dep_depth=depth,cross_sheet_formula_count=cross,patterns_sha256=ph,signature=sha(json.dumps([[(s.max_row,s.max_column) for s in w],ph]).encode()))
assert not Path('enron_frozen_manifest.json').exists()
C=collections.Counter();seen=set();patterns=set();rows=[];audit=[]
with concurrent.futures.ThreadPoolExecutor(1) as ex:
 for start in range(0,len(X),64):
  import subprocess
  subprocess.run(['git','-C',str(P/'mirror'),'--literal-pathspecs','checkout',prot['commit'],'--']+['sheets/'+x['file'] for x in X[start:start+64]],check=True)
  for i,b in enumerate(ex.map(fetch,X[start:start+64]),start):
   h=sha(b) if b else None
   if not b:r='download_failed'
   elif h in seen:r='duplicate'
   else:
    seen.add(h)
    try:r=metrics(b)
    except Exception:r='invalid_or_unsupported'
    if isinstance(r,dict):
     if r['patterns_sha256'] in patterns:r='same_patterns'
     else:
      patterns.add(r['patterns_sha256']);rows.append(dict(rank=i+1,raw_sha256=h,xlsx_sha256=h,**r));r='eligible'
   C[r]+=1;audit.append([i+1,X[i]['md5'],h,r])
  dump(P/'audit.json',audit);print(C,flush=True)
  if len(rows)>=15:break
assert len(rows)>=15
dump('enron_filtering_funnel.json',dict(index=len(D),size_format_name_pass=len(X),attempted=len(audit),unique_sha256=len(seen),outcomes=C,frozen=15))
dump('enron_frozen_manifest.json',{'enron_%02d'%i:x for i,x in enumerate(rows[:15],1)})
