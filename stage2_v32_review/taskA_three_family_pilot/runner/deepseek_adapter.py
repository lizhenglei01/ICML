import os, json, time, subprocess, urllib.request, urllib.parse, resource
from pathlib import Path
from codex_adapter import sandbox

TOOL = dict(
    type="function",
    function=dict(
        name="python",
        description="Run isolated Python with openpyxl in /work, files persist.",
        parameters=dict(
            type="object", properties=dict(code=dict(type="string")), required=["code"]
        ),
    ),
)


def credential():
    key = os.getenv("DEEPSEEK_API_KEY")
    if key:
        return key
    raise RuntimeError("missing credential")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def http(url, headers, body, timeout):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers)
    with urllib.request.build_opener(NoRedirect).open(req, timeout=timeout) as resp:
        return json.load(resp)


def python_tool(w, code, timeout):
    cmd = sandbox(w) + [
        "--unshare-net",
        "--unshare-user",
        "--cap-drop",
        "ALL",
        "/usr/bin/prlimit",
        "--cpu=20",
        "--as=1073741824",
        "--fsize=67108864",
        "--nproc=64",
        "--",
        "/usr/bin/python3",
        "-c",
        code,
    ]
    proc = subprocess.run(
        cmd,
        env=dict(HOME="/tmp", PATH="/tmp:/usr/bin:/bin", LANG="C.UTF-8"),
        capture_output=True,
        timeout=min(30, timeout),
    )
    return (proc.stdout + proc.stderr)[:12000].decode(errors="replace")


def execute(w, a, transport=http, key=None):
    usage=[];count=0;requests=0;actual=None
    try:
        token = key or credential()
        url = a.base_url.rstrip("/") + "/chat/completions"
        u = urllib.parse.urlsplit(url)
        if u.scheme != "https" or not u.hostname or u.username or u.query or u.fragment:
            raise ValueError()
        headers = {
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
        }
        msgs = [
            dict(
                role="user",
                content="Use Python and openpyxl on workbook.xlsx in /work. Write output.xlsx and decision.json there.\n"
                + (w / "prompt.txt").read_text(),
            )
        ]
        end = time.monotonic() + a.timeout
        usage = []
        count = 0

        def remaining():
            left = end - time.monotonic()
            if left <= 0:
                raise TimeoutError()
            return left

        for _ in range(24):
            requests+=1
            response = transport(
                url,
                headers,
                dict(model=a.model, messages=list(msgs), tools=[TOOL]),
                remaining(),
            )
            if token in json.dumps(response):
                raise ValueError()
            actual=response.get("model")
            choice = response["choices"][0]
            msg = choice["message"]
            msgs.append(msg)
            usage.append(
                {
                    k: v
                    for k, v in response.get("usage", {}).items()
                    if k in ("prompt_tokens", "completion_tokens", "total_tokens")
                    and type(v) == int
                }
            )
            if not msg.get("tool_calls"):
                if choice.get("finish_reason") != "stop":
                    raise ValueError()
                return dict(tool_calls=count, usage=usage,api_requests=len(usage),actual_model=response.get("model"))
            for call in msg["tool_calls"]:
                fn = call["function"]
                if fn["name"] != "python":
                    raise ValueError()
                content = python_tool(
                    w, json.loads(fn["arguments"])["code"], remaining()
                )
                count += 1
                msgs.append(dict(role="tool", tool_call_id=call["id"], content=content))
        return dict(api_requests=requests,usage=usage,actual_model=actual,tool_calls=count,adapter_error="turn_limit")
    except Exception as exc:
        if key is not None:raise RuntimeError("DeepSeek execution failed") from None
        return dict(api_requests=requests,usage=usage,actual_model=actual,tool_calls=count,adapter_error=type(exc).__name__,http_status=getattr(exc,"code",None) if type(getattr(exc,"code",None))==int else None)
