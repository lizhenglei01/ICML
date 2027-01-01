"""Only receives visible workbook. Suggest all literal->unique input substitutions."""
from collections import defaultdict
from decimal import Decimal
from openpyxl.formula import Tokenizer
from openpyxl.utils import quote_sheetname
import re
def propose(w):
 values=defaultdict(list); proposals={}
 for s in w:
  for c in s._cells.values():
   if type(c.value) in (int,float) and c.value not in (0,1):
    values[Decimal(str(c.value))].append((s.title,c.coordinate))
 for s in w:
  for c in s._cells.values():
   if c.data_type!='f' or not isinstance(c.value,str):continue
   try:ts=Tokenizer(c.value).items
   except Exception:continue
   possible=[]
   for i,t in enumerate(ts):
    if t.subtype!='NUMBER':continue
    hits=values.get(Decimal(t.value),[])
    if len(hits)!=1:continue
    sh,addr=hits[0]
    ref=('' if sh==s.title else quote_sheetname(sh)+'!')+addr
    possible.append('=' + ''.join(ref if j==i else x.value for j,x in enumerate(ts)))
   if len(possible)==1:proposals[s.title+'!'+c.coordinate]=possible[0]
 return proposals
def compare(proposals,correct):
 def canon(f):return re.sub(r"['$ ]",'',f).upper()
 match=sum(canon(proposals.get(k,''))==canon(f) for k,f in correct.items())
 return dict(substitution_pool=len(proposals),substitution_correct=match,one_click=int(match==len(proposals)==len(correct)))
