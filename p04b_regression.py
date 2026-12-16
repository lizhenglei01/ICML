"""Offline-only replay. No trajectory is executed and nothing writes to the input tree."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from copy import deepcopy
import json,sys
from research_archive import git,read,write,digest,verify_inventory
from p04a_grade import score,costs,xml_triplets,separate,DECK
from guidance_material import ensure

BASE='53737c86e7ab2e3ac738fb9479b38eb5e3e8e410'
RUN='p0_4b_trajectory_20261216'

def verify(src,out):
    ensure(src.resolve() not in (out.resolve(),*out.resolve().parents),'source is immutable')
    manifest=json.loads(git('show',BASE+':experiments/p0_4a_effort/manifest.json'))
    pin=manifest['private_archive']['inventory_sha256']
    verify_inventory(src,pin)
    ensure(len(read(src/'inventory.json'))==415 and len(list((src/'trials').glob('*/events.jsonl')))==12,'unexpected corpus')
    return pin

def case(args):
    t,out=args
    src=t.parent.parent
    meta=read(t/'first_delivery_receipt.json')
    root=src/'frozen'/meta['bundle']
    score1=read(t/'layered_evaluation.json')
    diag=read(t/'post/diagnostic.json')['direct_readback']
    # Read Office files again, including 3 no-network Calc runs on isolated copies.
    now=score(t/'first_delivery',root,read(t/'timing.json'))
    checks={}
    for k,row in now['views'].items():
        old=diag['views'][k]
        checks[k]=dict(observed=row['filed']==old['actual'],expected=row['expected']==old['expected'],
            decision=row['decision_ok']==old['decision_matches'],surfaces=row['surfaces']==old['surfaces'],
            sync=row['sync_ok']==old['sync_matches'],same_places=row['places']==score1['views'][k]['places'])
    h=now['hours']
    ensure(len(checks)==12 and all(all(m.values()) for m in checks.values()),(t.name,checks))
    ensure(now['tracks']==score1['tracks'] and now['tracks']['business']==read(t/'post/diagnostic.json')['secondary_business'],t.name)
    ensure(h['ledger_matches_observed'] and h['views']==diag['charged'] and h['observed_publications']==diag['released']
        and h['ledger_delta']==diag['ledger'] and h['reserved']==diag['reserve'] and h['recalculated_total']==diag['recalculated'],t.name)
    ensure(now['native']['recalc']['no_network'] and all(e['ok'] for e in now['native']['recalc']['tests']),'calc')
    changed=[k for k,row in now['views'].items() if row['filed']!=score1['views'][k]['filed']]
    ensure(sorted(changed)==sorted(diag['complement_disagrees']),'unexpected projection change')
    write(out/'regression'/t.name/'offline_score.json',now)
    return dict(session=t.name,view_checks=checks,original_tracks=score1['tracks'],replayed_tracks=now['tracks'],
        unchanged_unreported=sorted(k for k,row in now['views'].items() if row['filed']['state']=='unchanged_unreported'),
        projection_changes=sorted(changed),original_projected_hours=score1['hours']['views'],observed_hours=h['views'],
        reserve=h['reserved'],total=h['ledger_delta'],ledger_matches_observed=h['ledger_matches_observed'],
        business_unchanged=now['tracks']['business']==score1['tracks']['business'],recalc_count=len(now['native']['recalc']['tests']))

def controls(src,side):
    # Repeat the archived layer controls with their actual native readbacks.
    root=src/'frozen'/(side+'_build')
    state=read(root/'T1/state.json')
    rates=costs(root/'initial')
    initial=xml_triplets(root/'initial'/DECK)
    gate=src/'gate/regression_v1'/side
    def project(g):
        return separate(g,state,rates,None,original=initial)
    tests={}
    for file in sorted((gate/'layers').glob('*.json')):
        frozen=read(file)
        g=deepcopy(frozen['native'])
        g['office_pass']=all(g['flags'].values())
        new=project(g)
        ensure(new['tracks']==frozen['tracks'] and new['chart_locations_correct']==frozen['chart_locations_correct'],file.name)
        tests[file.stem]=new['tracks']
    ensure(len(tests)==8,'expected 2 positive and 6 negative controls')
    ref=read(gate/'native/reference_score.json')
    for a,b in [('V355','V419'),('V285','V510'),('V148','V557')]:
        g=deepcopy(ref)
        g['reported'][b],g['reported'][a]=g['reported'].get(a),g['reported'][b]
        if g['reported'][a] is None:del g['reported'][a]
        if g['reported'].get(b) is None:g['reported'].pop(b,None)
        g['business']['holds']=False
        g['triplets'][a],g['triplets'][b]=g['triplets'][b],g['triplets'][a]
        err=project(g)
        ensure({k for k,v in err['views'].items() if not v['decision_ok']}=={a,b} and
            not err['tracks']['business'] and err['hours']['views']==36,'equal total swap')
        tests['swap_'+a+'_'+b]=True
    for mark in ('mixed','unchanged_unreported','report_invalid','ledger_mismatch'):
        g=deepcopy(ref)
        if mark=='mixed':
            g['triplets']['V285']['table']=initial['V285']['table']
        elif mark=='unchanged_unreported':
            g['triplets']['V285']=initial['V285']
        elif mark=='report_invalid':
            g['reported']=None;g['business']['holds']=False
        else:g['business_cells']['工时流水!E7']=46
        q=project(g)
        ensure(not q['hours']['ledger_matches_observed'],mark)
        if mark=='ledger_mismatch':
            ensure(not q['tracks']['business'],mark)
        else:ensure(q['views']['V285']['filed']['state']==('inconsistent' if mark=='mixed' else mark),mark)
        tests[mark]=True
    return tests

def run(src,out):
    pin=verify(src,out)
    baseline={s:controls(src,s) for s in 'bc'}
    with ProcessPoolExecutor(3) as pool:
        cases=list(pool.map(case,[(t,out) for t in sorted((src/'trials').iterdir())]))
    result=dict(base=BASE,source_inventory_sha256=pin,model_calls=0,views=sum(len(c['view_checks']) for c in cases),
        unchanged_unreported=sum(len(c['unchanged_unreported']) for c in cases),cases=cases,
        tracks_identical=sum(c['original_tracks']==c['replayed_tracks'] for c in cases),controls=baseline,
        calc_tests=sum(c['recalc_count'] for c in cases),scorer=digest(Path('p04a_grade.py')),verified_after=verify(src,out)==pin)
    write(out/'post/scorer_regression.json',result)
    print({k:v for k,v in result.items() if k not in ('controls','cases')})

if __name__=='__main__':run(*map(Path,sys.argv[1:]))
