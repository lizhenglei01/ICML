import os, subprocess, json, shutil
from pathlib import Path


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
    cmd += ["--tmpfs","/usr/lib/libreoffice"]
    return cmd + [
        "--symlink",
        "/usr/bin/python3",
        "/tmp/python",
        "--bind",
        str(work),
        "/work",
        "--ro-bind",
        str(work / "workbook.xlsx"),
        "/work/workbook.xlsx",
        "--ro-bind",
        str(work / "prompt.txt"),
        "/work/prompt.txt",
        "--setenv",
        "PYTHONPATH",
        "/packages",
        "--chdir",
        "/work",
    ]


def execute(work, cli, a):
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
        "--ro-bind",
        str(Path(shutil.which("rg")).resolve()),
        "/tmp/rg",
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
        "--cd",
        "/work",
        "--model",
        a.model,
        "-c",
        "model_reasoning_effort=" + json.dumps(a.effort),
        "Read prompt.txt and complete the task using workbook.xlsx in this directory.",
    ]
    # Stream even partial events on timeout, malformed JSON or nonzero exit.
    log = cli / "events.jsonl"
    with log.open("xb") as stdout, (cli / "stderr.log").open("xb") as stderr:
        proc = subprocess.run(
            cmd, env=env, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
            timeout=a.timeout
        )
    (cli / "returncode").write_text(str(proc.returncode))
    events = [json.loads(line) for line in log.read_bytes().splitlines()]
    if proc.returncode or not any(e.get("type") == "turn.completed" for e in events):
        raise RuntimeError("incomplete turn")
    return dict(
        thread_id=next(
            e["thread_id"] for e in events if e.get("type") == "thread.started"
        ),
        tool_calls=sum(
            e.get("type") == "item.completed"
            and e.get("item", {}).get("type") == "command_execution"
            for e in events
        ),
        usage=next(e.get("usage") for e in events if e.get("type") == "turn.completed"),
    )
