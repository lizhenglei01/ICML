"""Independently judge B even when reconstruction rejects its counterpart."""
from base import *
import sweep as e
for path in sorted(P.glob('cache/*/*/result.json')):
 r=load(path)
 if r['stage']!='rebuild_Astar' or 'score' in r:continue
 book=r['book']
 raw=(e.DEV/(book+'.xlsx')).read_bytes();assert e.sha(raw)==e.EXPECTED[book]
 h=e.patch(raw,{},True)
 k=r['target'];u=e.patch(h,{k:r['fault']})
 for tag,b in dict(H=h,C=e.patch(h,{k:None}),K=u,U=u).items():(path.parent/(tag+'.xlsx')).write_bytes(b)
 e.events.clear()
 s=e.judge.score(path.parent)
 assert not s['joint'] and not any(t in s.get('error','') for t in ['RuntimeError','TimeoutExpired'])
 r.update(score=s,valid=s['valid'],u_sha256=e.sha(u),events=r['events']+e.events)
 dump(path,r);print(book,k,s['valid'],s.get('error'),flush=True)
