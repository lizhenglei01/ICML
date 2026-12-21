"""Offline fixtures and in-memory HTTP transport. Never constructs a live HTTP transport."""

import httpx, json, tempfile, sys, os, shutil, subprocess, hashlib, copy, secrets
from pathlib import Path
from . import relay
from .relay import MODEL, PROMPT, Session, Rejected, URL
from .launch import run, HERE, fingerprint
from .fixture import fixture, validate, sha, load_workbook


def fake(payload):
    return httpx.Response(
        200,
        content=(
            "".join(
                "data: "
                + json.dumps(
                    dict(model=MODEL, choices=[dict(delta=d, finish_reason=r)])
                )
                + "\n\n"
                for d, r in payload
            )
            + "data: [DONE]\n\n"
        ).encode(),
    )


def reply(name=None, args=None, i=1):
    if not name:
        return fake([({"content": "done"}, "stop")])
    s = json.dumps(args)
    fn = dict(
        index=0,
        id="mock" + str(i),
        type="function",
        function=dict(name=name, arguments=s[:3]),
        extra_content={"google": {"thought_signature": secrets.token_hex(12)}},
    )
    return fake(
        [
            ({"tool_calls": [fn]}, None),
            (
                {"tool_calls": [dict(index=0, function=dict(arguments=s[3:]))]},
                "tool_calls",
            ),
        ]
    )


def mock_loop(root):
    meta = fixture(root)
    n = meta["code"]
    count = []

    def mock(r):
        b = json.loads(r.content)
        calls = [c for m in b["messages"] for c in m.get("tool_calls", [])]
        assert len(calls) == len(count) and all(relay.signature(c) for c in calls)
        count.append(1)
        i = len(count)
        if i == 1:
            return reply("view_image", {"path": "/mnt/workspace/code.png"})
        if i == 2:
            return reply(
                "exec_command",
                {
                    "cmd": f"""python -c "import openpyxl as x; w=x.load_workbook('probe.xlsx');w.active['B2']={n};w.active['B4']='=B2*B3';w.save('out/probe_out.xlsx')" """
                },
                i,
            )
        if i == 3:
            return reply(
                "exec_command",
                {
                    "cmd": """python -c "import openpyxl as x;s=x.load_workbook('out/probe_out.xlsx').active;print(s['B2'].value,s['B4'].value)" """
                },
                i,
            )
        return reply()

    q = run(root, "mock", root, httpx.MockTransport(mock))
    return q


def rejected(fn):
    try:
        fn()
    except (Rejected, FileExistsError, httpx.TimeoutException):
        return
    raise AssertionError("fail-open")


def protocol(tmp):
    req = dict(
        model=MODEL,
        reasoning={"effort": "high"},
        tools=[dict(name=x, type="function") for x in ["view_image", "exec_command"]],
        input=[dict(role="user", content=PROMPT)],
    )
    seq = []
    received = []

    def handler(r):
        assert (
            r.method == "POST"
            and str(r.url) == URL
            and r.headers["authorization"] == "Bearer simulated-provider"
        )
        obj = json.loads(r.content)
        assert (
            obj["model"] == MODEL
            and obj["reasoning_effort"] == "high"
            and obj["stream"]
        )
        received.append(1)
        if seq:
            v = seq.pop()
            if isinstance(v, Exception):
                raise v
            return v
        return reply("exec_command", {"cmd": "true"}, len(received))

    def make():
        p = tmp / str(len(list(tmp.iterdir())))
        p.mkdir()
        return Session(p, "simulated-provider", httpx.MockTransport(handler))

    def send(s, b=req, uri="/v1/responses", tok=None):
        return s.forward(uri, tok or "Bearer " + s.local, b)

    rejected(lambda: Session(tmp, ""))
    s = make()
    rejected(lambda: Session(s.base, "fake"))
    rejected(lambda: send(s, uri="/v1/chat/completions"))
    rejected(lambda: send(s, tok="Bearer simulated-provider"))
    for field, value in [
        ("model", "another"),
        ("reasoning", {"effort": "low"}),
        ("input", [dict(role="user", content="another")]),
        ("tools", []),
    ]:
        rejected(lambda: send(make(), dict(req, **{field: value})))
    assert not received
    for issue in ("signature", "wrong_id", "image"):
        s = make()
        seq.append(reply("view_image", {"path": "code.png"}))
        first = send(s)
        item = first[-1][1]["response"]["output"][0]
        assert json.loads(item["arguments"]) == {"path": "code.png"}
        if issue == "signature":
            relay.wire._turns[1]["tool_calls"][0].pop("extra_content")
        b = copy.deepcopy(req)
        b["input"] += [
            item,
            dict(
                type="function_call_output",
                call_id="wrong" if issue == "wrong_id" else item["call_id"],
                output="",
            ),
        ]
        if issue != "image":
            b["input"][-1]["output"] = [
                dict(type="input_image", image_url="data:image/png;base64,AA==")
            ]
        rejected(lambda: send(s, b))
    for status in [400, 401, 403, 429, 500, 502, 503, 307, "timeout", "cut"]:
        s = make()
        prev = len(received)
        seq.append(
            httpx.ReadTimeout("mock")
            if status == "timeout"
            else (
                httpx.Response(200, content=b'data: {"choices":[]}\n')
                if status == "cut"
                else httpx.Response(
                    status, headers={"Location": "https://invalid.invalid/"}
                )
            )
        )
        rejected(lambda: send(s))
        rejected(lambda: send(s))
        assert len(received) == prev + 1 and s.closed
    s = make()
    prev = len(received)
    b = copy.deepcopy(req)
    for i in range(8):
        events = send(s, b)
        assert events[-1][0] == "response.completed"
        item = events[-1][1]["response"]["output"][0]
        b["input"] += [
            item,
            dict(type="function_call_output", call_id=item["call_id"], output="ok"),
        ]
    rejected(lambda: send(s, b))
    assert len(received) == prev + 8
    return dict(
        P1="PASS",
        P3="PASS",
        negative_replay=["signature", "wrong_id", "image"],
        http=[400, 401, 403, 429, 500, 502, 503, 307],
        timeout=True,
        cut=True,
        ninth_mock_total=8,
    )


