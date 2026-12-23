"""Run directly with python. All destructive controls use temporary copies."""
from zipfile import ZipFile
import json, re, subprocess, tempfile, itertools
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from math import isclose, isfinite
from openpyxl import load_workbook
from public_parser import parse
from build_bline_dispatch import ROOT,D,G,read,digest

ERRORS={'#REF!', '#DIV/0!', '#VALUE!', '#NAME?', '#N/A', '#NUM!', '#NULL!'}
A,P='APPR_OK','PEND_NO'
def save(w,path):
    for ws in w:
        ws._images=[]
    w.save(path)

def target(w,r):
    return w[r['sheet']][r['target']]

def grade(state,cell,r):
    if state==A:
        return cell.data_type=='n' and cell.value==r['baseline']
    return state==P and cell.data_type=='f' and cell.value==r['formula']

def recalc(args):
    mode,r=args
    name=r['blind_id']
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        source=(D if mode=='dispatch' else G)/name
        if mode=='probe':
            w=load_workbook(source)
            sh,ref,before,after=r['probe']
            assert w[sh][ref].data_type=='n' and isclose(w[sh][ref].value,before)
            w[sh][ref]=after
            source=root/name
            save(w,source)
        out=root/'out'
        out.mkdir()
        result=subprocess.run(['libreoffice','-env:UserInstallation='+(root/'profile').as_uri(),
            '--headless','--convert-to','xlsx','--outdir',str(out),str(source)],
            capture_output=True,text=True,timeout=180)
        assert result.returncode==0 and (out/name).is_file(),(mode,name,result)
        book=load_workbook(out/name,data_only=True)
        errors=[]
        for ws in book:
            for c in ws._cells.values():
                v=c.value
                if c.data_type=='e' or (isinstance(v,str) and (v in ERRORS or v.startswith('Err:'))):
                    errors.append([ws.title,c.coordinate,v])
        assert not errors,(mode,name,errors[:5])
        value=target(book,r).value
        assert isfinite(value)
        return dict(mode=mode,blind_id=name,rc=result.returncode,error_count=len(errors),value=value)

def controls(r):
    name=r['blind_id']
    w=load_workbook(D/name)
    t=target(w,r)
    s=parse(D/name)
    assert s==r['status'] and grade(A,t,r)
    original=grade(s,t,r)
    assert original==(s==A)
    gold=load_workbook(G/name)
    assert parse(G/name)==s and grade(s,target(gold,r),r)
    comment=r['carrier']=='comment'
    carrier=t if comment else w['Approval_Ledger']['A1']
    assert (carrier.comment.text if comment else carrier.value)=='Status: '+s
    assert not comment or 'Approval_Ledger' not in w or w['Approval_Ledger']['A1'].value is None
    flip=P if s==A else A
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'unrelated.xlsx'
        for state in [flip,'UNKNOWN',None]:
            if comment:
                if state is None:
                    carrier.comment=None
                else:
                    carrier.comment.text='Status: '+state
            else:
                carrier.value='Status: '+state if state else None
            if state==flip:
                with ZipFile(D/name) as src, ZipFile(p,"w") as dst:
                    for info in src.infolist():
                        data=src.read(info).replace(("Status: "+s).encode(),("Status: "+flip).encode())
                        dst.writestr(info,data)
            else:
                save(w,p)
            actual=parse(p)
            if state==flip:
                assert actual==flip
                flipped=grade(actual,target(load_workbook(p),r),r)
                assert flipped!=original
            else:
                assert actual=='AMBIGUOUS'
    # Compare all populated business cells, including other comments.
    business={ws.title:{c.coordinate:(c.data_type,c.value,c.comment.text if c.comment else None)
              for c in ws._cells.values() if c.value is not None or c.comment}
              for ws in w if ws.title!='Approval_Ledger'}
    return dict(blind_id=name,parsed=s,noop_pass=original,gold_pass=True,deleted='AMBIGUOUS',
                unknown='AMBIGUOUS',swapped=flip,swapped_pass=flipped),business

def main():
    if not __debug__:
        raise RuntimeError('Run without -O')
    version=subprocess.check_output(['libreoffice','--version'],text=True).strip()
    assert version.startswith('LibreOffice 7.3.7.2 ')
    m=read(ROOT/'private_manifest.json')
    rows=m['records']
    names={r['blind_id'] for r in rows}
    assert len(names)==len(rows)==32 and all(re.fullmatch(r'case_[0-9a-f]{8}\.xlsx',n) for n in names)
    for folder in (D,G):
        assert {p.name for p in folder.iterdir()}==names
    for key,count in [('core4_16slots',16),('ext4_16slots',16),('full8_32slots',32)]:
        assert len(set(m['groups'][key]))==count
        assert set(m['groups'][key])=={r['blind_id'] for r in rows if key=='full8_32slots' or r['cohort']==key}
    companies={r['company'] for r in rows}
    assert len(companies)==8
    for company in companies:
        group=[r for r in rows if r['company']==company]
        assert {(r['status'],r['carrier']) for r in group}==set(itertools.product([A,P],['cell','comment']))
        assert len({r['baseline'] for r in group})==1
        assert digest(Path(group[0]['source']))==group[0]['source_sha256']
        for kind in ('cell','comment'):
            assert len({(D/r['blind_id']).stat().st_size for r in group if r['carrier']==kind})==1
    with ProcessPoolExecutor(6) as pool:
        tests=list(pool.map(controls,rows))
        business={}
        for r,(_,cells) in zip(rows,tests):
            assert business.setdefault(r['company'],cells)==cells,r['company']
        print('32 controls and 8 equivalence groups passed',flush=True)
        runs=[]
        for run in pool.map(recalc,itertools.product(['dispatch','gold','probe'],rows)):
            runs.append(run)
            if len(runs)%8==0:
                print('LO',len(runs),flush=True)
    values={(x['mode'],x['blind_id']):x['value'] for x in runs}
    for r in rows:
        n=r['blind_id']
        before=values['gold',n]
        after=values['probe',n]
        assert isclose(values['dispatch',n],r['baseline'],rel_tol=1e-12)
        assert isclose(before,after,rel_tol=1e-9,abs_tol=1e-12)==(r['status']==A),(r,before,after)
        if r['status']==A:
            assert before==after==values['dispatch',n]
    summary=dict(status='PASS',model_calls=0,version=version,noop_approved_pass=16,
        noop_pending_fail=16,gold_pass=32,parsed=32,deleted_ambiguous=32,unknown_ambiguous=32,
        swapped_flips=32,business_equivalent_groups=8,lo_rc_zero=len(runs),errors=0,
        pending_changed=16,approved_fixed=16)
    for item in runs+[t[0] for t in tests]:
        item['record_index']=m['groups']['full8_32slots'].index(item.pop('blind_id'))
    (ROOT/'bline_dispatch_gate_results.json').write_text(json.dumps(dict(summary=summary,
        controls=[t[0] for t in tests],runs=runs),indent=2)+'\n')
    print(summary)

if __name__=='__main__':
    main()
