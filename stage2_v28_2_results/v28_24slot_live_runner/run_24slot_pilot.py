import argparse, sqlite3, os, shutil, subprocess, concurrent.futures, datetime, tempfile, zipfile, fcntl, sys
from prepare_24slot_manifest import (
    ROOT,
    MAN,
    sha,
    dump,
    check,
    frozen,
    dynamic,
    goldbook,
    load_workbook,
    json,
    re,
    Path,
)

CASES = ["noop", "gold", "collateral", "cap"]


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def scan(root):
    pat = re.compile(
        rb'(?i)sk-[\w-]{16,}|AKIA[A-Z0-9]{16}|Bearer\s+[\w.~-]{12,}|(?:api[_-]?key|access_token|password)["\x27 ]*[:=]\s*["\x27]?[\w.-]{8,}|-----BEGIN .*PRIVATE[ ]KEY-----'
    )
    hits = []
    for p in root.rglob("*"):
        if p.is_file() and not p.is_symlink():
            if pat.search(p.read_bytes()):
                hits.append(str(p.relative_to(root)))
            if zipfile.is_zipfile(p):
                with zipfile.ZipFile(p) as z:
                    if any(pat.search(z.read(n)) for n in z.namelist()):
                        hits.append(str(p.relative_to(root)))
    dump(root / "credential_scan.json", dict(passed=not hits, hits=hits))
    check(not hits, "credential scan failed")


def mock(s, case, out):
    if case == "noop":
        shutil.copyfile(s["input"], out)
        return
    if (case == "gold" or (case == "cap" and not dynamic(s))) and "gold" in s:
        shutil.copyfile(s["gold"], out)
        return
    w = goldbook(s)
    if case == "collateral":
        w.worksheets[0]["A1"] = "Unrelated edit"
    if case == "cap" and dynamic(s):
        t = w[s["sheet"]][s["cell"]]
        v = load_workbook(s["input"])[s["sheet"]][s["cell"]].value
        t.value = f"=MIN({t.value[1:]},{v+abs(v)*.001:.14f})"
    w.save(out)


def sandbox(work):
    # Only system runtime, two Python packages, CLI binary and this dispatch.
    cmd = [
        "bwrap",
        "--die-with-parent",
        "--unshare-pid",
        "--unshare-ipc",
        "--unshare-uts",
        "--new-session",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--tmpfs",
        "/tmp",
        "--dir",
        "/home/worker",
    ]
    for p in [
        "/usr",
        "/lib",
        "/lib64",
        "/bin",
        "/etc/ssl",
        "/etc/resolv.conf",
        "/etc/hosts",
        "/etc/nsswitch.conf",
        "/etc/passwd",
    ]:
        if Path(p).exists():
            cmd += ["--ro-bind", p, p]
    for pkg in ("openpyxl", "et_xmlfile"):
        cmd += [
            "--ro-bind",
            str(Path(__import__(pkg).__file__).parent),
            "/packages/" + pkg,
        ]
    return cmd + [
        "--symlink",
        "/usr/bin/python3",
        "/tmp/python",
        "--bind",
        str(work),
        "/work",
        "--ro-bind",
        str(work / "input.xlsx"),
        "/work/input.xlsx",
        "--setenv",
        "PYTHONPATH",
        "/packages",
        "--chdir",
        "/work",
    ]


def live(work, cli, model):
    env = dict(
        HOME="/home/worker",
        PATH="/tmp:/usr/bin:/bin",
        LANG="C.UTF-8",
    )
    env.update(
        {
            k: v
            for k, v in os.environ.items()
            if k.lower() in ("https_proxy", "http_proxy", "no_proxy", "all_proxy")
        }
    )
    (cli / "sessions").mkdir()
    cmd = sandbox(work) + [
        "--bind",
        str(cli / "sessions"),
        "/home/worker/.codex/sessions",
        "--ro-bind",
        str(Path(shutil.which("codex")).resolve().parent),
        "/opt",
        "--ro-bind",
        str(Path.home() / ".codex/auth.json"),
        "/home/worker/.codex/auth.json",
        "/opt/codex",
        "exec",
        "--ignore-user-config",
        "--ignore-rules",
        "--no-subagents",
        "--skip-git-repo-check",
        "--json",
        "--sandbox",
        "workspace-write",
        "-c",
        'shell_environment_policy.inherit="none"',
        "-c",
        'shell_environment_policy.set.PYTHONPATH="/packages"',
        "-c",
        'shell_environment_policy.set.PATH="/tmp:/usr/bin:/bin"',
        "--model",
        model,
        "Read task_prompt.txt and complete the task in this directory.",
    ]
    with (cli / "session.jsonl").open("xb") as log, (cli / "stderr.log").open(
        "xb"
    ) as err:
        subprocess.run(
            cmd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=err,
            check=True,
            timeout=900,
        )
    events = [json.loads(x) for x in (cli / "session.jsonl").read_text().splitlines()]
    check(any(e.get("type") == "turn.completed" for e in events), "incomplete turn")
    return next(e["thread_id"] for e in events if e.get("type") == "thread.started")


