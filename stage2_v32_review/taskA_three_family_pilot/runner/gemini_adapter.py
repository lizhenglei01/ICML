import json, os, shutil, subprocess, tempfile, time
from pathlib import Path
from contextlib import contextmanager

MODEL = "gemini-4-neon-medium"


@contextmanager
def sandbox(work, probe=False):
    with tempfile.TemporaryDirectory(dir="/tmp") as temp:
        td = Path(temp)
        home = td / "agent"
        home.mkdir(mode=0o700)
        env = dict(
            HOME="/home/worker",
            USER="worker",
            PATH="/opt/bin:/usr/bin:/bin",
            PYTHONPATH="/deps",
            LANG="C.UTF-8",
            XDG_RUNTIME_DIR="/run/user/1000",
            DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/1000/bus",
        )
        env.update(
            {
                k: v
                for k, v in os.environ.items()
                if k.lower() in ("https_proxy", "http_proxy", "no_proxy", "all_proxy")
            }
        )
        cmd = "bwrap --die-with-parent --new-session --unshare-all --share-net --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 --dev /dev --proc /proc --tmpfs /tmp --tmpfs /usr/lib/libreoffice --dir /run/user/1000".split()
        for (
            name
        ) in "ssl resolv.conf hosts nsswitch.conf localtime passwd group ca-certificates alternatives ld.so.cache machine-id".split():
            f = "/etc/" + name
            if Path(f).exists():
                cmd += ["--ro-bind", f, f]
        for pkg in ("openpyxl", "et_xmlfile"):
            cmd += [
                "--ro-bind",
                str(Path(__import__(pkg).__file__).parent),
                "/deps/" + pkg,
            ]
        for tool in ("agy", "rg"):
            cmd += [
                "--ro-bind",
                str(Path(shutil.which(tool)).resolve()),
                "/opt/bin/" + tool,
            ]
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
            "--chdir",
            "/work",
        ]
        if not probe:
            for name in ("prompt.txt", "workbook.xlsx"):
                cmd += ["--ro-bind", str(work / name), "/work/" + name]
        for name in (
            ".gemini/antigravity-unified-session",
            ".config/antigravity/credential-user-scope",
            ".gemini/antigravity-cli/installation_id",
            ".gemini/antigravity-cli/settings.json",
            ".gemini/config/config.json",
        ):
            f = Path.home() / name
            if f.exists():
                cmd += ["--ro-bind", str(f), env["HOME"] + "/" + name]
        sock = td / "bus"
        proxy = subprocess.Popen(
            [
                "xdg-dbus-proxy",
                env["DBUS_SESSION_BUS_ADDRESS"],
                str(sock),
                "--filter",
                "--talk=org.freedesktop.secrets",
            ]
        )
        try:
            for _ in range(100):
                if sock.is_socket():
                    break
                time.sleep(0.02)
            if not sock.is_socket():
                raise RuntimeError("proxy_unavailable")
            yield cmd + ["--ro-bind", str(sock), "/run/user/1000/bus"], env
        finally:
            proxy.terminate()
            proxy.wait(timeout=10)


def invoke(cmd, env, prompt, timeout):
    return subprocess.run(
        cmd
        + [
            "agy",
            "--no-server",
            "--model",
            MODEL,
            "--output-format",
            "stream-json",
            "--disable-slash-commands",
            "--mode",
            "auto",
            "--sandbox",
            "--print-timeout",
            str(timeout) + "s",
            "-p",
            prompt,
        ],
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=timeout,
    )


def execute(w, cli, a):
    if a.model != MODEL or a.timeout != 900:
        raise ValueError("unexpected configuration")
    with sandbox(w) as (cmd, env):
        try:
            p = invoke(
                cmd,
                env,
                "Read prompt.txt and complete the task using workbook.xlsx in this directory.",
                900,
            )
            data = p.stdout
            error = None if not p.returncode else "cli_exit_" + str(p.returncode)
        except subprocess.TimeoutExpired as exc:
            data = exc.stdout or b""
            error = "timeout"
    events = []
    for line in data.splitlines():
        try:
            events.append(json.loads(line))
        except ValueError:
            error = error or "invalid_stream"
    models = {x["init"].get("model") for x in events if "init" in x}
    actual = next(iter(models)) if len(models) == 1 else None
    result = next((x["result"] for x in reversed(events) if "result" in x), {})
    steps = {}
    for x in events:
        if "step_update" in x:
            s = x["step_update"]
            steps.setdefault(s["step_index"], {}).update(s)
    summary = [
        dict(
            index=i,
            type=s.get("step_type"),
            state=s.get("state"),
            fields=sorted(s),
            usage=s.get("usage"),
        )
        for i, s in steps.items()
    ]
    (cli / "telemetry.json").write_text(
        json.dumps(
            dict(
                model=actual,
                status=result.get("status"),
                turns=result.get("num_turns"),
                steps=summary,
            ),
            indent=2,
        )
    )
    if actual != MODEL:
        error = error or "runtime_model_unverified"
    if result.get("status") != "SUCCESS":
        error = error or "incomplete_turn"
    return dict(
        actual_model=actual,
        usage=result.get("usage"),
        api_requests=result.get("num_requests"),
        tool_calls=sum(
            s["type"]
            not in (
                "user_input",
                "agent_response",
                "thinking",
                "planner_response",
                "system_message",
            )
            for s in summary
        ),
        adapter_error=error,
    )
