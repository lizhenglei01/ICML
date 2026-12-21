"""Private Antigravity checkpoints. One CLI launch per explicit invocation.
No implicit retries. The dispatcher's slot lock and call cap apply to resumes too.
"""

import fcntl, hashlib, json, os, re, shutil, subprocess, tempfile, time
from pathlib import Path
from contextlib import contextmanager

UUID = re.compile(r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}")
MODEL = "gemini-4-carbon-high"


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def save(p, data):
    with tempfile.NamedTemporaryFile(dir=p.parent, delete=False, mode="w") as f:
        json.dump(data, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, p)
    fd = os.open(p.parent, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def require(condition, msg):
    if not condition:
        raise RuntimeError(msg)


def private(d):
    require(not d.is_symlink(), "unsafe directory")
    d.mkdir(mode=0o700, exist_ok=True)
    return d


def checkpoint_id(a, record):
    folder = a / "cli" / "conversations"
    require(not folder.is_symlink() and not (a / "cli").is_symlink(), "unsafe history")
    ids = [
        p.stem
        for p in folder.glob("*.pb")
        if UUID.fullmatch(p.stem)
        and not p.is_symlink()
        and p.is_file()
        and p.stat().st_size
    ]
    require(len(ids) == 1, "missing or ambiguous native conversation")
    cid = ids[0]
    require(
        not record.get("conversation_id") or cid == record["conversation_id"],
        "conversation mismatch",
    )
    if record.get("history_sha"):
        require(
            digest(folder / (cid + ".pb")) == record["history_sha"], "history changed"
        )
    return cid


@contextmanager
def sandbox(a, pub, fake=None):
    # Never persist the login environment. Mount only per-case conversation data.
    work = private(a / "work")
    for name in ("input", "output"):
        private(work / name)
    require(not (work / "TASK.md").is_symlink(), "unsafe prompt path")
    cli = private(a / "cli")
    with tempfile.TemporaryDirectory(dir="/tmp") as temp:
        td = Path(temp)
        home = private(td / "agent")
        env = dict(
            HOME="/home/worker",
            USER="worker",
            PATH="/opt/bin:/usr/bin:/bin",
            PYTHONPATH="/deps",
            LANG="C.UTF-8",
            XDG_RUNTIME_DIR="/run/user/UID",
        )
        cmd = "bwrap --die-with-parent --new-session --unshare-all --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 --dev /dev --proc /proc --tmpfs /tmp --dir /run/user/UID".split()
        for p in [
            "ssl",
            "resolv.conf",
            "hosts",
            "nsswitch.conf",
            "localtime",
            "passwd",
            "group",
            "ca-certificates",
            "alternatives",
            "ld.so.cache",
            "machine-id",
        ]:
            if Path("/etc/" + p).exists():
                cmd += ["--ro-bind", "/etc/" + p, "/etc/" + p]
        for p in ("openpyxl", "et_xmlfile"):
            cmd += ["--ro-bind", str(Path(__import__(p).__file__).parent), "/deps/" + p]
        for tool in ["agy", "rg"]:
            binary = (
                fake if fake and tool == "agy" else Path(shutil.which(tool)).resolve()
            )
            cmd += ["--ro-bind", str(binary), "/opt/bin/" + tool]
        cmd += [
            "--ro-bind",
            "/usr/bin/python3",
            "/opt/bin/python",
            "--bind",
            str(home),
            env["HOME"],
            "--bind",
            str(work),
            "/work",
            "--ro-bind",
            str(pub / "input"),
            "/work/input",
            "--ro-bind",
            str(pub / "TASK.md"),
            "/work/TASK.md",
            "--chdir",
            "/work",
        ]
        for name in ("conversations", "brain", "media_cas"):
            cmd += [
                "--bind",
                str(private(cli / name)),
                env["HOME"] + "/.gemini/antigravity-cli/" + name,
            ]
        if fake:
            cmd += [
                "--ro-bind",
                str(Path(shutil.which("agy")).resolve()),
                "/opt/bin/list-agy",
            ]
        proxy = None
        try:
            if not fake:
                env.update(
                    {
                        k: v
                        for k, v in os.environ.items()
                        if k.lower()
                        in ("https_proxy", "http_proxy", "all_proxy", "no_proxy")
                    }
                )
                cmd += ["--share-net"]
                for name in [
                    ".gemini/antigravity-unified-session",
                    ".config/antigravity/credential-user-scope",
                    ".gemini/antigravity-cli/installation_id",
                    ".gemini/antigravity-cli/settings.json",
                    ".gemini/config/config.json",
                ]:
                    f = Path.home() / name
                    if f.exists():
                        cmd += ["--ro-bind", str(f), str(f)]
                env["DBUS_SESSION_BUS_ADDRESS"] = "unix:path=/run/user/UID/bus"
                proxy = subprocess.Popen(
                    [
                        "xdg-dbus-proxy",
                        "unix:path=/run/user/UID/bus",
                        str(td / "bus"),
                        "--filter",
                        "--talk=org.freedesktop.secrets",
                    ]
                )
                for _ in range(100):
                    if (td / "bus").exists():
                        break
                    time.sleep(0.02)
                cmd += ["--ro-bind", str(td / "bus"), "/run/user/UID/bus"]
            yield cmd, env
        finally:
            if proxy:
                proxy.terminate()
                proxy.wait(timeout=10)


def launch(a, s, *, resume, reserve, fake=None, timeout=1260, started=None):
    """reserve must durably debit one authorized CLI invocation before Popen."""
    if not fake: raise RuntimeError("Real CLI disabled in audit snapshot")
    a = Path(a).absolute()
    a.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not resume:
        a.mkdir(mode=0o700)
    require(a.is_dir() and not a.is_symlink(), "invalid attempt")
    with (a / "checkpoint.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        pub = Path(s["public"]).resolve()
        task = pub / "TASK.md"
        binding = dict(
            case=s["case"],
            slot=s["slot"],
            model=MODEL,
            input=digest(pub / "input/model.xlsx"),
            prompt=digest(task),
            simulation=bool(fake),
        )
        require(
            binding["input"] == s["input_sha256"]
            and binding["prompt"] == s["task_sha256"],
            "frozen input changed",
        )
        state = a / "checkpoint.json"
        cid = None
        n = 1
        if resume:
            require(state.is_file(), "no checkpoint")
            prev = json.loads(state.read_text())
            require(
                prev["binding"] == binding
                and prev["phase"] in ("interrupted", "running"),
                "wrong or finished checkpoint",
            )
            cid = checkpoint_id(a, prev)
            n = prev["turn"] + 1
            require((a / "work/output").is_dir(), "missing workspace")
        with sandbox(a, pub, fake) as (cmd, env):
            if resume:
                index = subprocess.run(
                    cmd + ["agy", "conversations", "list", "--limit", "0"],
                    capture_output=True,
                    env=env,
                    timeout=20,
                )
                require(
                    index.returncode == 0
                    and cid.encode() in index.stdout + index.stderr,
                    "CLI cannot find checkpoint",
                )
            args = [
                "agy",
                "--no-server",
                "--model",
                MODEL,
                "--output-format",
                "json",
                "--disable-slash-commands",
                "--mode",
                "auto",
                "--sandbox",
                "--print-timeout",
                "1200s",
            ]
            if resume:
                args += ["--resume", cid]
            args += [
                "-p",
                (
                    "Continue the interrupted task in /work using TASK.md and your saved progress. Finish the requested output."
                    if resume
                    else task.read_text()
                ),
            ]
            require(shutil.disk_usage(a).free > 2**30, "disk fuse")
            reserve(s, n, cid)
            record = dict(
                binding=binding,
                turn=n,
                phase="running",
                conversation_id=cid,
                started=time.time(),
            )
            save(state, record)
            log = a / f"turn_{n:03d}.json"
            save(log, record)
            p = subprocess.Popen(
                cmd + args,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            if started:
                started.set()
            try:
                b, e = p.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                p.kill()
                b, e = p.communicate()
            try:
                j = json.loads(b)
            except ValueError:
                j = {}
            if not isinstance(j, dict):
                j = {}
            returned = j.get("conversation_id")
            ok = p.returncode == 0 and j.get("status") == "SUCCESS" and bool(returned)
            record.update(
                rc=p.returncode,
                end=time.time(),
                quota=b"RESOURCE_EXHAUSTED" in e + b
                or b"Individual quota reached" in e + b,
                usage=j.get("usage"),
                stdout_sha=hashlib.sha256(b).hexdigest(),
                stderr_sha=hashlib.sha256(e).hexdigest(),
            )
            record["phase"] = "interrupted"
            if returned and (
                not UUID.fullmatch(str(returned)) or cid and cid != returned
            ):
                record["phase"] = "identity_error"
            else:
                record["conversation_id"] = returned or cid
                try:
                    found = checkpoint_id(a, record)
                    record.update(
                        conversation_id=found,
                        history_sha=digest(a / "cli/conversations" / (found + ".pb")),
                    )
                    if ok:
                        record["phase"] = "completed"
                except RuntimeError:
                    record["phase"] = "missing_history"
            save(log, record)
            save(state, record)
            return record
