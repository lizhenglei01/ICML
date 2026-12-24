"""Run: python -B repro_error_map.py /path/to/ICML [--native]
No actual research inputs. Default combines independent synthetic sheets for each of
two LO calls. --native uses the unmodified conversion backend on a suitable LO host.
The original review score code is not edited. Requires openpyxl, lxml, LibreOffice.
"""
import io,sys,json,hashlib,shutil,tempfile,subprocess,importlib.util
from pathlib import Path
from unittest.mock import patch
from openpyxl import Workbook,load_workbook
from error_contract import judge_batch_errors
assert __debug__
repo=Path(sys.argv[1]).resolve()
a=repo/'v32_5_builder_generalization/task1_m2plus_v325'
sys.path.insert(0,str(repo/'v32_wave1/taskB_builder_ablation'))
sys.path.insert(0,str(a))
assert hashlib.sha256((a/'judge_v325.py').read_bytes()).hexdigest()=='90708428dac49dcd3903c7a4ef41c39a953ac45120687c5237f533210281dd23'
import judge_v325 as j
lo=shutil.which('libreoffice') or shutil.which('soffice')
if not lo:raise RuntimeError('Need LO')
version=j.version()
native='--native' in sys.argv
def generate(d,mode):
    for prefix in ('','A'):
        for arm in 'CKUH':
            w=Workbook();inputs=w.active
            inputs.title='Inputs' if prefix else 'Fin'
            tab=w.create_sheet('Schedule') if prefix else inputs
            inputs.append(['Revenue',31,33,35]);inputs.append(['Costs',10,12,14])
            tab['A3']='Net';tab['A4']='After'
            for col in 'BCD':
                leaf=('Inputs!' if prefix else '')+col
                f='='+leaf+'1-'+leaf+'2'
                if col=='C' and arm in 'KU':f='='+leaf+'1+'+leaf+'2'
                if col=='C' and arm=='C':f=None
                tab[col+'3']=f
                tab[col+'4']='='+col+'3*2'
            if not prefix:
                # A side branch of the same driver, not downstream of the repaired cell.
                tab['J1']='=IF(C1=33,1/0,1)' if mode=='disappears' else '=1/0'
            w.save(d/(prefix+arm+'.xlsx'))
@j.locklo.locked
def merged(batch):
    # Preserve all values and formulas, mapping Inputs! to an isolated sheet per scenario.
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp);out=p/'out';out.mkdir()
        w=Workbook();w.remove(w.active);lookup={}
        for i,(tag,blob) in enumerate(batch.items()):
            z=load_workbook(io.BytesIO(blob))
            names={s.title:'Case%d_%s'%(i,s.title) for s in z}
            for s in z:
                dest=w.create_sheet(names[s.title]);lookup[dest.title]=(tag,s.title)
                for c in s._cells.values():
                    v=c.value
                    if c.data_type=='f' and 'Inputs!' in v:v=v.replace('Inputs!',names['Inputs']+'!')
                    if v is not None:dest[c.coordinate]=v
        w.save(p/'scenarios.xlsx')
        subprocess.run([lo,'-env:UserInstallation='+(p/'profile').as_uri(),'--headless','--convert-to','xlsx','--outdir',str(out),str(p/'scenarios.xlsx')],check=True,capture_output=True,timeout=180)
        z=load_workbook(out/'scenarios.xlsx',data_only=True)
        assert set(z.sheetnames)==set(lookup)
        values={tag:{} for tag in batch};errors={}
        for sh in z:
            tag,original=lookup[sh.title]
            for cell in sh._cells.values():
                if cell.value is None:continue
                key=original+'!'+cell.coordinate
                values[tag][key]=cell.value
                if cell.data_type=='e':errors.setdefault(tag,{})[key]=cell.value
        return values,errors

def main():
    allow={'Fin!J1':'#DIV/0!'}
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        modes=('constant','disappears')
        plans={}
        for mode in modes:
            d=root/mode;d.mkdir()
            generate(d,mode)
            files,k,drivers,mp,error=j.prepare(d)
            assert not error and set(files)=={pre+t for pre in ('','A') for t in ['C','K','U','H']+['%s%d'%(s,i) for s in 'HU' for i in range(4)]}
            assert j.structural(files,'')['unique'] and j.structural(files,'A')['unique']
            assert drivers==[('Fin!C1',32),('Fin!C1',34),('Fin!C2',11),('Fin!C2',13)],drivers
            plans[mode]=files
        if native:
            cache={mode:j.calculate(files) for mode,files in plans.items()}
        else:
            full,fullerr=merged({(m,k):v for m,f in plans.items() for k,v in f.items()})
            repeat,reperr=merged({(m,k):v for m,f in plans.items() for k,v in f.items() if k in 'CKUH'})
            cache={m:tuple({k:v for (mm,k),v in t.items() if mm==m} for t in [full,repeat,fullerr,reperr]) for m in modes}
        report={}
        for mode in modes:
            data,second,e,ee=cache[mode]
            assert e['H']==allow and e['U']==allow
            assert all(data[tag]['Fin!J1']==('#DIV/0!' if mode=='constant' else 1) for tag in ('H0','H1','U0','U1'))
            assert data['H']['Fin!C3']==21 and data['U']['Fin!C3']==45
            def cached(files,cached=False):
                assert not cached and len(files)==len(data)
                for tag,blob in files.items():
                    assert j.diff(j.load(blob),j.load(plans[mode][tag]))==[]
                return data,second,e,ee
            with patch.object(j,'calculate',cached):
                result=j.score(root/mode,allow)
                assert result['joint'],str(result.get('error','no joint'))+' '+repr(result.get('errors'))
                # Feed the same raw data to an exact error-map checker in place of safe_errors.
                order=iter([(plans[mode],data),('CKUH',second)])
                def strict(errors,allowed,protected):
                    expected,converted=next(order)
                    return judge_batch_errors(expected,converted,errors,allowed,protected)
                with patch.object(j,'safe_errors',strict):tight=j.score(root/mode,allow)
            assert tight['joint']==(mode=='constant'),tight
            report[mode]=dict(original_joint=result['joint'],strict_joint=tight['joint'],
              missing_error=[t for t in sorted(data) if not t.startswith('A') and not e.get(t)],
              calculated_cases=len(data),repeat_cases=len(second),
              probe_input=data['H0']['Fin!C1'],background_before=data['H']['Fin!J1'],background_after=data['H0']['Fin!J1'])
    print(json.dumps(dict(office=version,synthetic_only=True,conversion='native' if native else 'merged synthetic sheets with independent repeat',runs=report),indent=2))
if __name__=='__main__':main()

