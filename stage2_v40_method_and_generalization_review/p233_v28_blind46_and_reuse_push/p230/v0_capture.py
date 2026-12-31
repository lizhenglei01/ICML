"""Fresh local V0 comparison for P225 only. Keep the blank mask, never export grids."""
from start import *
def p225_files(x):
 base=P/x['relative_dir']
 d=read(base.parent/'diagnostics.json')
 assert d['sha256']==base.parent.name
 r,=[r for r in d['blocks'] if r.get('package')==x['package']]
 return d,r,base/'frozen_inputs/V0_Hidden/input.xlsx',base/'private/V0_Hidden/gold.xlsx'
def ident(x):return x['id']+'_'+x['package']
def all_formulas(w):
 return {s.title+'!'+c.coordinate:c.value if isinstance(c.value,str) else c.value.text for s in w for c in s._cells.values() if c.data_type=='f'}
def capture(x):
 a=engine()
 d,r,i,g=p225_files(x)
 with a.Calc() as c:
  start=now()
  grid=c.grid(i.read_bytes(),d['boxes'])
  assert c.grid(g.read_bytes(),d['boxes'])==grid
  h=a.sha(json.dumps(grid,sort_keys=True).encode())
  probe=r['probes']['V0_Hidden']
  assert probe['grid_G']==probe['grid_F']==h
  f=all_formulas(a.book(i.read_bytes()))
  blanks=sorted(k for k in f if grid.get(k) in ('',None))
  return ident(x),dict(start=start,finish=now(),bridge_pid=c.p.pid,input_sha256=sha(i),gold_sha256=sha(g),grid_sha256=h,blank_formula_cells=blanks,zero_formula_cells=sorted(k for k in f if grid.get(k)==0),formula_values_sha256=a.sha(json.dumps({k:grid.get(k) for k in f},sort_keys=True).encode()))
if __name__=='__main__':
 assert subprocess.check_output(['libreoffice','--version'],text=True).strip()==read(D/'precommit.json')['libreoffice']
 with ProcessPoolExecutor(4) as pool:
  xs=read(P/'qualified_packages.json')['packages']
  masks=D/'p225_v0_masks.json'
  if not masks.exists():save(masks,dict(pool.map(capture,xs)))
  else:
   extended=[x for x in xs if len(all_formulas(engine().book(p225_files(x)[2].read_bytes())))>p225_files(x)[0]['formulas']]
   save(D/'p225_array_masks.json',dict(pool.map(capture,extended)))
