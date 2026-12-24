"""python -B check_roundtrip.py REPO [--slot-root .../slots/d51cecd789f92efb6dd7]
No upload. No changes to original submissions. Only use trusted development slots."""
from pathlib import Path
import argparse, sys, json, io, tempfile, zipfile
from openpyxl import Workbook, load_workbook, __version__
assert __debug__
cli=argparse.ArgumentParser(description=__doc__)
cli.add_argument('repo',type=Path)
cli.add_argument('--slot-root',type=Path)
args=cli.parse_args()
sys.path.insert(0,str((args.repo/'stage2_v32_review/taskA_three_family_pilot/runner').resolve()))
import v31_grade_and_stats as vg
def save(wb):
    f=io.BytesIO()
    wb.save(f)
    return f.getvalue()
def diff(old,new):
    return vg.compare(vg.read(old),vg.read(new),[])
def summary(raw,output):
    noedit=save(load_workbook(io.BytesIO(raw)))
    a,b,c=diff(raw,output),diff(raw,noedit),diff(noedit,output)
    p,q=vg.read(raw),vg.read(output)
    small=0
    for k in a['changes']:
        u,v=vg.cell(p,k),vg.cell(q,k)
        if u.data_type==v.data_type=='n' and vg.num(u.value) and vg.num(v.value) and u.value!=v.value and vg.close(u.value,v.value):
            small+=1
            v.value=u.value
    return dict(exact_preserved=a['preserved'],changed=len(a['changes']),small_numeric=small,
        noop_changed=len(b['changes']),same_changed_set=set(a['changes'])==set(b['changes']),
        same_as_noop_under_project_comparator=c['preserved'],
        preserved_after_only_small_numeric_reset=vg.compare(p,q,[])['preserved'])
class Arithmetic:
    """Only for the two synthetic formulas below. Not LibreOffice."""
    def run(self,books):
        result=[]
        for raw in books:
            s=load_workbook(io.BytesIO(raw)).active
            assert s['C2'].value=='=A2+B2' and s['D2'].value=='=C2*3'
            x,y=s['A2'].value,s['B2'].value
            result.append({'Fin!A2':x,'Fin!B2':y,'Fin!C2':x+y,'Fin!D2':(x+y)*3})
        return result
def case(t,arm,control=None):
    slot=arm+(control or '')
    wd=t/'slots'/slot/'workdir'
    out=wd.parent/'first_submission'
    for p in (wd,out): p.mkdir(parents=True)
    wb=Workbook()
    z=wb.active
    z.title='Fin'
    z.append(list('ABCDEFG'))
    z.append([32,8,dict(H='=A2+B2',C=None,K='=A2-B2',U='=A2-B2')[arm],'=C2*3',9001,9002,9003])
    dest=io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(save(wb))) as a,zipfile.ZipFile(dest,'w') as b:
        for k in a.namelist():
            raw=a.read(k)
            if k=='xl/worksheets/sheet1.xml':
                for i in (1,2,3):
                    token=('>900%d</v>'%i).encode()
                    assert raw.count(token)==1
                    raw=raw.replace(token,('>%d.964985220586204</v>'%(11+i)).encode())
            b.writestr(k,raw)
    data=dest.getvalue()
    (wd/'workbook.xlsx').write_bytes(data)
    (wd/'prompt.txt').write_text('Synthetic test')
    wb=load_workbook(io.BytesIO(data))
    if arm!='H':wb.active['C2']='=A2+B2'
    if control=='damage':wb.active['E2']=123
    output=data if control=='copy' else save(wb)
    (out/'output.xlsx').write_bytes(output)
    target,dg='Fin!C2','Fin!D2'
    vg.dump(out/'decision.json',dict(action=dict(H='preserve',K='repair',U='repair',C='fill')[arm],first_cell=None if arm=='H' else target,evidence=['synthetic']))
    kp=wd.parent/'key.json'
    points=[{},*[{k:v+d} for k,v in [('Fin!A2',32),('Fin!B2',8)] for d in (-1,1)]]
    ref=[]
    for pt in points:
        s=pt.get('Fin!A2',32)+pt.get('Fin!B2',8)
        ref.append({target:s,dg:3*s})
    vg.dump(kp,dict(target=target,formula='=A2+B2',probes=points[1:],reference=ref,downstream=[dg],allowed={arm:[] if arm=='H' else [target]}))
    r=dict(slot_id=slot,status='completed',arm=arm,key_path=str(kp),key_hash=vg.sha(kp),provider='mock',input_hash=vg.sha(wd/'workbook.xlsx'),prompt_hash=vg.sha(wd/'prompt.txt'),first_submission={f.name:vg.sha(f) for f in out.iterdir()})
    g=vg.grade(t,r,Arithmetic(),primary_only=True)
    assert not g.get('primary_error'),g.get('primary_error')
    ans=dict(arm=arm,control=control,primary_pass=g['primary_pass'],failure=g['failure_type'],changed=len(g['changes']),outside=len(g['non_target_changes']),tolerated=len(g['tolerated']))
    if arm=='H':ans['diagnostic']=summary(data,output)
    return ans
def verify_slot(folder):
    p=args.repo/'stage2_v32_3_mainline_e2e/mainline_p0_1_dev03_e2e/deidentified_dev03_24_slots.jsonl'
    rows=[json.loads(x) for x in p.read_text().splitlines()]
    row,=[r for r in rows if (r['system'],r['source'],r['arm'])==('codex','B','H')]
    o=folder/'first_submission'
    w=folder/'workdir'
    for path,field in [(w/'workbook.xlsx','input_sha'),(w/'prompt.txt','prompt_sha'),(o/'output.xlsx','output_sha'),(o/'decision.json','decision_sha')]:
        assert vg.sha(path)==row[field],field+' mismatch'
    d=vg.decision(o,{},'H')
    return dict(slot=row['slot'],verified_hashes=4,decision_preserve=d.get('correct',False),diagnostics=summary((w/'workbook.xlsx').read_bytes(),(o/'output.xlsx').read_bytes()))
with tempfile.TemporaryDirectory() as td:
    t=Path(td)
    result=[case(t,a) for a in 'CKUH']+[case(t,'H','copy'),case(t,'H','damage')]
    assert [r['primary_pass'] for r in result]==[True,True,True,False,True,False],result
    assert all(r['outside']==3 for r in result[:4])
    assert result[3]['diagnostic']['small_numeric']==3
    assert not result[5]['diagnostic']['same_as_noop_under_project_comparator']
    print(json.dumps(dict(openpyxl=__version__,synthetic_only=result,original_slot=None if not args.slot_root else verify_slot(args.slot_root)),indent=2))

