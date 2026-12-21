"""Offline only. No selectable executable or production dispatch path."""

from .grade import *
from cfbench.audit40_semi.replay import PROMPT, inspect
import subprocess, os, shutil, sqlite3, random, time, fcntl
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED

FIX = Path(__file__).with_name("fixture.py")
SEED = 440105


def plan():
    rows = []
    for i in range(15):
        for mech in ("double", "crossref", "hardcode", "healthy"):
            for arm in "H" if mech == "healthy" else "AC":
                rows.append(
                    dict(
                        family=i,
                        kind=mech,
                        arm=arm,
                        seed=SEED,
                        model="offline-fixture",
                        round=1,
                    )
                )
    random.Random(SEED).shuffle(rows)
    return [dict(row, id=j) for j, row in enumerate(rows, 1)]


def prepare():
    pub = ROOT / "inputs"
    pub.mkdir()
    v = BASE / "data_v31"
    G.parent.mkdir(exist_ok=True)
    if not G.exists():
        shutil.copyfile(v / "families/dbg02/gold.xlsx", G)
    assert sha(G) == sha(v / "families/dbg02/gold.xlsx")
    for mech in ("double", "crossref", "hardcode", "healthy"):
        p = (
            G
            if mech == "healthy"
            else v / ("dbg02_" + mech) / "public/input/model.xlsx"
        )
        assert not any(inspect(p).values())
        assert delta(book(G), book(p)) == ([] if mech == "healthy" else [TARGET])
        shutil.copyfile(p, pub / (mech + ".xlsx"))
    save(ROOT / "plan.json", plan())
    save(
        ROOT / "binding.json",
        {
            str(p): sha(p)
            for p in [
                FIX,
                Path(__file__),
                Path(__file__).with_name("grade.py"),
                G,
                ROOT / "plan.json",
                *pub.iterdir(),
            ]
        },
    )


def guard(mode):
    if mode != "offline":
        raise PermissionError("formal dispatch locked")
    if not __debug__:
        raise RuntimeError("assertions required")
    for s, h in json.loads((ROOT / "binding.json").read_text()).items():
        if sha(Path(s)) != h:
            raise RuntimeError("changed input or runner")


def disk(free):
    if free <= 2**30:
        raise RuntimeError("disk fuse")


def connect(root):
    db = sqlite3.connect(root / "ledger.db", isolation_level=None)
    db.execute("PRAGMA synchronous=FULL")
    return db


def init(root):
    root.mkdir()
    db = connect(root)
    db.executescript(
        """CREATE TABLE jobs(id INTEGER PRIMARY KEY CHECK(id BETWEEN 1 AND 105),family INTEGER,state TEXT,thread TEXT UNIQUE,resumes INTEGER DEFAULT 0 CHECK(resumes<=1),result TEXT);
 CREATE UNIQUE INDEX mutex ON jobs(family) WHERE state='running';
 CREATE TABLE gate(status TEXT); INSERT INTO gate VALUES ('open');
 CREATE TABLE events(id INTEGER,action TEXT,ts REAL);"""
    )
    db.executemany(
        "insert into jobs(id,family,state) values(?,?,'pending')",
        [(x["id"], x["family"]) for x in plan()],
    )
    db.close()


def claim(db, resume=False, free=None):
    db.execute("BEGIN IMMEDIATE")
    try:
        state = db.execute("select status from gate").fetchone()[0]
        if state != ("stopped" if resume else "open"):
            raise RuntimeError("closed")
        try:
            disk(shutil.disk_usage(ROOT).free if free is None else free)
        except RuntimeError:
            db.execute("update gate set status='disk'")
            db.commit()
            raise
        if (
            db.execute("select count(*) from jobs where state='running'").fetchone()[0]
            >= 9
        ):
            raise RuntimeError("cap")
        if resume:
            row = db.execute(
                "select id from jobs where state='interrupted' and resumes=0 and thread is not null"
            ).fetchone()
            if not row:
                raise RuntimeError("no resumable thread")
            db.execute("update jobs set resumes=1 where id=?", row)
        else:
            row = db.execute(
                "select id from jobs where state='pending' and family not in (select family from jobs where state='running') order by id limit 1"
            ).fetchone()
        if row:
            db.execute("update jobs set state='running' where id=?", row)
            db.execute(
                "insert into events values(?,?,?)",
                (row[0], "resume" if resume else "start", time.time()),
            )
        db.commit()
        return plan()[row[0] - 1] if row else None
    except Exception:
        db.rollback()
        raise


