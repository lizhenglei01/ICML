"""Pin P0-4c stage 1 and stop before the visible-slide experiment on any mismatch."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json

from guidance_material import ensure
from p04c_precheck import run
from research_archive import digest, git, read, verify_inventory

BASE='d56d890c08606d2f67e23ed4f71b1f72eb429ad8'
RUN='p0_4c_ab_cd_20261216'
LABEL='p0_4c_ab_cd'
LINKS={'B':'Co-Path','D':'Indep-Path'}
FULL='rules_plus_signed_drafts'


def baseline(root):
    manifest=json.loads(git('show',BASE+':experiments/p0_4c_precheck/manifest.json'))
    f=root/manifest['run_id']
    pin=manifest['private_archive']['inventory_sha256']
    verify_inventory(f,pin)
    original=f/'post/p0_4c_precheck.json'
    ensure(digest(original)==manifest['provenance']['audit_sha256'],'stage 1 JSON mismatch')
    for name in ('p04c_precheck.py','p04c_material.py'):
        ensure(digest(Path(name))==digest(f/'source'/name),'prior code drift')
    return f,read(original),dict(commit=BASE,inventory_sha256=pin,report_sha256=digest(original))


def require_match(old, computed, where):
    result={}
    for arm,expected in (('B',8),('D',7)):
        src=LINKS[arm]
        rows={}
        for name,t in old['trajectories'].items():
            ref=t['arms'][src]
            got=computed[name][arm]
            for kind in ('rules',FULL):
                if got[kind]!=ref[kind]:
                    diffs={k:dict(frozen=v,replay=got[kind].get(k)) for k,v in ref[kind].items()
                           if v!=got[kind].get(k)}
                    raise ValueError((where,arm,name,kind,diffs))
            rows[name]=dict(exact_match=True,category=ref[FULL]['category'],
                            completed_by_step=ref[FULL]['completed_by_step'])
        hits=sum(t['completed_by_step'] is not None for t in rows.values())
        ensure((hits,len(rows))==(expected,12),(where,arm,hits,len(rows)))
        result[arm]=dict(full_coverage=hits,total=len(rows),mappings=rows,reference_arm=src)
    return result


def regression(root):
    f,old,proof=baseline(root)
    with TemporaryDirectory() as d:
        fresh=Path(d)/'replay'
        check=run(root,fresh)
        mapped={n:{a:t['arms'][k] for a,k in LINKS.items()} for n,t in check['trajectories'].items()}
        proof['reproduction']=require_match(old,mapped,'stage 1')
        ensure(digest(fresh/'post/p0_4c_precheck.json')==proof['report_sha256'],'stage 1 bytes')
    proof['byte_identical_replay']=True
    return f,old,proof


if __name__=='__main__':
    import sys
    _,_,proof=regression(Path(sys.argv[1]).resolve())
    print(proof['report_sha256'],proof['byte_identical_replay'])
    for name,stats in proof['reproduction'].items():
        print(name,stats['full_coverage'],stats['total'],len(stats['mappings']),'exact')
