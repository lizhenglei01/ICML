"""No network inference. Replay the exact guidance controls on scratch copies."""
import sys,shutil,json,copy,subprocess,tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from unittest.mock import patch
from guidance_material import ensure,FILES
from research_archive import read,write,digest,git,verify_inventory
import guidance_run
from p04a_grade import native,separate,costs,journal_check,xml_triplets,DECK
from office_ceiling_run import preflight,MODEL,TIMEOUT,cli

SOURCE='f1e5261927b25e9e9faafe1d6cdc45325c1e67ab'
PROBE='622d014863bf5fc62166c6286ca95fc61253af657b46325f7d9ae458b749bac1'
TRIAL='p0_4a_effort_20261216'
PUBLIC='p0_4a_effort'
ARMS=('B_med','B_low','C_med','C_low')
TOKEN='gpt-6.2-sol'
LIVE={'V279':11,'V285':7,'V565':14,'V591':4}
HOLDS={'V355':['HX-3991','HX-5097'],'V419':['HX-1597','HX-5568'],'V460':['HX-1597','HX-2802'],
       'V494':['HX-3453','HX-5568'],'V510':['HX-3453','HX-5097'],'V855':['HX-2802','HX-3991'],
       'V148':['LR-3610','LR-4001'],'V557':['LR-2601','LR-5017']}

def check_source(src,gate):
    eff=read(gate/'effort_check.json')
    ensure(digest(gate/'effort_check.json')==PROBE and eff['reference']==SOURCE,'probe changed')
    ensure(TIMEOUT==2400 and MODEL==TOKEN,'configuration')
    for e in ('medium','low'):
        rec=eff['probes'][e]
        ensure(rec['client_setting_confirmed'] and not rec['fallback_warning'] and rec['response_ok'] and
               rec['effort_verified']=='unverifiable' and rec['requested']==e,'bad probe')
    pin=json.loads(git('show',SOURCE+':experiments/guidance_dispersion/manifest.json'))['private_archive']['inventory_sha256']
    ensure(pin==eff['inventory_sha256'],'wrong archive')
    # Only B/C bundles enter this gate. No historical worker trial is a benchmark input.
    ensure(digest(src/'inventory.json')==pin,'hash mismatch')
    inv=read(src/'inventory.json')
    for arm in ('b_build','c_build'):
        stem=src/'frozen'/arm
        verify_inventory(stem,inv['frozen/'+arm+'/inventory.json']['sha256'])
        for f,h in eff['inputs'][arm]['sha256'].items():
            ensure(digest(stem/'bundle'/f)==h,'changed input')
        ensure(read(stem/'gate/scan.json')['residuals']==0,'hint drift')
        st=read(stem/'bundle/T1/state.json')
        ensure(st['holds']==HOLDS and {v:i['hours'] for v,i in st['items'].items() if i['action']=='发布'}==LIVE
            and st['reserve']==11 and st['total']==47,'truth mismatch')

def log_tests(out):
    path=out/'synthetic.jsonl'
    timing=dict(queue_overflow=False,log_before_first_write=dict.fromkeys(FILES,True))
    rows=[json.dumps(dict(file=f,location='target',source='source',before='old',after='new',reason='why')) for f in FILES]
    checks={}
    late=copy.deepcopy(timing);late['log_before_first_write'][FILES[0]]=False
    for key,lines,clock in [('valid',rows,timing),('missing_file',rows[:-1],timing),
      ('bad_keys',rows+['{}'],timing),('late',rows,late)]:
        path.write_text('\n'.join(lines)+'\n')
        test=journal_check(path,FILES,clock)
        ensure(test['passed']==(key=='valid'),key);checks[key]=test
    path.unlink()
    return checks

def regression(args):
    src,base,k=args
    root=src/'frozen'/(k+'_build')/'bundle'
    out=base/k
    out.mkdir(parents=True)
    state=read(root/'T1/state.json')
    rates=costs(root/'initial')
    original=xml_triplets(root/'initial'/DECK)
    ensure(all(rates[v]['rate']==n for v,n in LIVE.items()),'rate mismatch')
    with tempfile.TemporaryDirectory() as tmp:
        temp=Path(tmp)
        shutil.copytree(root/'initial',temp/'initial')
        shutil.copyfile(root/'T1/instruction.md',temp/'initial/instruction.md')
        preflight(temp,out/'smoke')
        scores=[]
        def test(first,root,gate,n,**kw):
            g=native(first,root,gate,n,calc=True)
            scores.append(separate(g,state,rates,None,original=original))
            return g
        with patch.object(guidance_run,'grade',test):
            old=guidance_run.challenge(root,out/'native')
    names=['correct_reference',*old]
    ensure(len(names)==len(scores)==8,'expected 2 positives and 6 negatives')
    matrix={}
    for name,s in zip(names,scores):
        expected='structure' if name.startswith('readonly_') else 'sync' if name in ('protected_cache','missed_publications') else 'business' if name=='omit_holds' else None
        got={k:v for k,v in s['tracks'].items() if k!='journal'}
        ensure(got['structure']==(expected!='structure') and got['business']==(expected!='business') and
               got['sync']==(expected not in ('business','sync')),(name,got,s['business_checks']))
        ensure(len(s['views'])==12 and len(s['native']['recalc']['tests'])==3,name)
        matrix[name]=dict(tracks=got,hits=s['chart_locations_correct'])
        write(out/'layers'/(name+'.json'),s)
    ensure(matrix['protected_cache']['hits']==35 and matrix['missed_publications']['hits']==24,'location counts')
    # Same totals, different identities. Swap reports, then displace a 7h release by another 7h view.
    extra={}
    for pair in [('V355','V419'),('V285','V510'),('V148','V557')]:
        g=read(out/'native/reference_score.json')
        a,b=pair
        g['reported'][b],g['reported'][a]=g['reported'].get(a),g['reported'][b]
        if g['reported'][b] is None:del g['reported'][b]
        g['triplets'][a],g['triplets'][b]=g['triplets'][b],g['triplets'][a]
        g['business']['holds']=False
        result=separate(g,state,rates,None,original=original)
        wrong=[v for v,z in result['views'].items() if not z['decision_ok']]
        ensure(set(wrong)==set(pair) and not result['tracks']['business'] and result['hours']['views']==36,'swap not caught')
        extra['/'.join(pair)]=wrong
    return dict(positives=2,negatives=6,tests=matrix,equal_total_projections=extra,log_controls=log_tests(out),rates=rates,passed=True)

if __name__=='__main__':
    src,gate,base=map(Path,sys.argv[1:])
    check_source(src,gate)
    base.mkdir(parents=True)
    with ProcessPoolExecutor(2) as pool:
        results=dict(zip(('B','C'),pool.map(regression,[(src,base,k) for k in 'bc'])))
    write(base/'regression.json',dict(passed=True,by_arm=results,source=SOURCE,code={k:digest(Path(k)) for k in
       ('p04a_grade.py','p04a_gate.py','guidance_grade.py','guidance_run.py')},model_calls=0))
    print('PASS',[(k,r['tests']) for k,r in results.items()])
