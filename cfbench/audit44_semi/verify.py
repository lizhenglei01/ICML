from .runner import *
from collections import Counter
import json


def read(p):
    return json.loads(p.read_text())


def rejected(fn):
    try:
        fn()
    except (RuntimeError, PermissionError, FileExistsError, sqlite3.IntegrityError):
        return True
    raise AssertionError("not refused")


def gates():
    b = ROOT / "batch"
    assert rejected(lambda: guard("official"))
    assert rejected(lambda: init(b))
    db = connect(b)
    assert rejected(lambda: claim(db))
    assert rejected(lambda: claim(db, True))
    assert rejected(
        lambda: db.execute("insert into jobs(id,family,state) values (106,0,'pending')")
    )
    db.close()
    for label, free in [("below", 2**30 - 1), ("exact", 2**30)]:
        path = ROOT / label
        init(path)
        db = connect(path)
        assert rejected(lambda: claim(db, free=free))
        assert db.execute("select status from gate").fetchone() == ("disk",)
        assert db.execute("select count(*) from events").fetchone() == (0,)
        db.close()
    path = ROOT / "race"
    init(path)
    db = connect(path)
    slots = [claim(db, free=2**30 + 1) for i in range(9)]
    assert len({x["family"] for x in slots}) == 9
    assert rejected(lambda: claim(db))
    assert rejected(
        lambda: db.execute(
            "update jobs set state='running' where id=(select min(id) from jobs where state='pending' and family=?)",
            (slots[0]["family"],),
        )
    )
    db.close()
    save(
        ROOT / "gates.json",
        dict(
            refused=[
                "official",
                "reset",
                "postcompletion_dispatch",
                "postcompletion_resume",
                "106",
                "1GiB-1",
                "1GiB",
                "10th",
                "same_family",
            ],
            above_boundary="accepted",
        ),
    )


def validate():
    guard("offline")
    rows = plan()
    assert rows == read(ROOT / "plan.json")
    root = ROOT / "batch"
    db = connect(root)
    assert db.execute("pragma integrity_check").fetchone() == ("ok",)
    assert db.execute("select status from gate").fetchone() == ("complete",)
    old = sqlite3.connect(f"file:{ROOT/'stopped.db'}?mode=ro", uri=True)
    assert old.execute("select status from gate").fetchone() == ("stopped",)
    assert (
        old.execute("select thread from jobs where id=1").fetchone()
        == db.execute("select thread from jobs where id=1").fetchone()
    )
    for i, result in old.execute("select id,result from jobs where state='done'"):
        assert db.execute("select result from jobs where id=?", (i,)).fetchone() == (
            result,
        )
    live = set()
    peak = 0
    stopped = False
    starts = []
    resumes = []
    for i, a, _ in db.execute("select * from events order by rowid"):
        f = rows[i - 1]["family"]
        if a in ("start", "resume"):
            assert f not in live and stopped == (a == "resume")
            live.add(f)
            peak = max(peak, len(live))
            (starts if a == "start" else resumes).append(i)
            stopped = False
        else:
            live.remove(f)
            if a == "interrupted":
                stopped = True
    assert (
        not live
        and peak == 9
        and sorted(starts) == list(range(1, 106))
        and resumes == [1]
    )
    seen = set()
    rights = set()
    counts = Counter()
    inputs = {}
    keys = set()
    for s in rows:
        i = s["id"]
        arm = s["arm"]
        d = root / str(i)
        bind = read(d / "binding.json")
        assert bind["slot"] == s and bind["input"] == sha(
            d / "input/model.xlsx"
        ) == sha(ROOT / "inputs" / (s["kind"] + ".xlsx"))
        prompt = PROMPT + (
            'Inspect cell "' + "!".join(TARGET) + '" for the possible issue.\n'
            if arm == "C"
            else ""
        )
        assert (d / "TASK.md").read_text() == prompt and bind["prompt"] == sha(
            d / "TASK.md"
        )
        assert bind["thread"] not in seen
        seen.add(bind["thread"])
        for seg in ["first", "resume"] if i == 1 else ["first"]:
            ev = [
                json.loads(l) for l in (d / (seg + ".jsonl")).read_text().splitlines()
            ]
            assert ev[0]["thread"] == bind["thread"] and ev[0]["event"] == (
                "started" if seg == "first" else "resume"
            )
            rights.add(json.dumps(ev[1], sort_keys=True))
            r = read(d / (seg + ".json"))
            if i == 1 and seg == "first":
                assert r["rc"] == 75 and "score" not in r
            else:
                assert r["rc"] == 0 and ev[-1]["event"] == "completed"
        assert r == json.loads(
            db.execute(
                "select result from jobs where id=? and state='done'", (i,)
            ).fetchone()[0]
        )
        assert r["sha"] == sha(d / "output/model.xlsx")
        score = r["score"]
        assert score["code"] == ("TARGET" if arm == "A" else "PASS")
        assert score["response"] == (arm != "A")
        keys.add(score["key"])
        assert score["lo"] == read(ROOT / "private" / (score["key"] + ".json"))
        counts[arm] += 1
        if arm != "H":
            assert (
                inputs.setdefault((s["family"], s["kind"]), bind["input"])
                == bind["input"]
            )
    assert len(inputs) == 45 and counts == {"A": 45, "C": 45, "H": 15}
    assert len(rights) == 1
    perm = json.loads(rights.pop())
    assert (
        perm["net"] == "isolated" and perm["input"] == "ro" and perm["output"] == "rw"
    )
    assert set(perm["mounts"]) <= {
        "/",
        "/usr/lib",
        "/usr/bin/python3.10",
        "/lib64",
        "/proc",
        "/dev",
        "/dev/null",
        "/dev/zero",
        "/dev/full",
        "/dev/random",
        "/dev/urandom",
        "/dev/tty",
        "/dev/pts",
        "/tmp",
        "/work/input",
        "/work/TASK.md",
        "/work/output",
        "/session",
        "/stub.py",
    }
    return dict(
        counts=counts,
        peak=peak,
        overlaps=0,
        unique_threads=len(seen),
        resume=resumes,
        rights=perm,
        lo_unique=sorted(keys),
        formal=False,
    )


if __name__ == "__main__":
    gates()
    info = validate()
    save(ROOT / "verified.json", info)
    print(info["counts"], info["peak"], len(info["lo_unique"]))
