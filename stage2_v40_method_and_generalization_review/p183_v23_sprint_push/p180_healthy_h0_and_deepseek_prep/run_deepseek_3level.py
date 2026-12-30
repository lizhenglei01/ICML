raise SystemExit("Archived for review only. Execution disabled.")
import sys

sys.dont_write_bytecode = True
from score_h0 import D, T, TASK, VER, H, public, digest, Path, json, tempfile
import argparse, subprocess, os, time, signal, zipfile, stat

PROMPT = (
    "Perform one independent spreadsheet assignment. Work only in <TMP>/work. Read TASK.md and perform it on input.xlsx. "
    "Use local Python file handling and arithmetic only. No external services, other project paths, delegation or office engines. "
    "Leave exactly one completed workbook <TMP>/work/output.xlsx. Do not modify input.xlsx or TASK.md. Provide a brief factual completion message."
)


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "run_python",
            "description": "Run Python in <TMP>/work. Use openpyxl to inspect or edit <TMP>/work/output.xlsx; save there.",
            "parameters": {
                "type": "object",
                "properties": {"code": {"type": "string"}},
                "required": ["code"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_shell",
            "description": "Run a shell command in <TMP>/work. Only files mounted in <TMP>/work are available.",
            "parameters": {
                "type": "object",
                "properties": {"command": {"type": "string"}},
                "required": ["command"],
                "additionalProperties": False,
            },
        },
    },
]
VERS = VER[:3] + [H]


def metadata():
    p = Path("<CONFIG_FILE>")
    s = p.lstat()
    return dict(
        regular=stat.S_ISREG(s.st_mode),
        nonempty=s.st_size > 0,
        mode=oct(stat.S_IMODE(s.st_mode)),
        owner=s.st_uid == os.getuid(),
        file_keys="unverified (stat only)",
        process_key_present="DEEPSEEK_API_KEY" in os.environ,
    )


def tool(w, name, args, limit):
    cmd = [
        "bwrap",
        "--die-with-parent",
        "--new-session",
        "--unshare-all",
        "--cap-drop",
        "ALL",
        "--proc",
        "<PROC>",
        "--dev",
        "<DEV>",
        "--tmpfs",
        "<TMP>",
    ]
    for path in dict.fromkeys(["<USR>", "<BIN>", "<LIB>", "<LIB64>", sys.prefix]):
        cmd += ["--ro-bind", path, path]
    cmd += ["--bind", str(w), "<TMP>/work", "--chdir", "<TMP>/work"]
    for n in ["input.xlsx", "TASK.md"]:
        cmd += ["--ro-bind", str(w / n), "<TMP>/work/" + n]
    if name == "run_python":
        cmd += [sys.executable, "-B", "-c", args["code"]]
    elif name == "run_shell":
        cmd += ["<BIN>/bash", "-c", args["command"]]
    else:
        raise ValueError()
    proc = subprocess.run(
        cmd,
        env=dict(PATH=sys.prefix + "<BIN>:<SYSTEM_BIN>:<BIN>", HOME="<TMP>", LANG="C.UTF-8"),
        capture_output=True,
        timeout=limit,
    )
    return f"exit={proc.returncode}\n" + (proc.stdout + proc.stderr)[:30000].decode(
        errors="replace"
    )


def timeout(*args):
    raise TimeoutError()


