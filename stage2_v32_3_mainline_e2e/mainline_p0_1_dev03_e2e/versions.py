import hashlib,json,subprocess
from pathlib import Path
D=Path.cwd().parents[1]
rev='c74c58ca560c5046ed179406735c611f5e6591bf'
tree=json.loads(subprocess.check_output(['curl','--noproxy','*','--retry','3','-fsSL','https://api.github.com/repos/lizhenglei01/ICML/git/trees/'+rev+'?recursive=1']))
assert tree['sha']==rev and not tree['truncated']
out={}
for path,names in [('v32_1_remediation/trackC_registry_and_builder','ablate.py sweep.py freeze.py canonical_dev4_manifest.json ablation_fixed.csv all_static_candidates.csv private/dev3_preprocess.py'),('v31_3_frozen_dev24','engine.py series_audit.py build_astar.py auto_discover.py build_four_state.py graph.py desensitize_and_build_dev24.py check_xml.py'),('v31_3_taskH_builder_ablation','shared_control.py run_builder_ablation.py'),('v32_wave1/taskB_builder_ablation','evaluate_ablation_v32.py locklo.py'),('v32_1_remediation/trackB_grader_holdout','probe_selector_v321.py')]:
 for n in names.split():
  b=(D/path/n).read_bytes();sha=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
  matches=[x['path'] for x in tree['tree'] if x['sha']==sha]
  print(n,matches[:1]);out[path+'/'+n]=dict(sha256=hashlib.sha256(b).hexdigest(),blob=sha,paths=matches)
Path('versions.json').write_text(json.dumps(dict(commit=rev,files=out),indent=2))
