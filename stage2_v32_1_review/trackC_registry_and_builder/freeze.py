from base import *
sys.path.insert(0,str(D/'v31_3_frozen_dev24'))
import desensitize_and_build_dev24 as s
p=P/'canonical'
p.mkdir(exist_ok=True)
manifest={}
for i in '1234':
 k='dev_0'+i
 f=p/(k+'.xlsx')
 if i=='3':
  import private.dev3_preprocess as ext
  ext_original=s.clean
  ext.extend(s)
 b=s.sanitize(k)
 if i=='3':s.clean=ext_original
 assert not f.exists() or f.read_bytes()==b
 f.write_bytes(b)
 manifest[k]=dict(raw_sha256=sha(s.SRC/f.name),canonical_sanitized_sha256=sha(f),sanitizer_sha256=sha(s.__file__))
manifest["dev_03"]["extension_sha256"]=sha(P/"dev3_preprocess.py")
dump('canonical_dev4_manifest.json',manifest)
