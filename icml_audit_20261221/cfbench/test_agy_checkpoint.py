"""No inference. Fake -p under network-isolated bwrap, native offline list."""

import sys, shutil, subprocess, json, tempfile
from pathlib import Path
import pytest
from cfbench.agy_wave2c import ROOT, Budget, inspect, run
from cfbench.agy_checkpoint import launch, digest, checkpoint_id

stub = Path(__file__).with_name("agy_test_stub.py").resolve()
pytestmark = pytest.mark.skipif(
    not (shutil.which("agy") and shutil.which("bwrap"))
    or not (ROOT / "verified_plan.json").exists(),
    reason="requires local CLI and Wave-2C plan",
)


@pytest.fixture
def setup(tmp_path):
    d = tmp_path / "pilot"
    d.mkdir()
    shutil.copyfile(ROOT / "ledger.json", d / "ledger.json")
    (tmp_path / "data_v31").symlink_to(ROOT.parent / "data_v31")
    return d, json.loads((ROOT / "verified_plan.json").read_text())["slots"]


def grade(case, out):
    require = out / "model.xlsx"
    assert require.is_file()
    return {"primary_code": "DELIVERED"}


def test_restart(setup):
    root, slots = setup
    script = """from cfbench.agy_wave2c import *
import sys
root=Path(sys.argv[1])
slots=json.loads((ROOT/'verified_plan.json').read_text())['slots']
stub=Path(sys.argv[2])
budget=Budget(root,slots)
if sys.argv[3]=='first':
 s=slots[9]
 r=launch(budget.folder/s['case']/'attempt_1',s,resume=False,reserve=budget.reserve,fake=stub)
 assert r['quota'] and r['rc']==3 and r['phase']=='interrupted'
else:
 sys.path.insert(0,str(ROOT))
 from evaluate import grade
 result=run(budget,10,grade,stub)
 assert result[10]==slots[9]['kind'].upper(),result
"""
    for stage in ["first", "resume"]:
        subprocess.run(
            [sys.executable, "-c", script, str(root), str(stub), stage], check=True
        )
    a = root / "continuation" / slots[9]["case"] / "attempt_1"
    t, u = [json.loads((a / f"turn_{i:03d}.json").read_text()) for i in [1, 2]]
    assert t["conversation_id"] == u["conversation_id"] and u["phase"] == "completed"
    assert digest(a / "work/output/model.xlsx") == slots[9]["input_sha256"]
    assert len(inspect(root, slots)) == 2
    with pytest.raises(RuntimeError, match="finished"):
        run(Budget(root, slots), 10, grade, stub)
    assert len(inspect(root, slots)) == 2


def test_guards(setup):
    root, slots = setup
    b = Budget(root, slots)
    with pytest.raises(BlockingIOError):
        Budget(root, slots)
    for s in [slots[0], slots[8], slots[10]]:
        with pytest.raises(RuntimeError):
            b.reserve(s, 1, None)
    for s in slots[9:]:
        b.reserve(s, 1, None)
    with pytest.raises(RuntimeError, match="cap"):
        b.reserve(slots[9], 2, "id")
    assert len(inspect(root, slots)) == 9


def test_lost_or_changed(setup):
    root, slots = setup
    a = root / "attempt"
    seen = []

    def debit(*r):
        seen.append(r)

    r = launch(a, slots[9], resume=False, reserve=debit, fake=stub)
    with pytest.raises(RuntimeError, match="wrong"):
        launch(a, slots[10], resume=True, reserve=debit, fake=stub)
    f = next((a / "cli/conversations").glob("*.pb"))
    f.write_bytes(b"changed")
    with pytest.raises(RuntimeError, match="changed"):
        launch(a, slots[9], resume=True, reserve=debit, fake=stub)
    f.unlink()
    with pytest.raises(RuntimeError, match="missing"):
        launch(a, slots[9], resume=True, reserve=debit, fake=stub)
    assert len(seen) == 1


def test_crash_recovery(setup):
    root, slots = setup
    a = root / "attempt"
    record = launch(a, slots[9], resume=False, reserve=lambda *r: None, fake=stub)
    p = a / "checkpoint.json"
    p.write_text((a / "turn_001.json").read_text())
    p.write_text(
        json.dumps(
            dict(
                binding=record["binding"], phase="running", turn=1, conversation_id=None
            )
        )
    )
    after = launch(a, slots[9], resume=True, reserve=lambda *r: None, fake=stub)
    assert (
        after["phase"] == "completed"
        and record["conversation_id"] == after["conversation_id"]
    )


def test_nine(setup):
    root, slots = setup
    b = Budget(root, slots)
    result = run(b, "next", grade, stub)
    assert b.stop.is_set() and list(result) == list(range(10, 10 + len(result)))
    assert set(result.values()) == {"interrupted"}
    assert len(inspect(root, slots)) == len(result)
