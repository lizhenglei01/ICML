from execute import *
from attack import propose,compare
import grade_dynamic as gd
from audit_domain import context,describe
import csv,json,re,math
from collections import Counter,defaultdict
from openpyxl.formula import Tokenizer
from openpyxl.utils.cell import coordinate_to_tuple
from openpyxl.formula.translate import Translator
from decimal import Decimal
old=D.parent/'v11_4_shortlist_scan'
os.umask(0o077)
short={x['sha256']:x for x in L}
previous={x['sha256']:x for x in f.rows(E/'ledger.csv') if x['v11.5_status']=='PASS'}
assert len(previous)==17
licenses={x['sha256']:x['license'] for x in f.rows(f.one('p11_mit*/workbook_pool.csv'))}
for g in ['p214_*','p217_*']:
 for x in f.read(f.one(g+'/corpus_manifest.json'))['records']:
  licenses[x['sha256']]=x['license']
def write(name,rows):
 with (D/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as stream:
  c=csv.DictWriter(stream,list(rows[0]));c.writeheader();c.writerows(rows)
def js(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'))
def redundant(form):
 ts=[t for t in Tokenizer(form).items if t.type!='WHITE-SPACE']
 stack=[]
 for i,t in enumerate(ts):
  if t.subtype=='OPEN':stack.append(i)
  if t.subtype=='CLOSE':
   j=stack.pop()
   if ts[j].type=='PAREN':
    if i-j==2 or j==0 and i==len(ts)-1:return True
    if ts[j+1].type in ('FUNC','PAREN') and ts[j+1].subtype=='OPEN':
     depth=0
     for token in ts[j+1:i]:
      depth+=(token.subtype=='OPEN')-(token.subtype=='CLOSE')
      if depth==0:break
     if token is ts[i-1]:return True
 return False
def stats(z):
 m=dict(status=z['status'],operator='',targets=0,syntax_clean='',redundant='',strict_clean='',U0='',U1='',U2='',full='')
 if z['status']=='PASS':
  r=z['result'];bad=r['bad'];n=len(bad)
  counts=[sum(not math.isclose(a,b,abs_tol=1e-8,rel_tol=1e-9) for a,b in c['targets'].values()) for c in z['checks']]
  clean=not any(map(gd.syntax_leak,bad.values()));par=any(map(redundant,bad.values()))
  m.update(operator=r['op'],targets=n,syntax_clean=int(clean),redundant=int(par),strict_clean=int(clean and not par),U0=counts[0],U1=counts[1],U2=counts[2],full=int(counts[:3]==[0,n,n]))
 return m
def heuristic(forms,bad):
 buckets=defaultdict(list); nums={};sig={};skipped=0
 for k,form in forms.items():
  if not isinstance(form,str) or not form.startswith('='):skipped+=1;continue
  sheet,addr=gd.pos(k);row,col=coordinate_to_tuple(addr)
  try:ts=Tokenizer(form).items
  except Exception:skipped+=1;continue
  nums[k]={Decimal(t.value) for t in ts if t.subtype=='NUMBER'}
  sig[k]=tuple('REF' if t.subtype=='RANGE' else '#' if t.subtype=='NUMBER' else t.value.upper() for t in ts if t.type!='WHITE-SPACE')
  buckets['row',sheet,row].append(k);buckets['col',sheet,col].append(k)
 found=defaultdict(set);covered=set()
 for (axis,s,i),keys in buckets.items():
  if len(keys)<3:continue
  covered.update(keys)
  ns=Counter(a for k in keys for a in nums[k]);freq=Counter(sig[k] for k in keys)
  for k in keys:
   if any(ns[a]==1 for a in nums[k]):found[axis+'_literal'].add(k)
   if freq[sig[k]]==1 and max(freq.values())>=.8*(len(keys)-1):found[axis+'_odd'].add(k)
 out={'tested_targets':len(covered&set(bad)),'skipped_formulas':skipped}
 for axis in ['row_literal','col_literal','row_odd','col_odd']:
  hits=found[axis]
  out[axis+'_hits']=len(hits&set(bad));out[axis+'_pool']=len(hits)
 for a in ['row_literal','row_odd']:
  for b in ['col_literal','col_odd']:
   found[a+'&'+b]=found[a]&found[b]
 out['exact_locator']='|'.join(k for k,S in found.items() if S==set(bad))
 out['single_hint']='|'.join(k for k,S in found.items() if len(S)==1 and S<=set(bad))
 return out
def inspect(h,z,base):
 x=short.get(h) or previous[h]
 with tempfile.TemporaryDirectory() as td:
  path=Path(td)/'source.xlsx';path.write_bytes(f.raw(M[h]));v.st.source=lambda _:path
  _,clean,w,boxes,F=v.prepare(dict(sha256=h,id=h))
 assert f.sha(clean)==f.read(base/'basis'/(h+'.json'))['clean']
 r=z['result'];bad=r['bad'];p=r['driver'];m=stats(z);vec=r['vectors']
 flags=set()
 for n,(_,fault) in enumerate(gd.books(clean,r)):
  assert f.sha(fault)==z['checks'][n]['file']
  if n==0:attack=compare(propose(v.a.book(fault)),{k:F[k] for k in bad})
  if n<3:flags.update(v.a.privacy(fault))
 drivers={d['key']:d for d in z['drivers']}
 notes=set()
 for k in vec[0]:
  s,a=gd.pos(k);assert k not in gd.safety(w[s]);notes.add(context(w,drivers[k]))
 notes=' / '.join(sorted(notes));risks=heuristic({**F,**bad},bad)
 assert m['full'] and m['syntax_clean']
 text=' '.join(str(c.value) for s in w for c in s._cells.values() if c.data_type=='s' and c.value)
 sensitive=bool(re.search(r'[\w.+-]+@[\w.-]+\.\w{2,}|\b(?:employee name|social security number|SSN)\b',text,re.I))
 artificial=int(any(re.search(r"POWER\(1(?:\.0+)?,[0-9.]+\)",form.replace(" ",""),re.I) for form in bad.values()))
 gates=dict(syntax=int(m['strict_clean'] and not artificial),exposure=m['full'],shortcut=int(not risks['single_hint'] and not risks['exact_locator'] and not attack['one_click']),business=int('暂停采用' not in notes),privacy=int(not sensitive))
 op=r['op'];score=sum(gates.values())
 return dict(sha256=h,cohort='+'.join(a for a,b in [('P247',previous),('shortlist',short)] if h in b),source='GitHub' if x['source']=='P230-dev' else x['source'],domain=describe(p,r)['target_domain'],**m,**risks,**attack,constant_power=artificial,context=notes,personal_signal=int(sensitive),privacy_parts=' | '.join(sorted(flags)),license=licenses.get(h) or '未核实',release='仅内部，逐件复核',score_5=score,failed='|'.join(k for k,n in gates.items() if not n),eligible=int(score==5 and op!='stale'),driver=p['key'],meaning=p['label'],vectors=js(vec[:3]),gold=js({k:F[k] for k in bad}),fault=js(bad),new_calls=0)
def collect():
 cache=D/'reviews';cache.mkdir(exist_ok=True)
 for h in dict.fromkeys([*previous,*short]):
  base=D if (D/'full'/(h+'.json')).exists() else E if h in previous else None
  if not base:continue
  z=f.read(base/'full'/(h+'.json'))
  if z['status']!='PASS' and h in previous:base=E;z=f.read(E/'full'/(h+'.json'))
  if z['status']!='PASS':continue
  path=cache/(h+'.json')
  if not path.exists() or path.stat().st_mtime<Path(__file__).stat().st_mtime:
   row=inspect(h,z,base);put(path,row);print(h[:7],row['operator'],row['failed'],flush=True)
if __name__=='__main__':collect()
