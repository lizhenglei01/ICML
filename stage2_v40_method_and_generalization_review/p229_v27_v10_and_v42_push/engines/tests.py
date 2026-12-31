from scope import *
import auto_stealth_3l_v10 as a
import re,ast,zipfile,datetime,subprocess
from lxml import etree as et
from concurrent.futures import ProcessPoolExecutor,as_completed
TASK=sha(D/'TASK.md')
def static_audit(inputs,src=None):
    if src is None:src=ENGINE.read_text()
    tree=ast.parse(src)
    nodes=list(ast.walk(tree))
    literals={n.value for n in nodes if isinstance(n,ast.Constant) and isinstance(n.value,str)}
    sheets=set()
    for x in inputs:
        with zipfile.ZipFile(x['path']) as z:
            sheets.update(s.get('name').casefold() for s in et.fromstring(z.read('xl/workbook.xml')).iter('{*}sheet'))
        assert x['sha256'] not in src and Path(x['path']).name.casefold() not in src.casefold()
        assert not re.search(r'(?<!\w)'+x['id']+r'(?!\w)',src,re.I)
    for n in nodes:
        if isinstance(n,ast.Subscript) and isinstance(n.slice,ast.Constant) and isinstance(n.slice.value,str) and n.slice.value.casefold() in sheets:
            assert isinstance(n.value,ast.Name) and n.value.id in {'rec','log','stress','light','strong','obj','q','c','req','result','probe','base','best','row','active','stats'} or isinstance(n.value,ast.Subscript) and ast.unparse(n.value.value)=='drive',ast.unparse(n)
        if isinstance(n,ast.Compare) and re.search(r'\b(?:sheet|title|sheetname|path|coordinate|addr|cell_value)\b',ast.unparse(n)):
            assert not any(isinstance(v,ast.Constant) and isinstance(v.value,str) and v.value.casefold() in sheets for v in n.comparators),ast.unparse(n)
    assert not re.search(r"\b(?:B\d+_\d+|[VENGM]\d{2,})\b", src, re.I)
    cell = r"(?<![\w])\$?[a-z]{1,3}\$?[1-9]\d{0,6}(?![\w])"
    assert set(re.findall(cell, src, re.I)) <= {"sha256", "w3","v1","v2","v0"}
    for s in literals:
        assert not re.search(cell, s, re.I) or s in ("sha256", "http://www.w3.org/","counterfactual_v0","unified_counterfactual_v0")
        assert "!" not in s.replace("(?<!", "").replace("(?!","") or s == "!"
        assert not s.lower().endswith(".xlsx") or s in {
            ".xlsx",
            "input.xlsx",
            "gold.xlsx",
        }
    assert {"--inputs", "--out"} <= literals
    parents = {child: n for n in nodes for child in ast.iter_child_nodes(n)}

    def func(n):
        while n in parents:
            n = parents[n]
            if isinstance(n, ast.FunctionDef):
                return n.name

    allow = set(
        "os sys subprocess uuid time json tempfile re signal select math hashlib zipfile io datetime argparse traceback pathlib collections concurrent uno com openpyxl lxml posixpath".split()
    )
    for n in nodes:
        if isinstance(n, ast.Import):
            assert {p.name.split(".")[0] for p in n.names} <= allow
        if isinstance(n, ast.ImportFrom):
            assert n.module.split(".")[0] in allow
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            assert n.func.id not in {"exec", "eval", "__import__", "compile"}
    assert not re.search(r'(?i)[0-9a-f]{64}|\b(?:P\d+_|Enron\d+|SB2V\d+|X\d{3})',src)
    assert not any(re.search('(?i)(?<![a-z0-9])'+r['sha256'][:4]+'(?![a-z0-9])',src) for r in inputs)
    return dict(ast_nodes=len(nodes),sheets=len(sheets),books=len(inputs))

def evaluate(w):
 if hasattr(w,"_cue_cache"):del w._cue_cache
 a.notes(w);f=a.extract(w);sh,o,bs=a.discover(w,f)
 b=max(bs,key=len)
 return a.classify(w,a.Graph(w,f),b,sh,f,a.rules(w))
