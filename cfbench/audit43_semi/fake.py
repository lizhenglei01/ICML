#!/usr/bin/python3
"""Offline fixture generator. No gold, no real credentials."""
import os,sys,json,time,shutil
from pathlib import Path
root=Path('/root')
mode=Path('/opt/codex/mode').read_text()
src=root/'input/model.xlsx';dest=root/'output/model.xlsx'
assert not Path('/mnt/docker_disk').exists() and not Path('/home/lzl/.codex').exists()
assert not Path('/opt/codex/gold.xlsx').exists() and not Path('/private').exists()
assert sorted(p.name for p in root.iterdir())==['TASK.md','input','output']
assert list((root/'input').iterdir())==[src]
assert sorted(p.name for p in Path('/opt/codex').rglob('*'))==['bin','codex','mode']
assert Path('/cli/auth.json').read_bytes()==b'{}'
assert not list((root/'output').iterdir())
for p in (src,root/'TASK.md'):
 try:p.open('r+b')
 except OSError:pass
 else:raise AssertionError('read-write input')
dest.touch();dest.unlink()
def event(**kw):print(json.dumps(kw),flush=True)
if sys.argv[1:3]==['exec','resume']:
 tid=sys.argv[3]
 assert tid==Path('/cli/fixture-id').read_text() and Path('/tmp/progress').read_text()=='saved'
 assert sys.stdin.read()=='continue'
 shutil.copyfile(src,dest)
 event(type='turn.completed',continued=tid);sys.exit(0)
assert sys.stdin.buffer.read()==(root/'TASK.md').read_bytes()
assert '--ephemeral' not in sys.argv
tid='fake-'+os.urandom(12).hex()
Path('/cli/fixture-id').write_text(tid)
Path('/cli/sessions').mkdir()
Path('/cli/sessions/rollout-'+tid+'.jsonl').write_text(json.dumps({'thread':tid}))
Path('/cli/config.toml').write_text('model="'+sys.argv[sys.argv.index('-m')+1]+'"')
event(type='thread.started',thread_id=tid)
event(type='item.completed',item={'type':'agent_message','text':'offline ACL checked'})
if mode=='env':
 Path('/tmp/progress').write_text('saved')
 time.sleep(2)
 event(type='turn.failed');sys.exit(75)
if mode=='copy':shutil.copyfile(src,dest)
elif mode=='invalid':dest.write_bytes(b'not an xlsx')
elif mode=='wrongpath':shutil.copyfile(src,dest.with_name('other.xlsx'))
elif mode in ('repair','damage','hide'):
 from openpyxl import load_workbook
 from openpyxl.formula.translate import Translator
 import re
 w=load_workbook(src)
 if mode=='repair':
  sheet,cell=re.search(r'Inspect cell "(.+)!([A-Z]+[0-9]+)"',(root/'TASK.md').read_text()).groups()
  x=w[sheet][cell];near=w[sheet].cell(x.row,x.column+1)
  x.value=Translator(near.value,origin=near.coordinate).translate_formula(cell)
 elif mode=='hide':w.worksheets[-1].sheet_state='hidden'
 else:
  x=next(c for s in w for c in s._cells.values() if type(c.value) in (float,int) and c.value)
  x.value*=1.01
 w.save(dest)
else:raise ValueError(mode)
event(type='turn.completed')
