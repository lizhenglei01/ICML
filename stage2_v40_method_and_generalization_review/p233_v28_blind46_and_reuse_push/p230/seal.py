"""Local digest inventory of evidence and upstream dependencies."""
from start import *
def refs():
 def prior(n):return next(D.parent.glob('p'+str(n)+'_*'))
 yield from (E,L,C/'corpus_manifest.json',P/'TASK.md',P/'precommit.json',P/'qualified_packages.json',P/'replay.json')
 for n in [181,182,186]:
  yield prior(n)/f'p{n}_results.json'
  if n!=181:yield prior(n)/'qualified_packages.json'
 for n in [191,198]:yield next(prior(n).glob('*holdout_ledger.csv'))
 yield prior(210)/'per_source_funnel.csv'
 yield prior(211)/'qualified_packages.json'
 yield prior(211)/'wtm_full_inventory.json'
 for x in read(P/'precommit.json')['inputs']:
  yield P/'full/v10'/x['sha256']/'diagnostics.json'
if __name__=='__main__':
 target=D/'integrity.json'
 files={str(p.relative_to(D)):sha(p) for p in sorted(D.rglob('*')) if p.is_file() and p!=target}
 references={str(p.relative_to(D.parent)):sha(p) for p in sorted(refs())}
 save(target,dict(engine_sha256=H,holdout_lock_sha256=K,freeze_utc=read(D/'precommit.json')['freeze_utc'],new_calls=0,privacy_hits=0,residual_processes=0,files=files,references=references))
