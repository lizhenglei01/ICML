#!/usr/bin/env python3
"""Host-side OpenAI-compatible tool loop; tools run in a minimal bwrap /work."""
import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-reasoner")
API = "https://api.deepseek.com/chat/completions"
TOOLS = [{"type": "function", "function": {"name": "run_python", "description": "Run Python in /work. Use openpyxl to inspect or edit /work/output.xlsx; save there.", "parameters": {"type": "object", "properties": {"code": {"type": "string"}}, "required": ["code"], "additionalProperties": False}}}, {"type": "function", "function": {"name": "run_shell", "description": "Run a shell command in /work. Only files mounted in /work are available.", "parameters": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"], "additionalProperties": False}}}]

def key_from_private_file():
    # Never put the key in a child environment, argument, exception, log, or report.
    values = {}
    for line in Path("/home/lzl/.config/deepseek/env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            values[k.strip()] = v.strip().strip("\"'")
    key = values.get("DEEPSEEK_API_KEY") or values.get("DEEPSEEK_KEY")
    if not key:
        raise RuntimeError("private API credential unavailable")
    return key

def request(messages, key):
    data = json.dumps({"model": MODEL, "messages": messages, "tools": TOOLS, "tool_choice": "auto", "stream": False}).encode()
    req = urllib.request.Request(API, data=data, headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=120) as response:
        return json.loads(response.read())

def bwrap(work):
    return ["bwrap", "--die-with-parent", "--new-session", "--unshare-pid", "--clearenv",
            "--ro-bind", "/usr", "/usr", "--ro-bind", "/lib", "/lib", "--ro-bind", "/lib64", "/lib64", "--ro-bind", "/bin", "/bin", "--ro-bind", "/etc", "/etc",
            "--proc", "/proc", "--dev", "/dev", "--dir", "/home", "--dir", "/home/lzl", "--ro-bind", "/home/lzl/anaconda3", "/home/lzl/anaconda3",
            "--bind", str(work), "/work", "--tmpfs", "/tmp", "--setenv", "PATH", "/home/lzl/anaconda3/bin:/usr/bin:/bin", "--setenv", "HOME", "/tmp",
            "--chdir", "/work"]

def run_tool(work, name, args):
    if name == "run_python":
        command = ["/home/lzl/anaconda3/bin/python", "-c", args["code"]]
    elif name == "run_shell":
        command = ["/bin/bash", "-lc", args["command"]]
    else:
        return "unsupported tool"
    cp = subprocess.run(bwrap(work) + command, capture_output=True, text=True, timeout=120)
    # Tool output is sent to the model but never copied to a host log.
    return json.dumps({"exit_code": cp.returncode, "stdout": cp.stdout[-12000:], "stderr": cp.stderr[-4000:]}, ensure_ascii=False)

def main():
    work = ROOT / "live" / "deepseek" / "work"
    if not (work / "TASK.md").is_file() or not (work / "output.xlsx").is_file():
        raise RuntimeError("prepared /work inputs are missing")
    key = key_from_private_file()
    messages = [{"role": "system", "content": "Complete the workbook task in /work. Use tools to inspect TASK.md and output.xlsx, preserve workbook content, and save the submitted workbook as /work/output.xlsx. Never seek files outside /work."}, {"role": "user", "content": "Read TASK.md and complete the workbook in output.xlsx. Return a brief completion note."}]
    started = time.monotonic()
    for _ in range(24):
        response = request(messages, key)
        msg = response["choices"][0]["message"]
        messages.append(msg)
        calls = msg.get("tool_calls") or []
        if not calls:
            print(json.dumps({"model": MODEL, "elapsed_seconds": round(time.monotonic()-started, 2), "status": "ok", "assistant_note": (msg.get("content") or "")[-2000:]}, ensure_ascii=False))
            return
        for call in calls:
            args = json.loads(call["function"]["arguments"])
            output = run_tool(work, call["function"]["name"], args)
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": output})
    raise RuntimeError("tool-call limit reached")

if __name__ == "__main__":
    main()