def run(a, root):
    rows = frozen()
    db = root / "slots.sqlite"
    with sqlite3.connect(db) as con:
        con.execute(
            "CREATE TABLE IF NOT EXISTS slots(slot_id TEXT PRIMARY KEY,status TEXT,thread_id TEXT,started_at TEXT,finished_at TEXT,output_sha256 TEXT)"
        )
        con.execute("CREATE TABLE IF NOT EXISTS identity(mode,model,fixture,manifest)")
        identity = (a.mode, a.model, a.fixture, sha(MAN))
        con.execute(
            "INSERT INTO identity SELECT ?,?,?,? WHERE NOT EXISTS(SELECT 1 FROM identity)",
            identity,
        )
        check(
            con.execute("SELECT * FROM identity").fetchone() == identity,
            "run identity mismatch",
        )

    def one(s):
        sid = s["slot_id"]
        slot = root / sid
        work = slot / "work"
        cli = slot / "cli"
        out = work / "output.xlsx"
        with sqlite3.connect(db, timeout=60) as conn:
            row = conn.execute(
                "SELECT status,output_sha256 FROM slots WHERE slot_id=?", (sid,)
            ).fetchone()
            if row and row[0] == "no_submission":
                check(
                    not out.exists() and (cli / "session.jsonl").is_file(),
                    "missing-output record drift",
                )
                return 1
            if row and row[0] == "completed":
                check(
                    sha(out) == row[1]
                    and sha(work / "input.xlsx") == s["input_sha256"]
                    and (cli / "session.jsonl").is_file(),
                    "artifact drift",
                )
                return 1
            if a.mode == "live" and out.exists():
                raise RuntimeError("preserved submission, review before resume: " + sid)
            if slot.exists():
                archive = root / "previous" / sid / now().replace(":", "-")
                archive.parent.mkdir(parents=True, exist_ok=True)
                slot.rename(archive)
            work.mkdir(parents=True)
            cli.mkdir()
            shutil.copyfile(s["input"], work / "input.xlsx")
            (work / "task_prompt.txt").write_text(s["prompt"])
            conn.execute(
                "INSERT OR REPLACE INTO slots VALUES(?,?,NULL,?,NULL,NULL)",
                (sid, "running", now()),
            )
            conn.commit()
            try:
                check(len(list(work.iterdir())) == 2, "dirty workspace")
                if a.mode == "mock":
                    tid = "mock-" + sid
                    mock(s, a.fixture, out)
                    (cli / "session.jsonl").write_text(
                        json.dumps(dict(type="mock", fixture=a.fixture, thread_id=tid))
                        + "\n"
                    )
                else:
                    tid = live(work, cli, a.model)
                    if not out.exists():
                        conn.execute(
                            "UPDATE slots SET status='no_submission',thread_id=?,finished_at=? WHERE slot_id=?",
                            (tid, now(), sid),
                        )
                        return 0
                check(
                    not out.is_symlink()
                    and out.is_file()
                    and sha(work / "input.xlsx") == s["input_sha256"],
                    "bad handoff",
                )
                conn.execute(
                    "UPDATE slots SET status='completed',thread_id=?,finished_at=?,output_sha256=? WHERE slot_id=?",
                    (tid, now(), sha(out), sid),
                )
            except Exception:
                conn.execute(
                    "UPDATE slots SET status='failed',finished_at=? WHERE slot_id=?",
                    (now(), sid),
                )
                conn.commit()
                raise
        return 0

    try:
        with concurrent.futures.ThreadPoolExecutor(a.concurrency) as pool:
            if a.mode == "live":
                skipped = one(rows[0])
                for i in range(1, len(rows), a.concurrency):
                    skipped += sum(pool.map(one, rows[i : i + a.concurrency]))
            else:
                skipped = sum(pool.map(one, rows))
    finally:
        scan(root)
    with sqlite3.connect(db) as conn:
        print(
            json.dumps(
                dict(
                    skipped=skipped,
                    **dict(
                        conn.execute(
                            "SELECT status,count(*) FROM slots GROUP BY status"
                        )
                    ),
                )
            )
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("--mode", choices=["mock", "live"], required=True)
    p.add_argument("--confirm-live", action="store_true")
    p.add_argument("--model")
    p.add_argument("--auth-mode", choices=["codex-login"], default="codex-login")
    p.add_argument("--concurrency", type=int, default=1)
    p.add_argument("--fixture", choices=CASES)
    p.add_argument("--out-dir", type=Path)
    a = p.parse_args()
    if a.mode == "live":
        if not (
            a.confirm_live
            and a.model == "gpt-6-luna"
            and not a.fixture
            and (Path.home() / ".codex/auth.json").is_file()
            and 1 <= a.concurrency <= 8
        ):
            p.error(
                "live requires --confirm-live --model gpt-6-luna, codex-login, concurrency 1..8, no fixture"
            )
    else:
        a.fixture = a.fixture or "gold"
    root = (a.out_dir or ROOT / "runs" / (a.fixture or "live")).resolve()
    root.mkdir(exist_ok=True, parents=True)
    with (root / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(a, root)
