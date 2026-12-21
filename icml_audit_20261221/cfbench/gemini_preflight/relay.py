"""Single session, single destination. Signatures never leave process memory except on replay to Google."""

import copy, httpx, json, time, secrets, threading, os, socketserver
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from . import wire

MODEL = "gemini-4-carbon"
URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
PROMPT = Path(__file__).with_name("prompt.txt").read_text()
TOOLS = {"view_image", "exec_command", "write_stdin", "shell_command"}


class Rejected(Exception):
    pass


def check(ok, why):
    if not ok:
        raise Rejected(why)


def mark(path):
    with path.open("x") as f:
        f.write('{"reserved":true}\n')
        f.flush()
        os.fsync(f.fileno())


def signature(call):
    return call.get("extra_content", {}).get("google", {}).get(
        "thought_signature"
    ) or call.get("thought_signature")


class Session:
    def __init__(self, base, key, transport=None):
        if transport is None: raise RuntimeError("No external API in audit package")
        check(key, "blocked_auth")
        self.local = secrets.token_urlsafe(32)
        self.base = base
        self.key = key
        self.transport = transport
        self.n = 0
        self.started = time.monotonic()
        self.closed = False
        self.calls = {}
        self.events = []
        wire._turns.clear()
        wire._last_tools[0] = None
        mark(base / "started.json")

    def forward(self, path, token, req):
        check(
            path == "/v1/responses"
            and secrets.compare_digest(token, "Bearer " + self.local),
            "local_auth",
        )
        check(
            not self.closed and self.n < 8 and time.monotonic() - self.started < 600,
            "budget",
        )
        self.closed = True
        check(
            req.get("model") == MODEL
            and req.get("reasoning", {}).get("effort") == "high",
            "route",
        )
        check(not req.get("previous_response_id"), "partial_history")
        items = req["input"]
        check(isinstance(items, list), "input")
        users = [
            wire._text(i["content"]).strip() for i in items if i.get("role") == "user"
        ]
        check(
            PROMPT in users
            and all(
                u == PROMPT or u.startswith("<environment_context>") for u in users
            ),
            "scope",
        )
        tools = [
            t
            for t in req["tools"]
            if t.get("type") == "function" and t.get("name") in TOOLS
        ]
        names = {t["name"] for t in tools}
        check(
            "view_image" in names
            and names.intersection({"exec_command", "shell_command"}),
            "tools",
        )
        body, notes = wire.responses_to_chat(dict(req, tools=tools))
        check(not notes, "protocol")
        body["parallel_tool_calls"] = False
        hist = [c for m in body["messages"] for c in m.get("tool_calls", [])]
        results = [m["tool_call_id"] for m in body["messages"] if m["role"] == "tool"]
        check([c["id"] for c in hist] == results == list(self.calls), "id")
        for c in hist:
            check(self.calls[c["id"]] == c and signature(c), "signature")
        imgs = [
            part["image_url"]["url"]
            for m in body["messages"]
            if isinstance(m.get("content"), list)
            for part in m["content"]
            if part.get("type") == "image_url"
        ]
        check(
            all(
                i.startswith(
                    (
                        "data:image/png;base64,",
                        "data:image/jpeg;base64,",
                        "data:image/webp;base64,",
                    )
                )
                for i in imgs
            ),
            "image",
        )
        if any(c["function"]["name"] == "view_image" for c in hist):
            check(imgs, "missing_image")
        self.n += 1
        mark(self.base / f"request-{self.n}.json")
        event = dict(
            request=self.n,
            seconds=round(time.monotonic() - self.started, 3),
            replayed=len(hist),
            images=len(imgs),
            tools=[],
        )
        self.events.append(event)
        events = []
        stream = wire.ChatStream(
            lambda name, data: events.append((name, data)), MODEL, self.n
        )
        stream.start()
        done = False
        with httpx.Client(
            transport=self.transport,
            trust_env=False,
            follow_redirects=False,
            timeout=max(0.1, 600 - time.monotonic() + self.started),
        ) as cli:
            with cli.stream(
                "POST", URL, json=body, headers={"Authorization": "Bearer " + self.key}
            ) as resp:
                event["http"] = resp.status_code
                check(resp.status_code == 200, "http")
                for line in resp.iter_lines():
                    if not line.startswith("data:"):
                        continue
                    chunk = line[5:].strip()
                    if chunk == "[DONE]":
                        done = True
                        break
                    obj = json.loads(chunk)
                    if obj.get("model"):
                        check(obj["model"] == MODEL, "echo")
                        event["model"] = MODEL
                    for choice in obj.get("choices", []):
                        delta = choice.get("delta", {})
                        delta.pop("reasoning_content", None)
                        delta.pop("reasoning", None)
                    stream.feed(obj)
        check(
            done
            and stream._outcome()[0] == "completed"
            and (stream.calls or stream.message),
            "stream",
        )
        check(len(stream.calls) <= 1, "parallel")
        for acc in stream.calls.values():
            check(
                acc["id"]
                and acc["id"] not in self.calls
                and acc["name"] in names
                and signature(acc["extra"]),
                "tool_signature",
            )
            check(isinstance(json.loads(acc["arguments"]), dict), "args")
        stream.finish()
        for c in wire._turns[self.n].get("tool_calls", []):
            self.calls[c["id"]] = copy.deepcopy(c)
            event["tools"].append(dict(name=c["function"]["name"], id=c["id"]))
        event["tokens"] = {
            k: v for k, v in (stream.usage or {}).items() if type(v) == int
        }
        self.closed = not bool(stream.calls)
        return events


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        try:
            check(0 < int(self.headers["Content-Length"]) <= 12_000_000, "size")
            r = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            events = self.server.session.forward(
                self.path, self.headers.get("Authorization", ""), r
            )
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for name, e in events:
                self.wfile.write(
                    ("event: " + name + "\ndata: " + json.dumps(e) + "\n\n").encode()
                )
        except Exception as e:
            self.server.session.closed = True
            self.server.failure = (
                str(e) if isinstance(e, Rejected) else type(e).__name__
            )
            self.send_error(400)


class Channel(socketserver.UnixStreamServer):
    failure = None

    def handle_error(self, *args):
        self.failure = "transport"
