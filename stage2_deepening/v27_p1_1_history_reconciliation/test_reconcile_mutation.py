import json, tempfile, subprocess, sys
from pathlib import Path
SCRIPT=Path(__file__).with_name("reconcile_history.py")
def run(root,out): subprocess.run([sys.executable,str(SCRIPT),"--root",str(root),"--stage-root",str(root),"--output",str(out),"--old96-output",str(out.with_name("old.json"))],check=True); return json.loads(out.read_text())
def test_mutation_changes_count():
 with tempfile.TemporaryDirectory() as td:
  root=Path(td); slot=root/"v25_6ind_evidence_2x2"/"industry_dispersed_cell"; slot.mkdir(parents=True); f=slot/"result.json"; f.write_text(json.dumps({"strict_pass":False})); out=root/"out.json"
  a=run(root,out)["old96"]["arm_totals"]["dispersed_cell"]; assert a["strict_pass"]==0 and a["n"]==1
  f.write_text(json.dumps({"strict_pass":True})); b=run(root,out)["old96"]["arm_totals"]["dispersed_cell"]; assert b["strict_pass"]==1 and b["n"]==1
