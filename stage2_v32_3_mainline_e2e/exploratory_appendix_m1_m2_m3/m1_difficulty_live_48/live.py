from pathlib import Path
import sys, json, tempfile, shutil, time, os, re, zipfile
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor

M = Path(__file__).resolve().parent
D = M.parents[1]
C = D / "v32_wave1/taskC_benchmark_difficulty"
A = C.parent / "taskA_three_family_pilot/runner"
sys.path.insert(0, str(A))
import codex_adapter, deepseek_adapter, gemini_adapter
from engine import cells, key, read, digest
from v31_preflight import scan, sha, load

models = dict(
    codex="gpt-6-luna", deepseek="deepseek-v4-pro", gemini="gemini-4-neon-medium"
)


def save(p, x):
    with p.open("x") as f:
        json.dump(x, f, indent=2)


def build(w, f):
    w.mkdir()
    for src, dst, h in [
        ("input.xlsx", "workbook.xlsx", "sha"),
        ("prompt.txt", "prompt.txt", "prompt"),
    ]:
        b = (C / f["folder"] / src).read_bytes()
        assert digest(b) == f[h]
        (w / dst).write_bytes(b)
    scan(w)


def pre():
    rows = []
    for tier in ["standard_tier", "H_exception"]:
        for v in ["B", "Astar"]:
            m = load(C / "private" / tier / (v + ".json"))
            for z in "CKUH":
                f = m["files"][z]
                with tempfile.TemporaryDirectory() as td:
                    build(Path(td) / "work", f)
                rows.append(
                    dict(
                        tier=tier,
                        version=v,
                        arm=z,
                        **{k: f[k] for k in ["folder", "sha", "prompt"]}
                    )
                )
    assert len(set(x["folder"] for x in rows)) == 16
    return rows


def values(p):
    return {key(c): (c.data_type, c.value) for c in cells(read(p.read_bytes()))}


def run(provider, f):
    sid = "_".join([provider, f["tier"], f["version"], f["arm"]])
    d = M / "slots" / sid
    d.mkdir(parents=True)
    w = d / "workdir"
    build(w, f)
    a = SimpleNamespace(
        model=models[provider],
        effort="medium",
        timeout=900,
        base_url="https://api.deepseek.com",
    )
    with tempfile.TemporaryDirectory() as td:
        cli = Path(td)
        start = time.time()
        save(d / "start.json", dict(start=start, model=a.model))
        seen = []

        def transport(*args):
            r = deepseek_adapter.http(*args)
            seen.append(r.get("model"))
            return r

        try:
            if provider == "deepseek":
                r = deepseek_adapter.execute(w, a, transport)
            elif provider == "gemini":
                r = gemini_adapter.execute(w, cli, a)
            else:
                r = codex_adapter.execute(w, cli, a)
        except Exception as e:
            r = dict(adapter_error=type(e).__name__)
        elapsed = time.time() - start
        out = d / "first_submission"
        out.mkdir()
        hashes = {}
        for name in ["output.xlsx", "decision.json"]:
            p = w / name
            if p.is_file() and not p.is_symlink():
                p.rename(out / name)
                hashes[name] = sha(out / name)
        save(d / "hashes.json", hashes)
        if provider == "codex":
            for p in (cli / "sessions").rglob("*.jsonl"):
                for line in p.read_bytes().splitlines():
                    try:
                        x = json.loads(line)
                    except ValueError:
                        continue
                    if x.get("type") == "turn_context":
                        seen.append(x["payload"].get("model"))
                        r["effort"] = x["payload"].get("effort")
            r["actual_model"] = seen[0] if seen else None
            r.pop("thread_id", None)
        if provider == "gemini":
            seen = [r.get("actual_model")]
        edited = None
        if "output.xlsx" in hashes:
            try:
                b = values(w / "workbook.xlsx")
                o = values(out / "output.xlsx")
                edited = sorted(k for k in b.keys() | o.keys() if b.get(k) != o.get(k))
            except Exception:
                r["artifact_error"] = "invalid_workbook"
        r.update(
            slot_id=sid,
            provider=provider,
            model=a.model,
            runtime_models=seen,
            seconds=elapsed,
            edits=edited,
            first_submission=hashes,
            **f
        )
        for k in ["usage", "api_requests", "tool_calls", "adapter_error"]:
            r.setdefault(k, None)
        save(d / "record.json", r)
        print(sid, elapsed, seen[:1], r["adapter_error"], len(hashes), flush=True)


def family(p):
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(lambda f: run(p, f), rows))


if __name__ == "__main__":
    rows = pre()
    if "--live" in sys.argv:
        assert (
            deepseek_adapter.credential()
            and (Path.home() / ".codex/auth.json").exists()
        )
        save(M / "locked_inputs.json", rows)
        with ThreadPoolExecutor(3) as ex:
            list(ex.map(family, models))