def regress():
    from multifile_reconstruction.workspace_bench_lite38 import model_comparison as mod
    from multifile_reconstruction.reasoning_graph_mvp.logic_first import (
        hotel_agent as hotel,
    )
    import ast

    repo = HERE.parents[1]
    records = {}
    for mod_ in [mod, hotel]:
        p = Path(mod_.__file__)
        src = subprocess.check_output(
            ["git", "show", "HEAD:" + str(p.relative_to(repo))], cwd=repo
        )
        assert src == p.read_bytes()
        records[p.name] = hashlib.sha256(src).hexdigest()
        if mod_ == hotel:
            base = dict(vars(hotel))
            exec(
                compile(
                    ast.Module(
                        [
                            n
                            for n in ast.parse(src).body
                            if isinstance(n, ast.FunctionDef)
                            and n.name in ("model_command", "sandbox_arguments")
                        ],
                        [],
                    ),
                    str(p),
                    "exec",
                ),
                base,
            )
    for model in ["gpt-6-luna", mod.ROUTES["deepseek"][0]]:

        def route(fn, mount):
            cmd = fn(model, "high")
            endpoint = "default"
            if model.startswith("deepseek"):
                endpoint = mod.ROUTES["deepseek"][1]
                # extract actual CLI additions from immutable run_agent rather than forwarding
                import inspect

                patch = next(
                    n
                    for n in ast.walk(ast.parse(inspect.getsource(mod.run_agent)))
                    if isinstance(n, ast.Assign)
                    and isinstance(n.targets[0], ast.Subscript)
                    and ast.unparse(n.targets[0]).startswith("command[")
                )
                exec(
                    compile(ast.Module([patch], []), "patch", "exec"),
                    dict(json=json, proxy="http://127.0.0.1:9999/v1", command=cmd),
                )
            return [
                endpoint,
                mount(
                    "/fixture", "/out", "/mock", Path(shutil.which("codex")).resolve()
                ),
                cmd,
            ]

        a = route(base["model_command"], base["sandbox_arguments"])
        b = route(hotel.model_command, hotel.sandbox_arguments)
        assert a == b
        records[model] = hashlib.sha256(json.dumps(a).encode()).hexdigest()
    return records


def offline(root):
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        state = protocol(Path(td))
    state.update(P4="PASS", regression=regress())
    r = mock_loop(root)
    assert r["verified"] and r["rc"] == 0 and r["done"] and not r["error"], r
    assert [e[1] for e in r["observed"] if e[0] == "command_execution"] == [0, 0]
    assert [e["replayed"] for e in r["events"]] == [0, 1, 2, 3] and r["events"][-1][
        "images"
    ]
    e = root / "evidence"
    meta = json.loads((e / "fixture.json").read_text())
    state.update(P2="PASS", mock_codex=r)
    p = root / "work/out/probe_out.xlsx"
    for mode in ["empty", "constant", "protected"]:
        dest = e / (mode + ".xlsx")
        if mode == "empty":
            dest.touch()
        else:
            w = load_workbook(p)
            if mode == "constant":
                w.active["B4"] = meta["code"] * 5
            else:
                w.active["D2"] = "changed"
            w.save(dest)
        assert not validate(dest, meta["code"], e)
    state.update(
        code=fingerprint(),
        P5="PASS",
        positive=True,
        negative=["empty", "constant", "protected"],
    )
    (e / "assertions.json").write_text(json.dumps(state, indent=2))
    print("P1 P2 P3 P4 P5 PASS")


if __name__ == "__main__":
    offline(Path(sys.argv[1]))
