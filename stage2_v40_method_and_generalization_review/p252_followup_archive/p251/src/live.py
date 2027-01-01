from runner import *
import re
assert __debug__
b=sys.argv[1]
assert b in MODELS and sys.argv[2]=='--live'
verify()
assert len((U/'dry.log').read_text().splitlines())==18
for t in IDS:
 for a in ARMS:
  root=PACK/t
  dest=U/'live_slots'/b/(load(root/'private/engine.json')['source']+'_'+a)
  if dest.exists():raise RuntimeError('already reserved')
  r=run(root,a,b,fake=None)
  trace=''.join((dest/n).read_text(errors='replace') for n in ['stdout','stderr'] if (dest/n).exists())
  limit=bool(re.search(r'usage limit|rate.limit (?:hit|exceeded|reached)|quota (?:exceeded|exhausted)|resource_exhausted|429 Too Many|out of credits|hit your limit|rate_limit_exceeded|insufficient_quota|too many requests',trace,re.I))
  print(t,a,b,r['exit_code'],r['dynamic'],r['reason'],'limit' if limit else '',flush=True)
  if limit or r['exit_code']!=0 or r['dynamic'] not in ('pass','fail'):sys.exit(2)
