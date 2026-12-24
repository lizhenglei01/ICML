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
                    family=family,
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


import time, uuid, subprocess, fcntl
from datetime import datetime, timezone

P = D / "v32_8_mainline_prep"
sys.path.insert(0, str(P / "task4_audit_fixes_and_enron_iface"))
from approval_loader_v328 import approval_status

manifest = P / "task3_24n_live_harness/frozen_families_manifest.json"
approval = W / "c061_live_approval_manifest.json"
inventory = W / "c061_8slot_verification.json"


def now():
    return datetime.now(timezone.utc).isoformat()


def frozen():
    need(
        sha(manifest)
        == "ed9d026eb3df7d06f896e9cf57225c94177feaf9135f2af9a177aa8581a3259d",
        "manifest",
    )
    (entry,) = read(manifest)["families"]
    p = manifest.parent / entry["package"]
    need(sha(p) == entry["sha256"], "package")
    items = read(p)["items"]
    need(
        len(items) == 8
        and {(i["layout"], i["state"]) for i in items}
        == {(l, s) for l in ["B", "Astar"] for s in "CKUH"},
        "grid",
    )
    rows = []
    for i in items:
        need(i["family"] == "C061" and re.fullmatch("[0-9a-f]{24}", i["id"]), "scope")
        row = dict(i)
        for name in ("input.xlsx", "prompt.txt"):
            path = p.parent / "anonymous_inputs" / i["id"] / name
            need(
                path.is_file()
                and path.stat().st_size
                and sha(path) == i[name.split(".")[0] + "_sha256"],
                "physical drift",
            )
            row[name + "_bytes"] = path.stat().st_size
        rows.append(row)
    return dict(
        public_release="hold",
        scope="external_model_input",
        commit="f013726ca6f0d91aa91f3b967303b0bad9917926",
        package_sha256=entry["sha256"],
        models=models,
        attempts=24,
        items=rows,
    )


def context(a):
    inv = frozen()
    jobs = prepare(manifest, a.mode)
    if a.mode == "dryrun":
        return sha(manifest), jobs[:3], W / "dryrun_3slots"
    need(
        a.confirm_live_approval == approval.resolve()
        and read(inventory) == inv
        and approval_status(approval, inventory.read_bytes(), "external_model_input")
        == "approved",
        "approval",
    )
    return sha(inventory), jobs, W / "live_c061_24slots"


def live(j, w, cli):
    import codex_adapter, deepseek_adapter, gemini_adapter, urllib.request

    a = SimpleNamespace(
        model=models[j.provider],
        effort="medium",
        timeout=900,
        base_url="https://api.deepseek.com",
    )
    if j.provider == "deepseek":

        def direct(url, headers, body, timeout):
            req = urllib.request.Request(
                url, data=json.dumps(body).encode(), headers=headers
            )
            with urllib.request.build_opener(
                urllib.request.ProxyHandler({}), deepseek_adapter.NoRedirect
            ).open(req, timeout=timeout) as response:
                return json.load(response)

        r = deepseek_adapter.execute(w, a, direct)
        r["turns"] = len(r["usage"])
        return r
    if j.provider == "gemini":
        r = gemini_adapter.execute(w, cli, a)
        r["turns"] = read(cli / "telemetry.json")["turns"]
        return r
    r = codex_adapter.execute(w, cli, a)
    r["turns"] = 1
    return r


def classify(err):
    if not err:
        return "none"
    if "timeout" in err.lower():
        return "timeout"
    if err == "turn_limit":
        return err
    if err in (
        "URLError",
        "ConnectionError",
        "ConnectionResetError",
        "RemoteDisconnected",
        "SSLError",
        "network_error",
    ):
        return "network_error"
    return "infra_error"


