from pathlib import Path
import json,hashlib,re,openpyxl
D=Path('redacted')
for p in sorted(Path('live_slots').glob('*/*/record.json')):
 r=json.loads(p.read_text())
 q=p.parent
 b,t,a=[r[k] for k in ['backend','case','arm']]
 root=Path('pack')/t
 target=json.loads((root/'private/plan.json').read_text())['targets']
 trace=[]
 if b=='codex':
  for l in (q/'stdout').read_text(errors='replace').splitlines():
   try:z=json.loads(l)
   except:continue
   i=z.get('item',{})
   if z.get('type')=='item.completed' and i.get('type')=='command_execution':
    c=i['command']
    trace.append(dict(exit=i.get('exit_code'),operations=[n for n in ('ls','cat','unzip','python','openpyxl','zipfile','xml','formula','save','copy','output.xlsx') if n in c],target_mentions=[x for x in target if x.split('!')[-1] in c]))
 data={k:r[k] for k in ('case','arm','backend','model','input_sha','task_sha','output_sha','elapsed','exit_code','dynamic','reason','probe','cell') if k in r}
 data['commands']=trace
 if r['output_sha']:
  out=q/'output.xlsx'
  assert hashlib.sha256(out.read_bytes()).hexdigest()==r['output_sha']
  def cells(f):
   return {s.title+'!'+c.coordinate:str(vars(c.value)) if hasattr(c.value,"__dict__") else str(c.value) for s in openpyxl.load_workbook(f) for c in s._cells.values() if c.value is not None}
  before=cells(root/'isolated'/a/'input.xlsx');after=cells(out)
  data['changes']={k:after.get(k) if re.fullmatch(r'=[\w., !()+*/^$:\-]+',after.get(k,'')) else '[other]' for k in sorted(before.keys()|after.keys()) if before.get(k)!=after.get(k)}
  data['untouched_targets']=[k for k in target if k not in data['changes']]
 print(t,a,b,r['reason'],len(trace),str(data.get('changes'))[:250])
 if r['reason'] not in ('startup','grading'):(D/f'{t}_{a}_{b}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
