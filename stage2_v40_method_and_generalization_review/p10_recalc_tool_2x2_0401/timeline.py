import json,re,csv
from pathlib import Path
R=Path(__file__).resolve().parent
P=R/'private'
def read(n):return json.loads((R/n).read_bytes())
def events(k):
 t=read(P/(k+'.timing.json'))
 lines=(P/(k+'.trace.jsonl')).read_bytes().splitlines()
 assert len(t)==len(lines)
 steps={}
 for sec,line in zip(t,lines):
  e=json.loads(line)
  i=e.get('item',{})
  if i.get('type')!='command_execution':continue
  d=steps.setdefault(i['id'],dict(task_id=k,step=len(steps)+1,start_sec=sec,command=i['command'],end_sec='unknown',exit_code='unknown'))
  if e['type']=='item.completed':
   d.update(end_sec=sec,exit_code=i.get('exit_code'),output=i.get('aggregated_output',''))
 return list(steps.values())
if __name__=='__main__':
 for p in sorted(P.glob('*.trace.jsonl')):
  k=p.name.split('.')[0]
  print(k)
  for d in events(k):
   c,o=d['command'],d.get('output','')
   if re.search('libreoffice|soffice|convert-to',c,re.I) or re.search('convert .* using filter',o):
    print(d['step'],d['exit_code'],[l[:220] for l in c.splitlines() if re.search('libreoffice|soffice|convert-to',l,re.I)][:5], [l[:140] for l in o.splitlines() if re.search('convert |libreoffice|soffice',l,re.I)][:3])
