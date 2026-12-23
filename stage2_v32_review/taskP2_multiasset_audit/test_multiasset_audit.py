"""Audit self-checks; findings are evidence, not test failures."""
import hashlib, json, re, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import audit_multiasset as audit
ROOT=audit.ROOT

def tree_hashes():
 return {str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in ROOT.rglob('*') if p.is_file()}
def main():
 before=tree_hashes(); result=audit.run(); after=tree_hashes()
 assert before==after, 'source prototype changed during read-only audit'
 assert result['counts']['public_assets']==24
 assert result['counts']['KU_identical']==6 and result['counts']['UH_prompts_identical']==2
 assert result['counts']['UH_structures_equal']==4
 # Zero credential/token indicators in audit artifacts and public text/XML payloads.
 patterns=[re.compile(p,re.I) for p in (r'\bsk-[A-Za-z0-9_-]{16,}\b',r'\bgh[pousr]_[A-Za-z0-9]{20,}\b',r'-----BEGIN (?:RSA |OPENSSH )?PRIVATE KEY-----',r'\bAKIA[0-9A-Z]{16}\b')]
 blobs=[p.read_bytes() for p in (Path(__file__),Path(__file__).with_name('audit_multiasset.py'),Path(__file__).with_name('multiasset_audit_results.json'))]
 for sc in audit.SCENARIOS:
  for st in audit.STATES:
   d=ROOT/'public'/sc/st
   blobs.append((d/'prompt.txt').read_bytes())
   for f in audit.FILES:
    raw,_=audit.parts(d/f); blobs.extend(raw.values())
 assert not any(rx.search(b.decode('utf-8','ignore')) for rx in patterns for b in blobs), 'credential pattern found'
 print('PASS: source SHA-256 unchanged; 0 credential-pattern hits; audit findings recorded')
if __name__=='__main__': main()
