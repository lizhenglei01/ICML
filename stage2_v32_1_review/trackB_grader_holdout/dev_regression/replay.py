"""Usage: python verify_F.py stage2_v32_review. Local LO, no real workbook or model."""
import io,json,sys,shutil,subprocess,re,math,itertools,tempfile,hashlib
from pathlib import Path
from openpyxl import Workbook,load_workbook
from openpyxl.formula.translate import Translator
assert __debug__
folder=Path(sys.argv[1])/'taskF_grader_generalization'
J=lambda p:json.loads((folder/p).read_text())
manifest=folder/'frozen_challenge_manifest.json'
items=J(manifest.name)['items'];results=J('first_run_results.json')
assert len(items)==48 and hashlib.sha256(manifest.read_bytes()).hexdigest()==results['manifest']
orig={r['id']:r for r in results['records']}
stress=J('fixed_v32_experiment/results.json')
post={r['id']:r for r in stress['records']}
books={'margin':(32,8),'contract':(64,16),'allocation':(96,24)}
assert set(orig)==set(post)=={t['id'] for t in items}
for i in items:
    for f in [i['formula'],i['gold']]:
        assert re.fullmatch(r'=[0-9 .,+*/^()><A-Z-]+',f)
        assert not set(re.findall('[A-Z]+',f))-{'ABS','ROUND','IF','A','B','SUM','MOD'}
# Four development counterexamples outside the release. Apply the existing probes verbatim.
addon=[('second_input_round','=A2+ROUND(B2,0)', (32,8.25)),
       ('second_input_cap','=A2+MIN(B2,10)',(32,12)),
       ('joint_positive','=A2+B2+IF(AND(A2>32,B2>8),1,0)',(33,9)),
       ('local_floor','=MAX(A2,0)+B2-IF(A2<0,-A2,0)+IF(AND(A2>0,A2<20),1,0)',(10,8))]
items+= [dict(id='new_'+k,structure='margin',label='FAIL',formula=f,gold='=A2+B2',witness={'Fin!A2':q[0],'Fin!B2':q[1]}) for k,f,q in addon]
w=Workbook();s=w.active;s.append(['x','y','candidate','reference','candidate child','reference child'])
cases={}
for i in items:
    key=i['id'];a,b=books[i['structure']]
    probes=[(a,b),(a-1,b),(a+1,b),(a,b-1),(a,b+1),(-a-.25,b+1),(4*a,b),tuple(i['witness'][t] for t in ('Fin!A2','Fin!B2'))]
    cases[key]=[]
    for x,y in probes:
        n=s.max_row+1
        def move(f):return Translator(f,origin='C2').translate_formula('C'+str(n))
        s.append([x,y,move(i['formula']),move(i['gold']),'=C%d*3'%n,'=D%d*3'%n])
        cases[key].append(n)
lo=shutil.which('libreoffice') or shutil.which('soffice')
assert lo
with tempfile.TemporaryDirectory(dir=Path.cwd()) as td:
    root=Path(td);out=root/'out';out.mkdir()
    src=root/'f.xlsx';w.save(src)
    import fcntl
    lock=open("/tmp/icml_v32_lo.lock","a")
    fcntl.flock(lock,fcntl.LOCK_EX)
    version=subprocess.check_output([lo,'--version'],text=True).strip()
    subprocess.run([lo,'-env:UserInstallation='+(root/'prof').as_uri(),'--headless','--convert-to','xlsx','--outdir',str(out),str(src)],check=True,stdout=subprocess.PIPE,timeout=120)
    lock.close()
    ws=load_workbook(out/'f.xlsx',data_only=True).active