def sandbox(d, resume=None, fail=False):
    cmd = [
        "bwrap",
        "--die-with-parent",
        "--new-session",
        "--unshare-all",
        "--clearenv",
        "--ro-bind",
        "/usr/lib",
        "/usr/lib",
        "--ro-bind",
        "/usr/bin/python3.10",
        "/usr/bin/python3.10",
        "--symlink",
        "usr/lib",
        "/lib",
        "--ro-bind",
        "/usr/lib64",
        "/lib64",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--tmpfs",
        "/tmp",
        "--dir",
        "/work",
        "--ro-bind",
        str(d / "input"),
        "/work/input",
        "--ro-bind",
        str(d / "TASK.md"),
        "/work/TASK.md",
        "--bind",
        str(d / "output"),
        "/work/output",
        "--bind",
        str(d / "session"),
        "/session",
        "--ro-bind",
        str(FIX),
        "/stub.py",
        "--chdir",
        "/work",
        "--setenv",
        "HOME",
        "/session",
        "/usr/bin/python3.10",
        "-I",
        "-B",
        "/stub.py",
        os.readlink("/proc/self/ns/net"),
    ]
    return cmd + (["resume", resume] if resume else ["break" if fail else "run"])


def job(root, s, resume=False, fail=False):
    i = s["id"]
    d = root / str(i)
    prompt = PROMPT + (
        'Inspect cell "' + "!".join(TARGET) + '" for the possible issue.\n'
        if s["arm"] == "C"
        else ""
    )
    src = ROOT / "inputs" / (s["kind"] + ".xlsx")
    if not resume:
        d.mkdir()
        for name in ("input", "output", "session"):
            (d / name).mkdir()
        shutil.copyfile(src, d / "input/model.xlsx")
        (d / "TASK.md").write_text(prompt)
    binding = dict(
        slot=s, input=sha(src), prompt=hashlib.sha256(prompt.encode()).hexdigest()
    )
    assert (
        sha(d / "input/model.xlsx") == binding["input"]
        and sha(d / "TASK.md") == binding["prompt"]
    )
    tid = None
    if resume:
        tid = (d / "session/thread").read_text()
        assert json.loads((d / "binding.json").read_text()) == dict(binding, thread=tid)
        assert connect(root).execute(
            "select thread from jobs where id=?", (i,)
        ).fetchone() == (tid,)
    segment = "resume" if resume else "first"
    proc = subprocess.run(
        sandbox(d, tid, fail),
        input=b"continue" if resume else prompt.encode(),
        env={"PATH": "/usr/bin:/bin"},
        capture_output=True,
        timeout=30,
    )
    with (d / (segment + ".jsonl")).open("xb") as out:
        out.write(proc.stdout)
    with (d / (segment + ".log")).open("xb") as out:
        out.write(proc.stderr)
    assert proc.returncode in (0, 75), proc.stderr[:300]
    events = [json.loads(x) for x in proc.stdout.splitlines()]
    assert [x["event"] for x in events] == [
        "resume" if resume else "started",
        "permissions",
        "environment" if proc.returncode else "completed",
    ]
    if not resume:
        tid = events[0]["thread"]
        save(d / "binding.json", dict(binding, thread=tid))
    assert events[0]["thread"] == tid
    out = d / "output/model.xlsx"
    rec = dict(thread=tid, rc=proc.returncode, segment=segment)
    if not proc.returncode:
        assert list(out.parent.iterdir()) == [out]
        rec.update(sha=sha(out), score=grade(out, s["arm"]))
    save(d / (segment + ".json"), rec)
    return rec


def end(db, i, rec):
    db.execute("BEGIN IMMEDIATE")
    state = "interrupted" if rec["rc"] else "done"
    assert (
        db.execute(
            "update jobs set state=?,thread=?,result=? where id=? and state='running'",
            (state, rec.get("thread"), json.dumps(rec), i),
        ).rowcount
        == 1
    )
    db.execute("insert into events values(?,?,?)", (i, state, time.time()))
    if rec["rc"]:
        db.execute("update gate set status='stopped'")
    elif rec["segment"] == "resume":
        db.execute("update gate set status='open'")
    db.commit()


def run(root, mode="offline", resume=False, inject=False):
    guard(mode)
    if root != ROOT / "batch":
        raise PermissionError("fixed rehearsal directory")
    with (root / "owner").open("a") as owner, ThreadPoolExecutor(9) as pool:
        fcntl.flock(owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
        db = connect(root)
        active = {}
        halt = False
        if resume:
            s = claim(db, True)
            result = job(root, s, True)
            end(db, s["id"], result)
            if result["rc"]:
                raise RuntimeError("resume failed")
        while True:
            while len(active) < 9 and not halt:
                if any(f.done() for f in active):
                    break
                s = claim(db)
                if not s:
                    break
                active[pool.submit(job, root, s, False, inject and s["id"] == 1)] = s[
                    "id"
                ]
                if inject and len(active) == 9:
                    break
            if not active:
                break
            for fut in wait(active, return_when=FIRST_COMPLETED).done:
                i = active.pop(fut)
                try:
                    rec = fut.result()
                except Exception:
                    end(db, i, dict(rc=125))
                    raise
                end(db, i, rec)
                halt = halt or bool(rec["rc"])
        print(db.execute("select state,count(*) from jobs group by state").fetchall())
        if not halt:
            assert (
                db.execute("select count(*) from jobs where state='done'").fetchone()[0]
                == 105
            )
            db.execute("update gate set status='complete'")
        db.close()
