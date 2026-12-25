"""V3.6 H precheck. Offline aggregate only. No scores, answer keys or workbook parsing.
Usage: python3 -B check_h_split.py --root REPO --a-zip REVIEW_ARCHIVE
Optional --verify-ids PATH: restricted local text, one original manifest C slot ID per
line for C-14. Checks the SET only. Do not publish this file or its identifiers.
"""
from pathlib import Path
from collections import Counter
import argparse, csv, hashlib, io, json, zipfile

def require(cond,msg):
    if not cond:
        raise ValueError(msg)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def take_manifest(base, path, hash0, n):
    data=(base/path).read_bytes()
    require(digest(data)==hash0,'Manifest version differs. Reconcile before reuse.')
    entries=json.loads(data)['slots']
    rows=[{k:x[k] for k in ['id','family','task','layout','input_sha256','prompt_sha256']}
          for x in entries if x['arm']=='C']
    require(len(rows)==n and len({x['id'] for x in rows})==n,'C roster count/keys invalid')
    require(all(x['prompt_sha256'] and x['input_sha256'] for x in rows),'Missing input or prompt hashes')
    return rows

def key(x):
    return x['input_sha256'],x['prompt_sha256']

def target(x):
    return x['family'],x['task']

def calc(args):
    base=Path(args.root)/'stage2_v351_deepening_review'
    old=take_manifest(base,'P0BD_Bcrop39_Sys2/frozen_sys2_tier2_152_manifest.json',
        'd17a5df01ed9975f3559fef9f6f5985a2c3aeb99745e9c76c8e4b83d8769c226',38)
    new=take_manifest(base,'P0C_Batch78_Extrapolation/frozen_planB_ckuh112_manifest.json',
        '5f0db735561e9e30a2a785dacd29c9af6a4a4e96c8d39554b5019f84caaaa58f',28)
    require({x['family'] for x in new}.isdisjoint({x['family'] for x in old}),'Family labels overlap')
    require(len({x['id'] for x in old+new})==len(old+new),'Slot IDs overlap')
    with zipfile.ZipFile(args.a_zip) as z:
        ids=[r['unit_id'] for r in csv.DictReader(io.StringIO(z.read('review.csv').decode('utf-8-sig')))]
        require(len(ids)==14 and len(set(ids))==14,'Unexpected C-14 roster')
        names=Counter(z.namelist())
        require(all(names[i+'.txt']==1 and names[i+'.xlsx']==1 for i in ids),'Missing/duplicate C-14 files')
        prompts=Counter(digest(z.read(i+'.txt')) for i in ids)
        books=Counter(digest(z.read(i+'.xlsx')) for i in ids)
    # Restrict the match to the original cohort. Avoid guessing a one-to-one
    # mapping for repeated prompts. A whole prompt class must be accounted for.
    development=[x for x in old if x['prompt_sha256'] in prompts]
    require(Counter(x['prompt_sha256'] for x in development)==prompts,
            'Original-cohort prompt multiset not uniquely resolved. Use organizer lineage.')
    if args.verify_ids:
        restricted=[s.strip() for s in Path(args.verify_ids).read_text(encoding='utf-8-sig').splitlines() if s.strip()]
        require(Counter(restricted)==Counter(r['id'] for r in development),'Local C-14 ID set differs. Stop and reconcile.')
    rest=[x for x in old if x not in development]
    dkeys={key(x) for x in development}
    dt={target(x) for x in development}
    df={x['family'] for x in development}
    def profile(rows):
        return dict(slots=len(rows),unique_input_prompt=len(set(map(key,rows))),
                    families=len({x['family'] for x in rows}),targets=len(set(map(target,rows))),
                    slots_with_c14_family=sum(x['family'] in df for x in rows),
                    slots_with_c14_target=sum(target(x) in dt for x in rows),
                    slots_with_c14_input_prompt=sum(key(x) in dkeys for x in rows))
    return dict(method='C14 prompt multiset restricted to original 8-family cohort. Aggregate only.',
                restricted_id_set_confirmed=bool(args.verify_ids),c14_prompt_classes=len(prompts),
                c14_workbook_byte_matches_in_original_manifest=sum((books & Counter(x['input_sha256'] for x in old)).values()),
                all_C=profile(old+new),development=profile(development),remainder=profile(rest+new),
                same_family_other_layout=profile([x for x in rest if target(x) in dt]),
                same_family_other_target=profile([x for x in rest if target(x) not in dt]),
                original_family_remainder=profile(rest),separate_family_cohort=profile(new))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--a-zip',type=Path,required=True)
    p.add_argument('--verify-ids',type=Path)
    print(json.dumps(calc(p.parse_args()),indent=2))