def summarize(j, r, first, start, t):
    x = j.row
    actual = r.get("actual_model") or None
    requested = models[j.provider]
    status = (
        "unverified"
        if actual is None
        else "verified" if actual == requested else "mismatch"
    )
    if actual and not re.fullmatch(r"[a-zA-Z0-9_.-]{1,80}", actual):
        actual = "redacted"
    error = classify(r.get("adapter_error"))
    if status == "mismatch":
        error = "model_mismatch"
    if error == "none" and len(first) < 2:
        error = "missing_submission"
    data = dict(
        slot_id=x["slot"],
        family=x["family"],
        layout=x["source"],
        state=x["arm"],
        system=x["system"],
        run_id=uuid.uuid4().hex,
        requested_model=requested,
        actual_model=actual,
        model_verification_status=status,
        start_utc=start,
        end_utc=now(),
        elapsed_s=round(time.monotonic() - t, 4),
        turns=r.get("turns"),
        exit_code=r.get("exit_code"),
        error_type=error,
        submission_present=len(first) == 2,
        submission_sha256=first.get("output.xlsx"),
        decision_sha256=first.get("decision.json"),
    )
    for k in ["tool_calls", "api_requests"]:
        data[k] = r.get(k)
        data[k + "_available"] = data[k] is not None
    return data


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
        start, t = now(), time.monotonic()
        if mode == "dryrun":
            if j.provider == "gemini":
                r = dict(adapter_error="timeout")
            else:
                shutil.copyfile(w / "workbook.xlsx", w / "output.xlsx")
                save(w / "decision.json", {})
                r = dict(
                    actual_model=models[j.provider] if j.provider == "openai" else None,
                    exit_code=0,
                    tool_calls=0,
                    turns=1,
                )
        else:
            try:
                r = live(j, w, cli)
            except Exception as exc:
                r = dict(adapter_error=type(exc).__name__)
            if (cli / "returncode").is_file():
                r["exit_code"] = int((cli / "returncode").read_text())
            elif j.provider == "gemini":
                e = r.get("adapter_error") or ""
                if e.startswith("cli_exit_"):
                    r["exit_code"] = int(e.split("_")[-1])
                elif e not in ("timeout", "TimeoutExpired") and "usage" in r:
                    r["exit_code"] = 0
            if r.get("adapter_error") and (cli / "events.jsonl").exists():
                if re.search(
                    rb"network error|connection refused|failed to connect|dns error",
                    (cli / "events.jsonl").read_bytes(),
                    re.I,
                ):
                    r["adapter_error"] = "network_error"
        for name in ("decision.json", "output.xlsx"):
            p = w / name
            if p.is_file() and not p.is_symlink() and p.stat().st_nlink == 1:
                shutil.copyfile(p, out / name)
        first = hashes(out)
        data = summarize(j, r, first, start, t)
        tp = root / "telemetry" / (j.row["slot"] + ".json")
        save(tp, data)
        with (root / "live_records.jsonl").open("a") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.write(json.dumps(data, sort_keys=True) + "\n")
            f.flush()
            os.fsync(f.fileno())
        save(
            sd / "lock.json",
            dict(
                row=j.row,
                first=first,
                status=data["error_type"],
                telemetry_sha256=sha(tp),
            ),
        )
        print(
            j.provider,
            j.row["source"],
            j.row["arm"],
            data["error_type"],
            data["model_verification_status"],
            flush=True,
        )
    return 1


def args():
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("--mode", choices=["dryrun", "live"], default="dryrun")
    p.add_argument("--concurrency", type=int, choices=[9], default=9)
    p.add_argument("--confirm-live-approval", type=lambda v: Path(v).resolve())
    return p.parse_args()


def main():
    a = args()
    h, jobs, root = context(a)
    root.mkdir(exist_ok=True)
    lockfile = (root / ".exclusive").open("a")
    fcntl.flock(lockfile, fcntl.LOCK_EX | fcntl.LOCK_NB)
    (root / "telemetry").mkdir(exist_ok=True)
    if a.mode == "live" and not (root / "first_run.json").exists():
        from connectivity import check

        check()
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
        prior = E.digest(
            json.dumps([verify(root, j) for j in jobs], sort_keys=True).encode()
        )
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
    if a.mode == "dryrun":
        return
    from grade_and_report_24n_v329 import report, seal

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
