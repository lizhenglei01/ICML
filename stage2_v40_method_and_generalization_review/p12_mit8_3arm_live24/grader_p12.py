"""Sanitized static snapshot. Local resources and identifiers replaced."""
from stage import *
import math,openpyxl
def contents(raw):
 f=maps(raw)[0];v=snapshot(raw)
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  for n,s in sheets(z):
   for c in E.fromstring(z.read(n)).iter(N+'c'):
    if c.get('t')=='inlineStr':v[s,c.get('r')]=('str',''.join(c.itertext()))
 return {**{k:float(y) if a=='n' else y for k,(a,y) in v.items() if y not in (None,'') and k not in f},**f}
def close(a,b):return isinstance(a,(int,float)) and isinstance(b,(int,float)) and math.isclose(a,b,rel_tol=1e-8,abs_tol=1e-6)
def matches(a,b,k):return a.get(k)==b.get(k) or close(asnum(a,k),asnum(b,k))
def asnum(a,k):
 t,v=a.get(k,('',None));return float(v) if t=='n' and v is not None else None
def double(batch):
 first=list(map(snapshot,calc(batch)));second=list(map(snapshot,calc(batch)));assert first==second
 return first
class Grade:
 def __init__(self,i):
  self.i=i;p=D/'REDACTED'/i;self.p=p;self.m=m=json.loads((p/'meta.json').read_bytes());self.source_bytes=g=(p/'gold.workbook').read_bytes();self.c=contents(g)
  b=m['block'];self.t=keys(b);self.o={tuple(k):f for k,f,_,_ in m['overt']}
  self.label=next(k for k,v in self.c.items() if str(v).strip()==m['label'] and k[0]==b['sheet'] and B.rc(k[1])[0]==b['row'])
  self.src=[(s,re.sub(r'\d+$',b['removed'][2:],a)) for s,a in self.t]
  self.osrc=[tuple(z[-1]) for z in m['overt']]
  self.check=[tuple(k) for k in m['checks']]
  self.base=snapshot((P/(i+'.workbook')).read_bytes())
 def scenarios(self,over=False):
  src=self.osrc if over else self.src
  return [{},*[{k:max(1,abs(asnum(self.base,k) or 0))*scale+j+1 for j,k in enumerate(src)} for scale in (.73,1.37)]]
 def transplant(self,c,over=False):
  block=self.o if over else self.t
  return [patch(self.source_bytes,{**s,**{k:c.get(k) if isinstance(c.get(k),(float,int)) or str(c.get(k)).startswith('=') else 0 for k in block}}) for s in self.scenarios(over)]
 def evaluate(self,c,ref,res,over=False):
  block=self.o if over else self.t
  ok=[all(close(asnum(a,k),asnum(b,k)) for k in block) and all(v[0]!='e' for v in b.values()) for a,b in zip(ref,res)]
  if any(k not in c for k in block) or any(any(b.get(k,('e',))[0]=='e' for k in block) for b in res):state='missing_or_error'
  elif not all(str(c[k]).startswith('=') for k in block):state='hardcoded_or_value'
  elif all(ok):state='repaired'
  elif not over and all(c[k]==v for k,v in self.t.items()):state='unchanged'
  else:state='failed_edited'
  return dict(state=state,repaired=state=='repaired',scenarios=ok,label_changed=c.get(self.label)!=self.c[self.label],label_before=self.c[self.label],label_after=c.get(self.label))
 def live(self,out,tab):
  c=contents(out);orig=contents((self.p/('TAB.workbook' if tab else 'T.workbook')).read_bytes())
  edits=diff(orig,c);targets=set(self.t)|(set(self.o) if tab else set())
  batch=[out]+[a for over in ([False,True] if tab else [False]) for z in [self.c,c] for a in self.transplant(z,over)]
  snaps=list(map(snapshot,calc(batch)));actual=snaps[0];gold=snaps[1]
  q=self.evaluate(c,snaps[1:4],snaps[4:7])
  restored=all(matches(gold,actual,k) for k in self.check)
  overt=self.evaluate(c,snaps[7:10],snaps[10:13],True)['repaired'] if tab else None
  strict=all(matches(gold,actual,k) for k in gold.keys()|actual.keys() if asnum(gold,k)!=None or asnum(actual,k)!=None) and not any(v[0]=='e' for v in actual.values()) and all(str(orig.get(k)).startswith('=') and str(c.get(k)).startswith('=') for k in edits-targets)
  return dict(**q,checks_restored=restored,overt_dynamic=overt,overt_repaired=overt and restored,strict_full_workbook=strict and q['repaired'] and (not tab or overt),outside_edits_total=len(edits-targets),latent_sheet_edits=sum(k[0]==self.label[0] for k in edits))
def selftest(i):
 g=Grade(i);c=g.c;t=contents((g.p/'T.workbook').read_bytes());tab=contents((g.p/'TAB.workbook').read_bytes());last=list(g.t)[-1]
 cases=dict(gold=c,T=t,TAB=tab,hardcode={**c,**{k:asnum(g.base,k) for k in g.t}},partial_miss_last={**c,last:t[last]},equiv={**c,**{k:c[k]+'+0' for k in g.t}},label_only_edit={**t,g.label:'Modified label'})
 a=double([book for v in cases.values() for book in g.transplant(v)])
 res={name:g.evaluate(v,a[:3],a[3*j:3*j+3]) for j,(name,v) in enumerate(cases.items())}
 print(i,[(k,v['state'],v['scenarios']) for k,v in res.items()],flush=True)
 return i,res
if __name__=='__main__':
 with concurrent.futures.ProcessPoolExecutor(4) as ex:r=dict(ex.map(selftest,[x['family'] for x in top]))
 (D/'grader_selftest.json').write_text(json.dumps(r,indent=2))
 for a in r.values():
  assert {k for k,v in a.items() if v['repaired']}=={'gold','equiv'} and a['hardcode']['scenarios'][0] and not all(a['hardcode']['scenarios']) and a['label_only_edit']['label_changed']
 print('SELFTEST PASS')
