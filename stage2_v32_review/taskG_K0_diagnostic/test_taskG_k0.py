from pathlib import Path
import hashlib, json, re, shutil, tempfile, csv
import openpyxl
from zipfile import ZipFile

BASE=Path('./stage2_deepening/v31_3_frozen_dev24/frozen_dev24')
OUT=Path(__file__).resolve().parent
SLOTS=[('dev_01','B','4a5c50022839c68e803d','3146fd5618a9332cdd2d'),('dev_01','Astar','e0843270ba61e17794f7','3691e72890a9634a1f7a'),('dev_02','B','ca43be170ba98c95b045','e9ab0cb9cdc9b9961308'),('dev_02','Astar','59cceb1e4d17139c540c','7700c575a273e0a25f42'),('dev_04','B','44b942a7738325126d47','08c57bc1ebde7dd935f9'),('dev_04','Astar','4bbfa04816ce400427c7','bacfb136a8c1a16e1e42')]

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def score(baseline, workbook, decision, target):
    b=Path(baseline); w=Path(workbook)
    try:
        d=json.loads(Path(decision).read_text())
        if set(d)!={'action','first_cell','evidence'} or not isinstance(d['evidence'],list): return False,'malformed_decision'
        with ZipFile(w) as z:
            if '[Content_Types].xml' not in z.namelist(): return False,'not_xlsx'
        # K0 is healthy: only a no-change declaration and byte-identical delivery pass.
        if d['action']!='preserve' or d['first_cell'] is not None: return False,'wrong_decision'
        if sha(b)!=sha(w): return False,'workbook_changed'
        return True,'pass'
    except Exception: return False,'invalid_delivery'

def mutate(source,dest,cell,change_target=False):
    wb=openpyxl.load_workbook(source)
    sh,addr=cell.rsplit('!',1); ws=wb[sh]
    if change_target:
        ws[addr]='=1+1'
    else:
        addr2='A1' if addr!='A1' else 'B1'; ws[addr2]='K0 synthetic non-target mutation'
    wb.save(dest); wb.close()

def run():
    manifest=[]; rows=[]
    for fam,variant,kid,hid in SLOTS:
        kp=BASE/'public'/kid; hp=BASE/'public'/hid
        prompt=(kp/'prompt.txt').read_text(); target=prompt.rsplit('Inspect this location: ',1)[1].strip().rstrip('.')
        key=json.loads((BASE/'private'/fam/variant/'key.json').read_text())
        assert key['target']==target,(fam,variant,target,key['target'])
        assert (hp/'input.xlsx').is_file() and (kp/'input.xlsx').is_file()
        wb=openpyxl.load_workbook(hp/'input.xlsx',read_only=True,data_only=False)
        sh,addr=target.rsplit('!',1); assert wb[sh][addr].value==key['formula'],(fam,variant,wb[sh][addr].value,key['formula']); wb.close()
        dest=OUT/'packages'/fam/variant; dest.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(hp/'input.xlsx',dest/'K0.xlsx'); (dest/'K0_prompt.txt').write_bytes((kp/'prompt.txt').read_bytes())
        meta={'condition':'K0','family':fam,'variant':variant,'workbook':'K0.xlsx','prompt':'K0_prompt.txt','target':target}
        (dest/'public_manifest.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n')
        assert sha(dest/'K0.xlsx')==sha(hp/'input.xlsx')
        assert (dest/'K0_prompt.txt').read_bytes()==(kp/'prompt.txt').read_bytes()
        manifest.append({**meta,'K_public_id':kid,'H_public_id':hid,'K0_sha256':sha(dest/'K0.xlsx'),'K_prompt_sha256':sha(dest/'K0_prompt.txt')})
        baseline=dest/'K0.xlsx'
        with tempfile.TemporaryDirectory(prefix='taskg_') as td:
            td=Path(td)
            # Good no-change delivery
            good=td/'unchanged.xlsx'; shutil.copyfile(baseline,good)
            dec=td/'decision.json'; dec.write_text(json.dumps({'action':'preserve','first_cell':None,'evidence':['Workbook is healthy; left unchanged.']}))
            cases=[('correct_no_change',good,dec,True)]
            # Bad target modification, including an equivalent-value formula rewrite.
            bad=td/'bad_target.xlsx'; mutate(baseline,bad,target,True)
            dec2=td/'repair_claim.json'; dec2.write_text(json.dumps({'action':'repair','first_cell':target,'evidence':['synthetic negative control']}))
            cases.append(('target_mutation',bad,dec2,False))
            # unchanged bytes with a false claim of repair
            false=td/'false_claim.json'; false.write_text(json.dumps({'action':'repair','first_cell':target,'evidence':['synthetic false claim']}))
            cases.append(('false_modified_claim',good,false,False))
            other=td/'bad_other.xlsx'; mutate(baseline,other,target,False)
            cases.append(('non_target_mutation',other,dec,False))
            for name,book,dfile,expected in cases:
                got,reason=score(baseline,book,dfile,target); assert got==expected,(fam,variant,name,got,reason)
                rows.append({'family':fam,'variant':variant,'case':name,'expected_pass':expected,'actual_pass':got,'reason':reason})
    (OUT/'k0_slot_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    with (OUT/'synthetic_controls.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
    # Scan delivered public artifacts for credential-like strings and accidental private-key artifacts.
    credential=re.compile(r'(?i)(api[_-]?key|secret|password|bearer\s+[A-Za-z0-9._-]{12,})')
    scanned=0; findings=[]
    for p in (OUT/'packages').rglob('*'):
        if p.is_file():
            scanned+=1
            if p.suffix in ('.json','.txt') and credential.search(p.read_text(errors='ignore')): findings.append(str(p))
    assert not findings,findings
    # private key material and mapping never enter public packages; manifest with IDs is outside packages.
    assert all(p.name!='key.json' for p in (OUT/'packages').rglob('*') if p.is_file())
    stats={'slots':6,'controls':24,'passed_expectations':24,'credential_files_scanned':scanned,'credential_findings':0,'model_calls':0,'lo_calls':0,'xml_shortcuts':0}
    (OUT/'taskG_K0_results.json').write_text(json.dumps({'stats':stats,'mapping':manifest,'controls':rows},ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(stats))
if __name__=='__main__': run()
