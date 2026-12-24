from pathlib import Path
import csv,json,os,hashlib,sys
D=Path(__file__).resolve().parent
root=D.parents[1]
B=root/'v32_3_mainline_e2e/p0_2_coldstart_subpool_rights'
baseline=json.loads((root/'v32_wave1/taskD_statistics_and_registry/sealed_hashes_before.json').read_text())
def guard(event,args):
 if event=='open' and (str(args[0]) in baseline or str(args[0]).lower().endswith(('.xlsx','.xls','.xlsm','.xlsb'))):raise PermissionError('sealed')
sys.addaudithook(guard)
rows={r['candidate_id']:r for r in csv.DictReader((B/'subpool_rights_22_detailed.csv').open(encoding='utf-8-sig')) if r['tier']=='Tier 2'}
ev={x['candidate_id']:x for x in json.loads((B/'raw_audit_evidence.json').read_text())}
def snapshot():
 result={}
 for p,h in baseline.items():
  s=os.stat(p)
  result[hashlib.sha256(str(Path(p).relative_to(root)).encode()).hexdigest()]=[h,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_atime_ns,s.st_mode,s.st_ino]
 assert len(result)==222
 return result
def save(n,x): (D/n).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def size(i):
 h=rows[i]['sealed_sha256']
 a={os.path.getsize(p) for p,v in baseline.items() if v==h}
 assert len(a)==1
 return a.pop()
