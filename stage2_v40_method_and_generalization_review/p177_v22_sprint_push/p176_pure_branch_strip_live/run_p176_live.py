raise SystemExit("Historical source only. Live execution disabled.")
import os, sys, json, time, threading, subprocess, signal, shutil, tempfile, re, hashlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

D = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
P = D.parent / "p175_pure_branch_strip_nondebt"
Q = D.parent / "p167_reverse_from_real_misses"
tasks = ["B5_011", "B4_020", "B5_027", "B9_011", "B7_018"]


def root(t):
    return P / "frozen_inputs" / t


TASK = "4cb38b85ad15e35b91060d4d344e4c6c338fc79f44c94886ecb706f6651ce6e4"
versions = ["V0_Hidden", "V1_Math", "V2_Symptom"]
models = {"Astra": "gpt-6.3-astra", "Gemini": "gemini-4-neon-high"}
lock = threading.Lock()
active = {}
stopped = set()


def sha(b):
    return hashlib.sha256(b).hexdigest()


MODEL = "gpt-6.3-astra"
FLAGS = [
    "exec",
    "--ephemeral",
    "--skip-git-repo-check",
    "--ignore-user-config",
    "--json",
    "-s",
    "workspace-write",
    "-m",
    MODEL,
    "-c",
    'model_reasoning_effort="high"',
    "-c",
    "features.multi_agent=false",
]
PROMPT = (
    "Perform one independent spreadsheet assignment. Work only in <TMP>/work. Read TASK.md and perform it on input.xlsx. "
    "Use local Python file handling and arithmetic only. No external services, other project paths, delegation or office engines. "
    "Leave exactly one completed workbook <TMP>/work/output.xlsx. Do not modify input.xlsx or TASK.md. Provide a brief factual completion message."
)


def box(w):
    virtual = "<HOME>" + "/user"
    cmd = [
        "bwrap",
        "--die-with-parent",
        "--unshare-pid",
        "--unshare-ipc",
        "--proc",
        "<PROC>",
        "--dev",
        "<DEV>",
        "--tmpfs",
        "<TMP>",
        "--tmpfs",
        "<HOME>",
        "--dir",
        virtual,
        "--dir",
        virtual + "/.codex",
    ]
    for p in ["<USR>", "<ETC>", sys.prefix, "<RUN>/systemd/resolve"]:
        if Path(p).exists():
            cmd += ["--ro-bind", p, p]
    for name in ["bin", "lib", "lib64", "sbin"]:
        cmd += ["--symlink", "usr/" + name, "/" + name]
    cmd += ["--ro-bind", str(Path(shutil.which("codex")).resolve().parent), "<CLI>"]
    for f in ["auth.json", "models_cache.json"]:
        cmd += ["--ro-bind", str(Path.home() / ".codex" / f), virtual + "/.codex/" + f]
    env = {k: v for k, v in os.environ.items() if k.lower().endswith("_proxy")}
    env.update(
        HOME=virtual,
        CODEX_HOME=virtual + "/.codex",
        PATH="<CLI>:" + sys.prefix + "<BIN>:<USR><BIN>:<BIN>",
        LANG="C.UTF-8",
        USER="user",
        SHELL="<BIN>/bash",
    )
    return (
        cmd + ["--bind", str(w), "<TMP>/work", "--chdir", "<TMP>/work", "<CLI>/codex"],
        env,
    )


def command(m, w):
    if m == "Astra":
        cmd, e = box(w)
        return (
            cmd
            + FLAGS
            + [
                PROMPT,
            ],
            e,
        )
    e = {
        k: v
        for k, v in os.environ.items()
        if k
        in [
            "HOME",
            "USER",
            "LANG",
            "PATH",
            "SHELL",
            "DBUS_SESSION_BUS_ADDRESS",
            "XDG_RUNTIME_DIR",
            "DISPLAY",
        ]
        or k.lower().endswith("_proxy")
    }
    e["PWD"] = "<TMP>/work"
    return [
        "bwrap",
        "--die-with-parent",
        "--unshare-pid",
        "--bind",
        "<ROOT>",
        "<ROOT>",
        "--proc",
        "<PROC>",
        "--dev",
        "<DEV>",
        "--tmpfs",
        "<MEDIA>",
        "--tmpfs",
        "<TMP>",
        "--bind",
        str(w),
        "<TMP>/work",
        "--chdir",
        "<TMP>/work",
        "agy",
        "--no-server",
        "--model",
        models[m],
        "--dangerously-skip-permissions",
        "--log-file",
        "<TMP>/session.log",
        "-p",
        PROMPT,
    ], e


