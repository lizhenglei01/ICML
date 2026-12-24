import ast, csv, subprocess, sys, tempfile, json
from pathlib import Path
HERE=Path(__file__).resolve().parent
SRC=HERE.parent.parent / "v32_1_remediation" / "trackC_registry_and_builder" / "anonymous_blind_manual_audit_v321.csv"
def test_packet():
    tool=(HERE/"record_owner_signoff.py").read_text()
    tree=ast.parse(tool)
    assert not any(isinstance(n,ast.Constant) and isinstance(n.value,str) and "private/" in n.value.lower() for n in ast.walk(tree))
    rows=list(csv.DictReader(SRC.open(encoding="utf-8-sig")))
    assert len(rows)==16 and all(r["status"]=="pending" for r in rows)
    guide=(HERE/"owner_5min_blind_audit_guide.md").read_text()
    assert sum(1 for r in rows if f"## {r['audit_id']}" in guide)==16
    with tempfile.TemporaryDirectory() as d:
        ids={r["audit_id"]:"pass" for r in rows}; f=Path(d)/"d.json"; f.write_text(json.dumps(ids))
        run=subprocess.run([sys.executable,str(HERE/"record_owner_signoff.py"),"--reviewer","human-test","--decisions",str(f)],capture_output=True,text=True)
        assert run.returncode==0,run.stderr
        signed=list(csv.DictReader((HERE/"anonymous_blind_manual_audit_v321_signed.csv").open(encoding="utf-8-sig")))
        summ=json.loads((HERE/"anonymous_blind_manual_audit_v321_signed_summary.json").read_text())
        assert len(signed)==16 and all(r["status"]=="signed" for r in signed) and summ["count"]==16
        (HERE/"anonymous_blind_manual_audit_v321_signed.csv").unlink(); (HERE/"anonymous_blind_manual_audit_v321_signed_summary.json").unlink()
    for file in (HERE/"owner_5min_blind_audit_guide.md", HERE/"record_owner_signoff.py"):
        if file.is_file():
            blob=file.read_bytes().lower()
            assert b"/" b"media/" not in blob and b"/" b"home/" not in blob
test_packet()
