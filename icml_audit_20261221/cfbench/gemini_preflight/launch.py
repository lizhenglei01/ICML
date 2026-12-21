raise RuntimeError("Disabled in public audit snapshot")
import json, tempfile, threading, shutil, os, sys, subprocess, time
from pathlib import Path
from .relay import Session, Channel, Handler, PROMPT, MODEL, check
from .fixture import fixture, sha, validate
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_agent import (
    model_command,
    sandbox_arguments,
)

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1] / "artifacts_research_archive/phase3_mechanism_local"


def fingerprint():
    return {
        p.name: sha(p) for p in HERE.iterdir() if p.suffix in (".py", ".json", ".txt")
    }


def run(root, secret, lock, transport=None):
    root = root.resolve()
    work = root / "work"
    e = root / "evidence"
    if transport is None:
        check(
            os.environ.get("GEMINI_API_KEY") and secret == os.environ["GEMINI_API_KEY"],
            "blocked_auth",
        )
        check(lock == BASE / "carbon_d3fc95f_once", "lock")
        lock.mkdir(mode=0o700)
    check(not any((work / "out").iterdir()), "output_not_empty")
    meta = json.loads((e / "fixture.json").read_text())

    def intact():
        return all(sha(work / name) == h for name, h in meta["inputs"].items())

    check(intact(), "input")
    sess = Session(lock, secret, transport)
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        home = t / "home"
        home.mkdir()
        completion = t / "completion"
        completion.mkdir()
        with Channel(str(t / "sock"), Handler) as srv:
            srv.session = sess
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            # Keep the existing workspace-write Codex policy and the project's read-only runtime mounts.
            mounts = sandbox_arguments(
                work, completion, home, Path(shutil.which("codex")).resolve()
            )
            i = mounts.index(str(home))
            mounts[i + 1] = "/cli"
            i = mounts.index(str(work))
            mounts[i - 1 : i + 1] = ["--tmpfs"]
            for name in ("probe.xlsx", "code.png"):
                mounts += ["--ro-bind", str(work / name), "/mnt/workspace/" + name]
            mounts += [
                "--unshare-net",
                "--bind",
                str(work / "out"),
                "/mnt/workspace/out",
                "--ro-bind",
                str(t / "sock"),
                "/mnt/relay",
                "--ro-bind",
                str(HERE / "bridge.py"),
                "/mnt/bridge.py",
                "--ro-bind",
                str(HERE / "carbon.json"),
                "/mnt/carbon.json",
            ]
            args = model_command(MODEL, "high")
            opts = [
                'model_provider="carbon"',
                'model_catalog_json="/mnt/carbon.json"',
                'model_providers.carbon.name="Carbon"',
                'model_providers.carbon.base_url="http://127.0.0.1:LOCAL_PORT/v1"',
                'model_providers.carbon.env_key="LOCAL_AUTH"',
                'model_providers.carbon.wire_api="responses"',
                "model_providers.carbon.supports_websockets=false",
                "model_providers.carbon.request_max_retries=0",
                "model_providers.carbon.stream_max_retries=0",
                "features.code_mode_host=false",
                "features.memories=false",
                "features.plugins=false",
            ]
            args[-1:-1] = [arg for v in opts for arg in ("-c", v)]
            env = dict(
                HOME="/cli",
                CODEX_HOME="/cli",
                PATH=str(Path(sys.executable).parent) + ":/usr/bin:/bin",
                LANG="C.UTF-8",
                LOCAL_AUTH=sess.local,
            )
            try:
                p = subprocess.run(
                    mounts + [sys.executable, "/mnt/bridge.py", *args],
                    env=env,
                    input=PROMPT.encode(),
                    capture_output=True,
                    timeout=595,
                )
            finally:
                srv.shutdown()

            done = False
            tools = []
            for line in p.stdout.splitlines():
                event = json.loads(line)
                item = event.get("item", {})
                done |= event.get("type") == "turn.completed"
                if event.get("type") == "item.completed":
                    tools.append([item.get("type"), item.get("exit_code")])
            path = work / "out/probe_out.xlsx"
            ok = intact() and validate(path, meta["code"], e / "first_check")
            return dict(
                rc=p.returncode,
                events=sess.events,
                done=done,
                observed=tools,
                error=srv.failure,
                verified=ok,
            )


if __name__ == "__main__":
    if sys.argv[1:] != ["gemini_preflight"]:
        sys.exit("disabled")
    if not os.environ.get("GEMINI_API_KEY"):
        sys.exit("blocked_auth")
    gate = (
        BASE / "gemini_preflight_20261221_1448/evidence/mock/evidence/assertions.json"
    )
    if not gate.exists():
        sys.exit("offline gate missing")
    proof = json.loads(gate.read_text())
    if (
        not all(proof.get("P" + str(i)) == "PASS" for i in range(1, 6))
        or proof.get("code") != fingerprint()
    ):
        sys.exit("offline gate invalid")
    root = BASE / ("gemini_preflight_" + time.strftime("%Y%m%d_%H%M%S"))
    root.mkdir(mode=0o700)
    fixture(root)
    try:
        result = run(root, os.environ["GEMINI_API_KEY"], BASE / "carbon_d3fc95f_once")
    except Exception as exc:
        result = dict(
            error=type(exc).__name__,
            requests=len(list((BASE / "carbon_d3fc95f_once").glob("request-*.json"))),
        )
    (root / "observation.json").write_text(json.dumps(result))