def run(t, v, live=False):
    start = time.monotonic()

    def left():
        n = 600 - (time.monotonic() - start)
        if n <= 0:
            raise TimeoutError()
        return n

    b = public(t, v, "input.xlsx")
    q = public(t, v, "TASK.md")
    assert digest(q) == TASK
    messages = [dict(role="user", content=PROMPT)]
    payload = dict(
        model="deepseek-v4-pro",
        messages=messages,
        tools=TOOLS,
        thinking={"type": "enabled"},
        reasoning_effort="high",
    )
    r = dict(
        task=t,
        version=v,
        model=payload["model"],
        attempts=int(live),
        attempt_limit=1,
        timeout_limit=600,
        new_calls=0,
        input_sha=digest(b),
        task_sha=TASK,
        prompt_sha=digest(PROMPT.encode()),
        request_sha=digest(json.dumps(payload, sort_keys=True).encode()),
        tool_schema=TOOLS,
        trace=[],
        status="started",
    )
    if live:
        import urllib.request as http

        class NoRedirect(http.HTTPRedirectHandler):
            def redirect_request(self, *args):
                return None

        opener = http.build_opener(http.ProxyHandler({}), NoRedirect)
        token = os.environ["DEEPSEEK_API_KEY"]
        dest = D / "records" / t / v
        dest.mkdir(parents=True, exist_ok=False)
        record = dest / "record.json"
        record.write_text(json.dumps(r))
        signal.signal(signal.SIGALRM, timeout)
        signal.alarm(600)
    try:
        with tempfile.TemporaryDirectory(prefix="p180-deepseek-") as td:
            w = Path(td)
            (w / "input.xlsx").write_bytes(b)
            (w / "TASK.md").write_bytes(q)
            if not live:
                a = tool(
                    w,
                    "run_python",
                    dict(
                        code="import hashlib,openpyxl;print(hashlib.sha256(open('input.xlsx','rb').read()).hexdigest())"
                    ),
                    left(),
                )
                c = tool(w, "run_shell", dict(command="sha256sum TASK.md"), left())
                if (
                    a.strip() != "exit=0\n" + digest(b)
                    or c.strip() != "exit=0\n" + TASK + "  TASK.md"
                ):
                    raise RuntimeError((a, c))
                r.update(status="dry-run", sandbox_checks=["run_python", "run_shell"])
            while live:
                req = http.Request(
                    "<ENDPOINT>",
                    json.dumps(payload).encode(),
                    {
                        "Authorization": "<AUTH_SCHEME> " + token,
                        "Content-Type": "application/json",
                    },
                )
                r["new_calls"] += 1
                with opener.open(req, timeout=left()) as response:
                    reply = json.load(response)
                choice = reply["choices"][0]
                msg = choice["message"]
                messages.append(msg)
                entry = dict(
                    usage=reply.get("usage"), finish=choice["finish_reason"], tools=[]
                )
                r["trace"].append(entry)
                if not msg.get("tool_calls"):
                    if entry["finish"] != "stop":
                        raise ValueError()
                    break
                for call in msg["tool_calls"]:
                    fn = call["function"]
                    try:
                        result = tool(
                            w, fn["name"], json.loads(fn["arguments"]), left()
                        )
                    except (ValueError, KeyError, TypeError):
                        result = "Invalid tool arguments"
                    entry["tools"].append(
                        dict(name=fn["name"], result_sha=digest(result.encode()))
                    )
                    messages.append(
                        dict(role="tool", tool_call_id=call["id"], content=result)
                    )
            r["source_unchanged"] = (w / "input.xlsx").read_bytes() == b and (
                w / "TASK.md"
            ).read_bytes() == q
            if live:
                out = w / "output.xlsx"
                if (
                    not r["source_unchanged"]
                    or out.is_symlink()
                    or not out.is_file()
                    or not zipfile.is_zipfile(out)
                ):
                    raise ValueError()
                data = out.read_bytes()
                left()
                with (dest / "output.xlsx").open("xb") as f:
                    f.write(data)
                r.update(output_sha=digest(data), status="completed")
    except Exception as e:
        if not live:
            raise
        r.update(status="failed", error=type(e).__name__)
    finally:
        if live:
            signal.alarm(0)
            r.update(elapsed_s=time.monotonic() - start)
            record.write_text(json.dumps(r, indent=2))
    return r


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--task", choices=T)
    p.add_argument("--version", choices=VERS)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true")
    mode.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    if args.live and not (args.task and args.version):
        p.error("Specify one task and version")
    for t in [args.task] if args.task else T[:3]:
        for v in [args.version] if args.version else VERS:
            print(json.dumps(run(t, v, args.live)))
