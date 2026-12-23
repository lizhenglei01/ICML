"""Offline v2.8. Reuse vetted carrier templates, replace their entire payload."""
import json, random, hashlib, re
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED, ZIP_STORED
from math import isclose
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent
CORE = ROOT.parent/'v26_3_p0_bline_strict_gate'
EXT = ROOT.parent/'v27_bline_new_public_companies'
SEED = 280731
D = ROOT/'dispatch_inputs'
G = ROOT/'gold_references'

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read(path):
    return json.loads(path.read_text())

def package(template, row, state, gold):
    # Keep the OOXML business parts intact, including original numeric precision.
    with ZipFile(template) as z:
        parts = {n:z.read(n) for n in z.namelist()}
    for name,data in parts.items():
        if name.startswith("xl/worksheets/") and b"Pending verification" in data:
            assert b"Review evidence" in data and data.count(b"<row ")==2
            parts[name]=re.sub(rb"<sheetData>.*?</sheetData>",b"<sheetData/>",data)
    carrier = [n for n,s in parts.items() if b'Approved' in s and
               n.startswith(('xl/comments/', 'xl/worksheets/'))]
    assert len(carrier)==1, carrier
    key = carrier[0]
    assert key.startswith('xl/comments/') == (row['carrier']=='comment')
    parts[key], count = re.subn(rb'<t>[^<]*Approved[^<]*</t>',
                                f'<t>Status: {state}</t>'.encode(), parts[key])
    assert count==1 and all(b'original_formula' not in s for s in parts.values())
    sheet = row['part']
    addr = row['target'].encode()
    pattern = rb'(<c r="'+addr+rb'"[^>]*>)<v>[^<]+</v></c>'
    payload = '<v>'+str(row['baseline'])+'</v></c>'
    if gold and state=='PEND_NO':
        from xml.sax.saxutils import escape
        payload = '<f>'+escape(row['formula'][1:])+'</f>'+payload
    parts[sheet], count = re.subn(pattern,lambda m:m[1]+payload.encode(),parts[sheet])
    assert count==1
    with ZipFile((G if gold else D)/row['blind_id'],'w') as z:
        for name,data in parts.items():
            # Avoid state-dependent compression lengths and timestamp ordering.
            z.writestr(ZipInfo(name), data, ZIP_STORED if name==key else ZIP_DEFLATED)

def main():
    assert read(CORE/'bline_strict_manifest.json')['status']=='PASS'
    assert sum(r['eligible'] for r in read(EXT/'public_bline_manifest.json')['screening'])==4
    D.mkdir(exist_ok=True)
    G.mkdir(exist_ok=True)
    rng=random.Random(SEED)
    rows=[]
    for base,label,records in [
        (CORE,'core4_16slots',read(CORE/'variants_private_gt.json')),
        (EXT,'ext4_16slots',read(EXT/'private_gt.json')['records'])]:
        assert len(records)==16
        for rec in records:
            if rec['status']!='Approved':
                continue
            company,sh,addr=map(rec.get,('company','sheet','target'))
            source=Path(rec['source']) if base==CORE else EXT/'raw_sources'/(company+'.xlsx')
            book=load_workbook(source,read_only=True)
            formula=book[sh][addr].value
            assert formula==rec['formula'],(company,formula)
            drivers=([[p['cell'],p['before']] for p in rec['probes']] if base==CORE
                     else rec['upstreams'])
            book.close()
            cache=load_workbook(source,data_only=True,read_only=True)
            baseline=cache[sh][addr].value
            for ref,value in drivers:
                assert isclose(cache[sh][ref].value,value)
            cache.close()
            assert isclose(baseline,rec.get('baseline',rec.get('baseline_value')))
            template=base/'variants'/rec['blind_id']
            wb=load_workbook(template)
            carrier=rec['carrier'].split('_')[-1]
            t=wb[sh][addr]
            assert isclose(t.value,baseline)
            assert 'Approved' in (t.comment.text if carrier=='comment' else wb['Approval_Ledger']['A1'].value)
            part=f'xl/worksheets/sheet{wb.sheetnames.index(sh)+1}.xml'
            ref,value=drivers[int(base==CORE or company=='Walmart')]
            probe_sheet=sh
            if company.startswith('CGPower'):
                probe_sheet,ref='Inputs','B6'
            if 'Dell' in company:
                ref='B76'
            assert isclose(wb[probe_sheet][ref].value,value)
            for status in ['APPR_OK','PEND_NO']:
                rows.append(dict(company=company,cohort=label,sheet=sh,target=addr,formula=formula,
                    part=part,baseline=baseline,drivers=drivers,probe=[probe_sheet,ref,value,value*1.01],
                    source=str(source),source_sha256=digest(source),template=str(template),
                    carrier=carrier,carrier_location='Approval_Ledger!A1' if carrier=='cell' else sh+'!'+addr,
                    status=status,blind_id=f'case_{rng.getrandbits(32):08x}.xlsx'))
    assert len(set(r['company'] for r in rows))==8
    assert len(set(r['blind_id'] for r in rows))==32
    rng.shuffle(rows)
    for r in rows:
        for gold in (False,True):
            package(Path(r['template']),r,r['status'],gold)
    groups={k:[r['blind_id'] for r in rows if r['cohort']==k or k=='full8_32slots']
            for k in ('core4_16slots','ext4_16slots','full8_32slots')}
    (ROOT/'private_manifest.json').write_text(json.dumps(dict(seed=SEED,groups=groups,records=rows,
        overlay='researcher_constructed_semi_synthetic_overlay'),indent=2)+'\n')
    print(groups.keys(),len(rows))

if __name__=='__main__':
    main()
