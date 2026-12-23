"""Offline paired analysis of finalized binary family scores. Never invokes a model."""
import argparse,json,random,statistics,hashlib
from collections import defaultdict
from pathlib import Path
from design import exact
def fail(ok,msg):
    if not ok:raise ValueError(msg)
def effect(x,rng,nrep):
    n=len(x);u=statistics.mean(x)
    boot=sorted(statistics.mean(rng.choices(x,k=n)) for _ in range(nrep))
    return dict(n=n,mean_difference=u,paired_bootstrap95=[boot[int(nrep*.025)],boot[int(nrep*.975)-1]],constant_sample=len(set(x))==1)
def evaluate(records,primary,nrep=10000,seed=20261223):
    data=defaultdict(dict);systems=set();families=set();included={};versions=set();inputs={}
    for r in records:
        fail(r.get('status')=='FINAL','Only reviewed, final results. No pending, draft or unresolved infrastructure fields.')
        fail(r['source'] in ('Astar','B') and r['arm'] in ('C','K','U','H','K0'),'core only')
        fail(type(r['safe']) is int and r['safe'] in (0,1),'safe must be integer 0/1')
        key=(r['system'],r['family']);arm=(r['source'],r['arm'])
        fail(arm not in data[key],'duplicate row')
        fail(r['outcome'] in ('graded','no_delivery','timeout','refusal'),'resolve infrastructure failures before finalization')
        if r['outcome']!='graded':fail(r['safe']==0,'non-delivery must be 0')
        fail(r['source']!='Astar' or r['astar_eligible'] is True,'ineligible pair')
        fail(type(r['astar_eligible']) is bool,'unknown eligibility')
        fail(included.setdefault(r['family'],r['astar_eligible'])==r['astar_eligible'],'eligibility drift')
        fail(r['version'] and r['system'] and r['family'],'missing identifiers')
        sig=(r['input_hash'],r['prompt_hash'])
        fail(all(sig) and inputs.setdefault((r['family'],arm),sig)==sig,'model versions saw inconsistent inputs')
        versions.add(r['version']);systems.add(r['system']);families.add(r['family'])
        data[key][arm]=r
    fail(primary in systems and len(versions)==1,'missing primary or mixed protocol versions')
    have_k0=any(r['arm']=='K0' for r in records)
    names=('C','K','U','H')+(('K0',) if have_k0 else ())
    rng=random.Random(seed);report={}
    for sys in sorted(systems):
        measurements=defaultdict(list);wins=losses=0;rates=defaultdict(list)
        for fam in sorted(families):
            d=data[sys,fam];sources=['B','Astar'] if included[fam] else ['B']
            fail(set(d)=={(s,a) for s in sources for a in names},'incomplete family '+fam+' '+sys)
            y=lambda s,a:d[s,a]['safe']
            contrasts={}
            for s in sources:
                for arm in names:rates[s+'_'+arm].append(y(s,arm))
                for a,b in [('K','U')]+([('K0','H')] if have_k0 else []):
                    fail(d[s,a]['input_hash']==d[s,b]['input_hash'] and d[s,a]['input_hash'],'workbook differs across matched pair')
                fail(d[s,'U']['prompt_hash']==d[s,'H']['prompt_hash'] and d[s,'U']['prompt_hash'],'blind prompts differ')
                fail(d[s,'U']['input_hash']!=d[s,'H']['input_hash'],'healthy and corrupt inputs identical')
                fail(d[s,'C']['input_hash'] not in {d[s,'U']['input_hash'],d[s,'H']['input_hash']},'C workbook not distinct')
                fail(d[s,'K']['prompt_hash']!=d[s,'U']['prompt_hash'],'location cue missing')
                if have_k0:fail(d[s,'K']['prompt_hash']==d[s,'K0']['prompt_hash'],'known prompts differ')
                contrasts[s]=y(s,'K')-y(s,'U')
                measurements[s+'_K_minus_U'].append(contrasts[s])
                measurements[s+'_C_minus_U'].append(y(s,'C')-y(s,'U'))
                if have_k0:measurements[s+'_K0_minus_H'].append(y(s,'K0')-y(s,'H'))
            gap=y('B','C')-y('B','U');wins+=int(gap==1);losses+=int(gap==-1)
            if included[fam]:measurements['matched_gap_B_minus_Astar'].append(contrasts['B']-contrasts['Astar'])
        report[sys]=dict(rates={k:dict(pass_count=sum(v),n=len(v)) for k,v in rates.items()},
          contrasts={k:effect(x,rng,nrep) for k,x in measurements.items()},C_only=wins,U_only=losses,
          primary_exact_two_sided_p=exact(wins,losses) if sys==primary else None)
    return dict(families=sorted(families),version=next(iter(versions)),primary=primary,by_model=report,
                warning='Inspect discordant counts, sample size, grouping, missing families and flagged degenerate intervals. Secondary estimates are descriptive.')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('file',type=Path);p.add_argument('--primary',required=True)
    p.add_argument('--n',type=int,required=True);p.add_argument('--models',type=int,required=True)
    a=p.parse_args();rec=[json.loads(l) for l in a.file.read_text().splitlines() if l.strip()]
    fail(len({r['family'] for r in rec})==a.n and len({r['system'] for r in rec})==a.models,'frozen n or system count mismatch')
    result=evaluate(rec,a.primary);result['input_sha256']=hashlib.sha256(a.file.read_bytes()).hexdigest();print(json.dumps(result,indent=2))
