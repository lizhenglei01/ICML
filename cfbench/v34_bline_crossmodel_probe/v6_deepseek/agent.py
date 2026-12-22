#!/usr/bin/env python3
"""Host-side OpenAI-compatible tool loop; tools run in a minimal bwrap /work."""
import json
import os
import re
import subprocess
import time
import urllib.request
import urllib.error
import socket
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-reasoner")
WORK = Path(os.environ.get("DEEPSEEK_WORK", str(ROOT / "live/deepseek/work")))
SESSION = Path(os.environ.get("DEEPSEEK_SESSION", str(ROOT / "live/deepseek/session.jsonl")))
API = "https://api.deepseek.com/chat/completions"
TOOLS = [{"type": "function", "function": {"name": "run_python", "description": "Run Python in /work. Use openpyxl to inspect or edit /work/output.xlsx; save there.", "parameters": {"type": "object", "properties": {"code": {"type": "string"}}, "required": ["code"], "additionalProperties": False}}}, {"type": "function", "function": {"name": "run_shell", "description": "Run a shell command in /work. Only files mounted in /work are available.", "parameters": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"], "additionalProperties": False}}}]

def key_from_private_file():
    # Never put the key in a child environment, argument, exception, log, or report.
    values = {}
    for line in Path("/home/lzl/.config/deepseek/env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            k = k.strip()
            if k.startswith("export "):
                k = k[len("export "):].strip()
            values[k] = v.strip().strip("\"'")
    key = values.get("DEEPSEEK_API_KEY") or values.get("DEEPSEEK_KEY")
    if not key:
        raise RuntimeError("private API credential unavailable")
    return key

def request(messages, key):
    data = json.dumps({"model": MODEL, "messages": messages, "tools": TOOLS, "tool_choice": "auto", "stream": False}).encode()
    req = urllib.request.Request(API, data=data, headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"}, method="POST")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=180) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as exc:
            body = redact(exc.read().decode("utf-8", "replace"))[:500]
            if exc.code == 429 or 500 <= exc.code < 600:
                if attempt < 2:
                    time.sleep(2 ** attempt)
                    continue
            raise RuntimeError(f"http_status={exc.code} error_type=HTTPError summary={body}") from None
        except (TimeoutError, socket.timeout, urllib.error.URLError) as exc:
            reason = getattr(exc, "reason", exc)
            if attempt < 2 and isinstance(reason, (TimeoutError, socket.timeout, OSError)):
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(f"http_status=unavailable error_type={type(exc).__name__} summary={redact(reason)[:300]}") from None

def redact(value):
    value = re.sub(r"sk-[A-Za-z0-9_-]+", "[REDACTED]", str(value))
    return re.sub(r"Bearer\s+\S+", "Bearer [REDACTED]", value, flags=re.IGNORECASE)

def record(event):
    SESSION.parent.mkdir(parents=True, exist_ok=True)
    with SESSION.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")

def bwrap(work):
    (work / ".tmp").mkdir(exist_ok=True)
    return ["bwrap", "--die-with-parent", "--new-session", "--unshare-pid", "--clearenv",
            "--ro-bind", "/usr", "/usr", "--ro-bind", "/lib", "/lib", "--ro-bind", "/lib64", "/lib64", "--ro-bind", "/bin", "/bin", "--ro-bind", "/etc", "/etc",
            "--proc", "/proc", "--dev", "/dev", "--dir", "/home", "--dir", "/home/lzl", "--ro-bind", "/home/lzl/anaconda3", "/home/lzl/anaconda3",
            "--bind", str(work), "/work", "--symlink", "/work/.tmp", "/tmp", "--setenv", "PATH", "/home/lzl/anaconda3/bin:/usr/bin:/bin", "--setenv", "HOME", "/tmp",
            "--chdir", "/work"]

def run_tool(work, name, args):
    if name == "run_python":
        command = ["/home/lzl/anaconda3/bin/python", "-c", args["code"]]
    elif name == "run_shell":
        command = ["/bin/bash", "-lc", args["command"]]
    else:
        return "unsupported tool"
    try:
        cp = subprocess.run(bwrap(work) + command, capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired as exc:
        def decode(x):
            if isinstance(x, bytes): return x.decode("utf-8", "replace")
            return x or ""
        return json.dumps({"exit_code": 124, "stdout": redact(decode(exc.stdout))[-12000:], "stderr": "tool timed out after 120s"}, ensure_ascii=False)
    # Tool output is sent to the model but never copied to a host log.
    return json.dumps({"exit_code": cp.returncode, "stdout": cp.stdout[-12000:], "stderr": cp.stderr[-4000:]}, ensure_ascii=False)

def main():
    work = WORK
    if not (work / "TASK.md").is_file() or not (work / "output.xlsx").is_file():
        raise RuntimeError("prepared /work inputs are missing")
    key = key_from_private_file()
    messages = [{"role": "system", "content": "Complete the workbook task in /work. Use tools to inspect TASK.md and output.xlsx, preserve workbook content, and save the submitted workbook as /work/output.xlsx. Never seek files outside /work."}, {"role": "user", "content": "Read TASK.md and complete the workbook in output.xlsx. Return a brief completion note."}]
    started = time.monotonic()
    try:
        for turn in range(80):
            response = request(messages, key)
            msg = response["choices"][0]["message"]
            msg = json.loads(redact(json.dumps(msg, ensure_ascii=False)))
            messages.append(msg)
            record({"turn": turn, "role": "assistant", "message": msg})
            calls = msg.get("tool_calls") or []
            if not calls:
                print(json.dumps({"model": MODEL, "elapsed_seconds": round(time.monotonic()-started, 2), "status": "ok", "assistant_note": redact((msg.get("content") or "")[-2000:])}, ensure_ascii=False))
                return
            for call in calls:
                args = json.loads(call["function"]["arguments"])
                output = redact(run_tool(work, call["function"]["name"], args))
                record({"turn": turn, "role": "tool", "tool_name": call["function"]["name"], "content": output})
                messages.append({"role": "tool", "tool_call_id": call["id"], "content": output})
        print(json.dumps({"model": MODEL, "elapsed_seconds": round(time.monotonic()-started, 2), "status": "budget_exhausted", "error_type": "budget_exhausted", "error": "80 tool-call turns exhausted"}, ensure_ascii=False))
        return
    except Exception as exc:
        print(json.dumps({"model": MODEL, "elapsed_seconds": round(time.monotonic()-started, 2), "status": "failed", "error_type": type(exc).__name__, "error": redact(str(exc))[:700]}, ensure_ascii=False))
        return

if __name__ == "__main__":
    main()
