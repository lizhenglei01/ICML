from pathlib import Path
import sys,tempfile,json,hashlib,csv
O=Path(__file__).resolve().parent
D=O.parents[1]
T=D/'v32_1_remediation/trackC_registry_and_builder'
sys.path.insert(0,str(T))
import sweep as e
import desensitize_and_build_dev24 as s
from private import dev3_preprocess as ext
def sha(p):return e.sha(Path(p).read_bytes())
k='dev_03'
x=json.loads((T/'canonical_dev4_manifest.json').read_text())[k]
assert sha(s.SRC/(k+'.xlsx'))==x['raw_sha256'] and sha(s.__file__)==x['sanitizer_sha256'] and sha(ext.__file__)==x['extension_sha256']
ext.extend(s)
b=s.sanitize(k)
assert e.sha(b)==x['canonical_sanitized_sha256']
P=O/'private'
(P/'canonical.xlsx').write_bytes(b)
def dump(f,x):e.save_json(O/f,x)
dump('canonical.json',x)
src=(T/'ablate.py').read_text().split('class Engine')[1]
sys.path.insert(0,str(D/'v31_3_taskH_builder_ablation'))
import shared_control as sc,random,copy
exec('class Engine'+src.replace('e.EXPECTED.items()', '[(k,e.sha(b))]').replace('e.DEV/(book+\'.xlsx\')','P/"canonical.xlsx"').replace('731,732,733','731,').replace("['M2+','M3']","['M2+']"))
r=results[0]
ref=next(a for a in csv.DictReader(open(T/'ablation_fixed.csv')) if (a['book'],a['method'],a['seed'])==('dev_03','M2+','731'))
assert r['files']['U']==ref['U'] and r['sequence']==json.loads(ref['sequence']) and r['score']['joint']
