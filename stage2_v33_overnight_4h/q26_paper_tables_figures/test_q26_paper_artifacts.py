from pathlib import Path
import subprocess,sys,tempfile,json
root=Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as tmp:
    subprocess.run([sys.executable,'-B',str(root/'build_paper_artifacts.py'),tmp],check=True)
    files=[p for p in Path(tmp).rglob('*') if p.is_file()]
    assert len(files)==21
    for p in files:
        assert p.read_bytes()==(root/p.relative_to(tmp)).read_bytes(),p.name
print('PASS 21 paper artifacts')