def kill(p):
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def run(pair):
    m, task, v = pair
    R = root(task)
    slot = "_".join(pair)
    dest = D / "records" / slot
    dest.mkdir()
    rec = dict(
        model=models[m],
        task=task,
        input_sha=sha((R / v / "input.xlsx").read_bytes()),
        version=v,
        attempts=0,
        status="rate_limited",
        elapsed_s=0,
        prompt_sha=sha(PROMPT.encode()),
        task_sha=sha((R / v / "TASK.md").read_bytes()),
    )

    assert rec["task_sha"] == TASK

    def save():
        (dest / "record.json").write_text(json.dumps(rec, indent=2))

    with tempfile.TemporaryDirectory(dir="<TMP>") as tmp:
        w = Path(tmp)
        files = ["input.xlsx", "TASK.md"]
        for f in files:
            shutil.copyfile(R / v / f, w / f)
        assert sorted(f.name for f in w.iterdir()) == sorted(files)
        cmd, e = command(m, w)
        with lock:
            if m in stopped:
                return save()
            t = time.monotonic()
            rec.update(attempts=1, status="started", start=time.time())
            save()
            p = subprocess.Popen(
                cmd,
                cwd=w,
                env=e,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            active[p] = (m, rec)
            rec["pid"] = p.pid
            save()

        def timeout():
            with lock:
                if p.poll() is None:
                    rec.update(status="timeout")
                    kill(p)

        timer = threading.Timer(600, timeout)
        timer.start()
        trace = hashlib.sha256()
        try:
            for line in p.stdout:
                trace.update(line)
                if m == "Astra":
                    try:
                        event = json.loads(line)
                        typ = event.get("type")
                        item = event.get("item", {})
                        if (
                            typ == "item.completed"
                            and item.get("type") == "agent_message"
                        ):
                            rec["message_sha"] = sha(item["text"].encode())
                    except Exception:
                        typ = None
                    if typ and typ not in ["error", "turn.failed"]:
                        continue
                if re.search(
                    rb"(?i)\b429\b|resource[._ -]?exhausted|too many requests|rate.limit.exceeded|usage.limit|quota.(exceeded|limit|exhaust)|insufficient.quota|out of credits",
                    line,
                ):
                    with lock:
                        stopped.add(m)
                        rec["breaker"] = True
                        for proc, (vendor, r) in active.items():
                            if vendor == m and (proc == p or proc.poll() is None):
                                r.update(status="rate_limited")
                                kill(proc)
                    break
                if re.search(rb"(?i)reconnecting\.\.\.|retrying in \d", line):
                    with lock:
                        if m not in stopped:
                            rec.update(status="retry_blocked")
                        kill(p)
                    break
            rc = p.wait()
        finally:
            timer.cancel()
            with lock:
                active.pop(p)
                kill(p)
        out = w / "output.xlsx"
        rec.update(
            exit_code=rc,
            elapsed_s=round(time.monotonic() - t, 3),
            trace_sha=trace.hexdigest(),
            source_unchanged=all(
                (w / f).is_file() and (w / f).read_bytes() == (R / v / f).read_bytes()
                for f in files
            ),
        )
        if out.is_file() and not out.is_symlink():
            b = out.read_bytes()
            (dest / "output.xlsx").write_bytes(b)
            rec.update(output_sha=sha(b))
        if rec["status"] == "started":
            rec.update(status="submitted" if "output_sha" in rec else "no_output")
        save()
        print(slot, rec["status"], rec["elapsed_s"], flush=True)


def stage(m, ts, vs):
    if m == "Gemini":
        with tempfile.TemporaryDirectory(dir="<TMP>") as w:
            cmd, e = command(m, w)
            ver = subprocess.check_output(
                cmd[: cmd.index("agy")]
                + [
                    "sh",
                    "-ec",
                    "test -c <DEV>/null && test -c <DEV>/ptmx && <USR><BIN>/python3 -c 'import pty; pty.openpty()' && agy --version",
                ],
                cwd=w,
                env=e,
                timeout=20,
            )
            (D / "agy_version.txt").write_bytes(ver)
    with ThreadPoolExecutor(5 if m == "Astra" else 3) as pool:
        list(pool.map(run, [(m, t, v) for t in ts for v in vs]))


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:] in (["--live"], ["--continue-after-v0"])
    assert (
        sha(PROMPT.encode())
        == "c9f510f8d52b2ae6c7c2f287d1fe7c2b3d3da2eaf871406c68f9d46993adf8ad"
    )
    manifest = json.loads((P / "manifest.json").read_bytes())["sha256"]
    assert all(sha((P / k).read_bytes()) == h for k, h in manifest.items())
    from score_p176 import frozen

    frozen()
    if sys.argv[1] == "--live":
        (D / "records").mkdir()
        stage("Astra", tasks, versions[:1])
    else:
        assert {p.name for p in (D / "records").iterdir()} == {
            "Astra_" + t + "_" + versions[0] for t in tasks
        }
        for p in (D / "records").iterdir():
            rec = json.loads((p / "record.json").read_bytes())
            assert (
                rec["attempts"] == 1
                and rec["status"] != "started"
                and "exit_code" in rec
            )
    from score_p176 import advance

    advance(stage)
    from report import render

    (D / "p176_report.md").write_text(
        render(json.loads((D / "scores.json").read_bytes()))
    )