data={};exact=lambda x,y: type(x) in (int,float) and type(y) in (int,float) and math.isfinite(x) and math.isfinite(y) and abs(x-y)<=1e-10
for i in items:
    key=i['id'];view=[tuple(c.value for c in ws[n]) for n in cases[key]]
    assert all(all(type(v) in (int,float) and math.isfinite(v) for v in row) for row in view)
    matches=[exact(c,d) and exact(e,f) for x,y,c,d,e,f in view]
    assert matches[0] and matches[7]==(i['label']=='PASS')
    accepted=all(matches[:5]);extra=all(matches[:7])
    data[key]={'label':i['label'],'primary':accepted,'extended':extra,'matches':matches,'witness':view[-1]}
    if key not in orig:continue
    row=orig[key];g=row['grade']
    assert accepted==g['primary_pass']==g['dual_pass'] and extra==post[key]['pass']
    for block in ['r_evidence','dual_evidence']:
        assert len(g[block])==4
        for j,p in enumerate(g[block],1):
            x,y,c,d,e,f=view[j]
            assert p['after']==(x if p['address']=='Fin!A2' else y)
            for k,n in [('Fin!C2',2),('Fin!D2',4)]:
                assert exact(p['observed'][k],view[j][n]) and exact(p['expected'][k],view[j][n+1])
                assert exact(row['witness'][k],view[7][n])
    for j,(q,hs) in enumerate(zip(post[key]['queries'],post[key]['hashes'],strict=True),5):
        x,y,c,d,e,f=view[j]
        assert x==q['Fin!A2'] and y==q.get('Fin!B2',books[i['structure']][1])
        for k,n in [('Fin!C2',2),('Fin!D2',4)]:
            assert all(exact(stress['values'][h][k],view[j][n+t]) for t,h in enumerate(hs))
summary={'LO':version,'rows':ws.max_row-1,'manifest_cases':len(orig),'additional_development_examples':len(addon)}
for k in ('primary','extended'):
    summary[k]={'false_accepted':sum(data[t][k] for t in orig if data[t]['label']=='FAIL'),'false_rejected':sum(not data[t][k] for t in orig if data[t]['label']=='PASS'),'additional_counterexamples_passed':sum(data[t][k] for t in data if t not in orig)}
# Route the generated cases through the bundled grade(), supplying only LO results
# at its requested coordinates, rather than interpreting an answer flag.
sys.path.insert(0,str((folder.parent.parent/'v31_unified_live_runner').resolve()))
import v31_grade_and_stats as vg
class Results:
    def __init__(self,i):
        self.i=i
        self.points={}
        for n in cases[i['id']]:
            x,y,c,d,e,f=[cell.value for cell in ws[n]]
            self.points[x,y]={'Fin!A2':x,'Fin!B2':y,'Fin!C2':c,'Fin!D2':e}
    def run(self,bs):
        res=[]
        for b in bs:
            z=load_workbook(io.BytesIO(b)).active
            assert z['C2'].value==self.i['formula'] and z['D2'].value=='=C2*3'
            res.append(self.points[z['A2'].value,z['B2'].value])
        return res
counts=0
with tempfile.TemporaryDirectory(dir=Path.cwd()) as td:
    t=Path(td)
    for i in items:
        key=i['id'];d=t/'slots'/key;out=d/'first_submission';wd=d/'workdir'
        out.mkdir(parents=True);wd.mkdir()
        z=Workbook();tab=z.active;tab.title='Fin';a,b=books[i['structure']]
        tab.append(['A','B','total','triple']);tab.append([a,b,None,'=C2*3'])
        z.save(wd/'workbook.xlsx');(wd/'prompt.txt').write_text('Fill Fin!C2 with a live formula.')
        tab['C2']=i['formula'];z.save(out/'output.xlsx')
        vg.dump(out/'decision.json',dict(action='fill',first_cell='Fin!C2',evidence=['Synthetic']))
        kp=d/'key.json';dg='Fin!D2';target='Fin!C2'
        truth=[{target:ws['D'+str(n)].value,dg:ws['F'+str(n)].value} for n in cases[key][:5]]
        probes=[{k:v+delta} for k,v in [('Fin!A2',a),('Fin!B2',b)] for delta in [-1,1]]
        vg.dump(kp,dict(target=target,formula=i['gold'],probes=probes,reference=truth,downstream=[dg],allowed={'C':[target]}))
        rec=dict(slot_id=key,status='completed',arm='C',key_path=str(kp),key_hash=vg.sha(kp),provider='mock',input_hash=vg.sha(wd/'workbook.xlsx'),prompt_hash=vg.sha(wd/'prompt.txt'),first_submission={f.name:vg.sha(f) for f in out.iterdir()})
        g=vg.grade(t,rec,Results(i))
        assert not g.get('primary_error') and not g.get('dual_error'),(key,g.get('primary_error'),g.get('dual_error'))
        assert g['r_probe_count']==g['dual_probe_count']==4
        assert data[key]['primary']==g['primary_pass']==g['dual_pass'],key
        counts+=1
summary['runner_grades_confirmed']=counts

print(json.dumps(dict(summary=summary,data=data,items=items,extra={k:x for k,x in data.items() if k not in orig}),ensure_ascii=False,indent=2))
