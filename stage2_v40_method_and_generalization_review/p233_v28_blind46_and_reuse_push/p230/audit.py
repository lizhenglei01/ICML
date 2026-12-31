"""Offline comparison of P225 primary V0 outputs, including uncached formulas."""
from v0_capture import *
import io,csv,re
from functools import lru_cache
a=engine()
from openpyxl.formula.translate import Translator
def dump(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def csv_bytes(rows):
 buf=io.StringIO(newline='')
 w=csv.DictWriter(buf,fieldnames=list(rows[0]))
 w.writeheader()
 for x in rows:w.writerow({k:dump(v) if isinstance(v,(dict,list)) else v for k,v in x.items()})
 return buf.getvalue().encode()
@lru_cache(maxsize=10000)
def sig(formula):
 return tuple(t.value if t.subtype=='TEXT' else re.sub(r"'((?:[^']|'')+)'!",lambda m:m.group(1).replace("''","'")+'!',t.value).upper() for t in a.tokens(formula))
def clauses(seq,kind):
 for j,t in enumerate(seq):
  if t!=kind+'(':continue
  depth=1
  for end in range(j+1,len(seq)):
   x=seq[end]
   depth+=int(x.endswith('('))-int(x==')')
   if not depth:
    yield seq[j:end+1]
    break
def match(k,formula,r):
 # A template may be nested under other formulas. Shift source to target,
 # respecting mixed anchors, ranges and sheet references. Never filter by cache.
 kind=r['kind']
 if kind not in formula.upper():return
 seq=sig(formula)
 if kind+'(' not in seq:return
 origin=k.rsplit('!',1)[1]
 tr=Translator(formula,origin=origin)
 for t,f in r['F'].items():
  wanted=sig(f)
  guard=next(clauses(wanted,kind))
  for mode in ('literal','translated'):
   if mode=='translated':
    dest=t.rsplit('!',1)[1]
    if dest==origin:continue
    # First translate the whole formula with Excel anchors. When a
    # surrounding reference underflows, test the protected node in isolation.
    try:body=sig(tr.translate_formula(dest))
    except a.xl.formula.translate.TranslatorError:body=()
    if guard not in clauses(body,kind):
     raw=[t.value for t in a.tokens(formula)]
     normalized=[u.upper() if not u.startswith('"') else u for u in raw]
     found=False
     for j,u in enumerate(normalized):
      if u!=kind+'(':continue
      length=len(next(clauses(normalized[j:],kind)))
      if length!=len(guard):continue
      try:part=Translator('='+''.join(raw[j:j+length]),origin=origin).translate_formula(dest)
      except a.xl.formula.translate.TranslatorError:continue
      if sig(part)==guard:
       found=True
       break
     if not found:continue
   else:
    if guard not in clauses(seq,kind):continue
    body=seq
   return dict(target=t,mode=mode,scope='full' if body==wanted else 'protected_subexpression')
def test():
 r=dict(F={'A!D10':'=MAX(0,B10-C10)'},kind='MAX')
 assert match('B!D7','=IF(A7="","",MAX(0,B7-C7))',r)['mode']=='translated'
 assert match('B!D7','=MAX(0,B10-C10)',r)['mode']=='literal'
 assert match("B!D7","=IF(A1=0,MIN('Sales West'!B7,C7),0)",dict(F={"A!D5":"=MIN('Sales West'!B5,C5)"},kind="MIN"))
 assert not match('A!D7' ,'=MAX(1,B7-C7)',r)
 assert match('B!E7','=MIN($B7,C$3)',dict(F={'A!F8':'=MIN($B8,D$3)'},kind='MIN'))
def neighbors(target):
 out=set()
 for t in target:
  s,c,r=a.addr(t)
  for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
   if c+dx>=0 and r+dy>=0:out.add(a.key(s,c+dx,r+dy))
 return sorted(out-set(target))
def check_pair(x,m):
 d,r,i,g=p225_files(x)
 assert sha(i)==m['input_sha256'] and sha(g)==m['gold_sha256']
 assert m['grid_sha256']==r['probes']['V0_Hidden']['grid_G']==r['probes']['V0_Hidden']['grid_F']
 wi=a.book(i.read_bytes());wg=a.book(g.read_bytes())
 fi=all_formulas(wi);fg=all_formulas(wg)
 assert len(fi)==len(fg)==sum(c.data_type=='f' for s in wi for c in s._cells.values())
 assert {k:fg[k] for k in r['F']}==r['F'] and fi=={**fg,**r['G']}
 cache=a.xl.load_workbook(io.BytesIO(i.read_bytes()),data_only=True)
 def cached(k):return a.get(cache,k).value
 blanks=set(m['blank_formula_cells']);zeros=set(m['zero_formula_cells'])
 assert blanks<=set(fi) and zeros<=set(fi) and not blanks&zeros
 adj=neighbors(r['target'])
 sheet=x['target_first'].rsplit('!',1)[0]
 others=sorted(set(fi)-set(r['target']))
 def detail(k):
  return dict(cell=k,formula=fi.get(k),cached=cached(k),live_state='blank' if k in blanks else 'zero' if k in zeros else 'other' if k in fi else 'nonformula')
 hits=[]
 for k in others:
  hit=match(k,fi[k],r)
  if hit:hits.append(dict(**detail(k),**hit,adjacent=k in adj,same_sheet=a.addr(k)[0]==sheet))
 return dict(id=x['id'],pool=x['pool'],package=x['package'],target_first=x['target_first'],target_length=len(r['F']),target_example=r['F'][x['target_first']],sheets=len(wi.sheetnames),formula_cells=len(fi),array_anchors=len(fi)-d['formulas'],non_target_checked=len(others),same_sheet_checked=sum(a.addr(k)[0]==sheet for k in others),cache_blank=sum(cached(k) in (None,'') for k in others),live_blank=len(blanks),live_zero=len(zeros),adjacent_cells=len(adj),adjacent_formulas=sum(k in fi for k in adj),blank_row_formula_leak=int(bool(hits)),leak_cells=[h['cell'] for h in hits],leak_formulas=[h['formula'] for h in hits],leak_cache_values=[h['cached'] for h in hits],hits=hits,live_blank_details=[detail(k) for k in sorted(blanks)],adjacent_details=[detail(k) for k in adj],input_sha256=sha(i),gold_sha256=sha(g),grid_sha256=m['grid_sha256'])
def audit():
 test()
 masks=read(D/'p225_v0_masks.json')
 masks.update(read(D/'p225_array_masks.json'))
 xs=read(P/'qualified_packages.json')['packages']
 assert len(xs)==len(masks)==17 and set(masks)==set(map(ident,xs))
 rows=[check_pair(x,masks[ident(x)]) for x in xs]
 clean=[r for r in rows if not r['blank_row_formula_leak']]
 return dict(new_calls=0,packages=rows,total=len(rows),clean_packages=len(clean),clean_books=len(set(x['id'] for x in clean)),clean_ids=list(map(ident,clean)),leaks=len(rows)-len(clean))
def audit_csv(res):
 rows=[{k:v for k,v in x.items() if k not in ('adjacent_details','live_blank_details','hits')} for x in res['packages']]
 return csv_bytes([dict(**x,clean_packages_total=res['clean_packages']) for x in rows])
name='p225_17_blank_row_leak_audit'
if __name__=='__main__':
 res=audit()
 for r in res['packages']:print(r['id'],r['package'],len(r['hits']),r['hits'][:2])
 save(D/(name+'.json'),res)
 (D/(name+'.csv')).write_bytes(audit_csv(res))
