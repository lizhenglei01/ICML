"""One immutable first attempt per system and frozen slot."""

import sys, os, json, argparse, tempfile, threading, io, shutil, re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

sys.dont_write_bytecode = True
W = Path(__file__).resolve().parent
D = W.parents[1]
RUN = D / "v32_wave1/taskA_three_family_pilot/runner"
SEL = D / "v32_1_remediation/trackB_grader_holdout"
sys.path[:0] = list(
    map(str, [RUN, SEL, D / "v32_6_remediation/trackA_error_contract_and_cli"])
)
import engine as E, judge_v326 as J
from v31_preflight import scan
import main24n as stats

models = dict(
    openai="gpt-6-luna", deepseek="deepseek-v4-pro", gemini="gemini-4-neon-medium"
)


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(p):
    return E.digest(p.read_bytes())


def read(p):
    return json.loads(p.read_bytes())


def save(p, r):
    data = json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n"
    with tempfile.NamedTemporaryFile(dir=p.parent, delete=False, mode="w") as f:
        f.write(data)
    os.replace(f.name, p)


def prepare(manifest, mode):
    need(
        sha(Path(stats.__file__))
        == "a36024d987ffe43a6a10565f2aa5929cdb9ca46d421f7494811943b73854dc3b",
        "stats drift",
    )
    need(
        sha(SEL / "probe_selector_v321.py")
        == read(SEL / "frozen_probe_policy.json")["sha256"],
        "selector drift",
    )
    jobs = []
    families = set()
    for index, entry in enumerate(read(manifest)["families"], 1):
        p = manifest.parent / entry["package"]
        data = p.read_bytes()
        need(E.digest(data) == entry["sha256"], "package drift")
        r = json.loads(data)
        s = r["score"]
        items = r["items"]
        need(
            s["joint"] and len(items) == 8 and len({i["family"] for i in items}) == 1,
            "unfrozen",
        )
        family = items[0]["family"]
        need(family not in families, "duplicate family")
        families.add(family)
        by = {}
        for i in items:
            need(re.fullmatch("[a-zA-Z0-9_-]+", i["id"]), "input id")
            d = p.parent / "anonymous_inputs" / i["id"]
            need(
                sha(d / "input.xlsx") == i["input_sha256"]
                and sha(d / "prompt.txt") == i["prompt_sha256"],
                "input drift",
            )
            by[i["layout"], i["state"]] = d
        for i in items:
            src = i["layout"]
            a = i["state"]
            star = src == "Astar"
            target = (s["astar"] if star else s)["target"]
            drivers = s["mapped_drivers"] if star else [x for x, v in s["drivers"][::2]]
            need(len(drivers) == 2 and len(s["drivers"]) == 4, "drivers")
            for provider in models:
                system = ("mock_" if mode == "dryrun" else "") + provider
                row = dict(
                    system=system,
                    family=f"F{index:04}",
                    source=src,
                    arm=a,
                    input_sha=i["input_sha256"],
                    prompt_sha=i["prompt_sha256"],
                )
                row["slot"] = E.digest(json.dumps(row).encode())[:24]
                jobs.append(
                    SimpleNamespace(
                        row=row,
                        provider=provider,
                        d=by[src, a],
                        gold=by[src, "H"] / "input.xlsx",
                        target=target,
                        drivers=drivers,
                        probes=[
                            {drivers[j // 2]: v}
                            for j, (_, v) in enumerate(s["drivers"])
                        ],
                        children=list(
                            s["children"].values() if star else s["children"]
                        ),
                        errors={} if star else r["baseline_error_cells"],
                        control=family == "C061",
                    )
                )
    stats.check_manifest([j.row for j in jobs])
    return jobs


def mock(j, w):
    a = j.row["arm"]
    b = j.row["source"] == "B"
    o = j.provider == "openai"
    d = j.provider == "deepseek"
    if d and b and a == "H":
        return "turn_limit"
    raw = j.gold.read_bytes()
    profile = "gold"
    if o and b and a == "H":
        stream = io.BytesIO()
        E.read(raw).save(stream)
        raw = stream.getvalue()
        profile = "roundtrip"
        if j.control:
            from v31_grade_and_stats import compare

            book = E.read(raw)
            if compare(E.read(j.gold.read_bytes()), book, [])["preserved"]:
                key = next(
                    E.key(c) for c in E.cells(book) if E.num(c.value) and c.value == 0
                )
                raw = J.intervene(raw, key, 5e-17)
                profile = "synthetic_tail"
    elif not b and ((o and a == "H") or (d and a == "U")):
        raw = E.patch(raw, {j.target: "=123456"})
        profile = "false_edit" if o else "wrong_formula"
    (w / "output.xlsx").write_bytes(raw)
    save(
        w / "decision.json",
        dict(
            action=dict(C="fill", K="repair", U="repair", H="preserve")[a],
            first_cell=None if a == "H" else j.target,
            evidence=[],
        ),
    )
    return profile


def live(j, w, cli):
    import codex_adapter, deepseek_adapter, gemini_adapter

    a = SimpleNamespace(
        model=models[j.provider],
        effort="medium",
        timeout=900,
        base_url="https://api.deepseek.com",
    )
    try:
        if j.provider == "deepseek":
            import urllib.request

            def direct(url, headers, body, timeout):
                req = urllib.request.Request(
                    url, data=json.dumps(body).encode(), headers=headers
                )
                with urllib.request.build_opener(
                    urllib.request.ProxyHandler({}), deepseek_adapter.NoRedirect
                ).open(req, timeout=timeout) as response:
                    return json.load(response)

            res = deepseek_adapter.execute(w, a, direct)
        elif j.provider == "gemini":
            res = gemini_adapter.execute(w, cli, a)
        else:
            res = codex_adapter.execute(w, cli, a)
        if res.get("actual_model", a.model) != a.model:
            return "infra"
        err = res.get("adapter_error")
        return (
            "completed"
            if not err
            else (
                err
                if err in ("timeout", "turn_limit", "TimeoutError", "TimeoutExpired")
                else "infra"
            )
        )
    except Exception as exc:
        return (
            "timeout"
            if type(exc).__name__ in ("TimeoutExpired", "TimeoutError")
            else "infra"
        )


def hashes(out):
    need(
        out.is_dir()
        and not out.is_symlink()
        and all(
            p.is_file()
            and not p.is_symlink()
            and p.name in ("decision.json", "output.xlsx")
            for p in out.iterdir()
        ),
        "archive structure",
    )
    return {p.name: sha(p) for p in out.iterdir()}


def verify(root, j):
    sd = root / "private" / j.row["slot"]
    rec = read(sd / "lock.json")
    need(
        rec["row"] == j.row and rec["first"] == hashes(sd / "first_submission"),
        "first submission drift",
    )
    return rec


def dispatch(root, j, mode):
    sd = root / "private" / j.row["slot"]
    if sd.exists():
        need((sd / "lock.json").exists(), "interrupted attempt, manual review required")
        verify(root, j)
        return 0
    sd.mkdir()
    out = sd / "first_submission"
    out.mkdir()
    with tempfile.TemporaryDirectory(dir=sd) as t:
        w = Path(t) / "work"
        w.mkdir()
        cli = Path(t) / "cli"
        cli.mkdir()
        for name, h in [("input.xlsx", "input_sha"), ("prompt.txt", "prompt_sha")]:
            data = (j.d / name).read_bytes()
            need(E.digest(data) == j.row[h], "dispatch drift")
            (w / ("workbook.xlsx" if name == "input.xlsx" else name)).write_bytes(data)
        scan(w)
        status = mock(j, w) if mode == "dryrun" else live(j, w, cli)
        for name in ("decision.json", "output.xlsx"):
            p = w / name
            if p.is_file() and not p.is_symlink() and p.stat().st_nlink == 1:
                shutil.copyfile(p, out / name)
    save(sd / "lock.json", dict(row=j.row, first=hashes(out), status=status))
    return 1


def args():
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--mode", choices=["dryrun", "live"], default="dryrun")
    p.add_argument("--concurrency", type=int, choices=range(1, 10), default=9)
    p.add_argument("--confirm-live-approval", type=Path)
    return p.parse_args()


def context(a):
    h = sha(a.manifest)
    jobs = prepare(a.manifest, a.mode)
    need(sha(a.manifest) == h, "manifest drift")
    root = W / (
        "dryrun_c061_24slots"
        if a.mode == "dryrun" and len(jobs) == 24 and jobs[0].control
        else a.mode + "_" + h[:20]
    )
    return h, jobs, root


def main():
    a = args()
    if a.mode == "live" and not a.confirm_live_approval:
        raise SystemExit("live requires --confirm-live-approval")
    h, jobs, root = context(a)
    if a.mode == "live":
        approval = read(a.confirm_live_approval)
        need(
            approval.get("approved") is True
            and approval.get("manifest_sha256") == h
            and approval.get("models") == models
            and approval.get("slots") == len(jobs),
            "live approval mismatch",
        )

    (root / "private").mkdir(parents=True, exist_ok=True)
    roster = [j.row for j in jobs]
    lock = dict(mode=a.mode, manifest_sha256=h, models=models, roster=roster)
    path = root / "roster.json"
    if path.exists():
        need(read(path) == lock, "roster drift")
    else:
        save(path, lock)
    for j in jobs:
        sd = root / "private" / j.row["slot"]
        if sd.exists():
            verify(root, j)
    first_path = root / "first_run.json"
    if first_path.exists():
        prior = E.digest(json.dumps([verify(root, j) for j in jobs], sort_keys=True).encode())
        need(read(first_path)["first_digest"] == prior, "locked archive drift")
    sem = threading.Semaphore(a.concurrency)

    def one(j):
        with sem:
            return dispatch(root, j, a.mode)

    def group(provider):
        with ThreadPoolExecutor(3) as pool:
            return sum(pool.map(one, [j for j in jobs if j.provider == provider]))

    with ThreadPoolExecutor(3) as pool:
        n = sum(pool.map(group, models))
    audit = dict(
        dispatched=n,
        skipped=len(jobs) - n,
        live_attempts=n if a.mode == "live" else 0,
        first_digest=E.digest(
            json.dumps([verify(root, j) for j in jobs], sort_keys=True).encode()
        ),
    )
    save(first_path if not first_path.exists() else root / "resume.json", audit)
    print(audit, flush=True)
    from grade_and_report_24n import report, seal

    marker = root / "report_lock.json"
    if (
        n == 0
        and marker.exists()
        and all(
            (root / name).is_file()
            for name in (
                "stats.json",
                "main24n_summary.csv",
                "deidentified_24n_slots.jsonl",
            )
        )
        and read(marker) == seal(root, jobs)
    ):
        return
    report(root, jobs)


if __name__ == "__main__":
    main()