def fixture():
 w=a.xl.Workbook();s=w.active;s.append(['Name','Requirement','Capacity','Excess'])
 for j in range(2,6):
  s.append(['x',100+2*j,110,'=IF(A%d="","",MAX(0,B%d-C%d))'%(j,j,j)])
 return w
def run():
 x=fixture();s=x.active
 assert not v9.parse(s['D2'].value[1:])
 for cond in ['A2=""','ISBLANK(A2)']:
  z=a.parse('IF('+cond+',"",MAX(0,B2-C2))')
  assert len(z)==2 and z[1][0]=='IF('+cond+',"",B2-C2)' and z[1][4]==['NOT('+cond+')']
 assert len(a.parse('IFERROR(MAX(0,B2-C2),0)'))==2
 assert not a.parse('IF(A2="","",B2)') and not a.parse('IF(A2>0,"yes","no")')
 x.create_sheet('Notes')['A1']='Example MAX(0,X2)'
 s['AA88']='=IF(Z88="","",MAX(999,Z88-Y88))'
 t=evaluate(x);assert t['outside_literal'] and t['background_guards'] and not t['twins'] and t['tier']!='Reject_HardLeak',t
 s['AA88']='=IF(X88="","",MAX(0,Y88-Z88))'
 assert evaluate(x)['twins']
 s['AA88']='=MAX(999,Z88)';s['A9']='Example MAX(0,B2-C2)'
 assert evaluate(x)['literal']
 s['A9']=None;s['B2']="=Notes!B1";assert evaluate(x)['literal']
 w=a.xl.Workbook();s=w.active;s.append(['Daily Capacity','Forecast Demand','Target Stock','Opening Stock','Planned Production'])
 for j in range(2,5):s.append([100,90,10,5,'=MIN(A%d,MAX(0,ROUND(B%d+C%d-D%d,0)))'%(j,j,j,j)])
 w.create_sheet('Guide')['A1']='Plan forecast demand plus target stock less opening stock, capped by daily capacity.'
 assert evaluate(w)['explicit_rules']
 w['Guide']['A1']='General discussion of demand'
 assert not evaluate(w)['explicit_rules']
 d={'a':dict(base=100,low=50,high=150,priority=3,integer=True,semantic='demand')}
 def q(e):
  m=e['a']-107
  return dict(inputs=e,delta=max(0,-m),rows=[[m,0,1]],ok=True)
 assert a.hidden_search(q,d,['a'],[],collections.Counter())['inputs']=={'a':107}
 g={k:dict(d["a"],base=b,high=200) for k,b in zip("abc",[110,130,150])}
 assert a.legal_hidden(dict(a=121,b=143,c=165),g,[list(g)]) and not a.legal_hidden(dict(a=121,b=143,c=164),g,[list(g)])
 z=a.hidden_search(lambda e:dict(inputs=e,delta=max(0,120-e.get("a",0)),rows=[[1,0,1]],ok=True),g,[],[list(g)],collections.Counter())
 assert z["inputs"]==dict(a=121,b=143,c=165)
 assert not a.legal_hidden({'a':113},d,[]) and not a.legal_hidden({'a':100.1},d,[])
 for tag in ['switch','actuals','historical','date','identifier','sequence']:
  assert not a.legal_hidden({'a':101},{'a':dict(d['a'],semantic=tag)},[])
 assert a.naturalness('mixed_branch')=='mixed_branch_ablation' and not a.uniform({'S!A2':'=0','S!A3':'=B3'})
 assert a.unsafe({'X':0},{'X':-1}) and not a.ladder(1,2,2)
 rows=devrows();audit=static_audit(rows)
 for z in ['A21',rows[0]['id'],rows[1]['sha256'],Path(rows[2]['path']).name]:
  try:static_audit(rows,ENGINE.read_text()+'\nflag='+repr(z))
  except AssertionError:continue
  raise ValueError('missed hardcode')
 return dict(utc=utc(),engine=sha(ENGINE),audit=audit,flips=True,new_calls=0)
if __name__=='__main__':
 t=run();print(t);write(D/'tests.json',t)
