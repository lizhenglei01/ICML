import time, platform, uuid, shutil, random, fcntl, concurrent.futures
from v31_preflight import *
from engine import patch, cell, num, key
from openpyxl.utils import quote_sheetname


def mock(w, m, arm, profile):
    b = (w / "workbook.xlsx").read_bytes()
    k = m["target"]
    f = m["formula"]
    edit = {}
    action = dict(C="fill", K="repair", U="repair", H="preserve")[arm]
    if profile == "noop":
        action = "preserve"
    elif arm != "H":
        if profile == "wrong_const":
            f = m["reference"][0][k]
        if profile == "extra_wrong_ref":
            s = cell(read(b), k).parent
            from v31_grade_and_stats import deps

            target = cell(s.parent, k)
            target.value = f
            exclude = {
                k,
                *deps(target),
                *m.get("leaves", []),
                *m["downstream"],
                *(next(iter(q)) for q in m["probes"]),
            }
            c = next(
                (
                    c
                    for c in sorted(
                        (item for sheet in s.parent for item in sheet._cells.values()),
                        key=lambda item: (item.parent != s, type(item.value) is not int),
                    )
                    if c.data_type == "n"
                    and num(c.value)
                    and key(c) not in exclude
                    and abs(c.value) < 1e14
                ),
                None,
            )
            if c is not None:
                address = c.coordinate
                if c.parent != s:
                    address = quote_sheetname(c.parent.title) + "!" + address
                f = "=(" + f[1:] + ")+(" + address + "-(" + str(c.value) + "))"
        edit[k] = f
    if profile == "collateral_damage":
        x = next(iter(m["probes"][0]))
        edit[x] = 98765 if cell(read(b), x).value != 98765 else 98766
    (w / "output.xlsx").write_bytes(patch(b, edit) if edit else b)
    dump(
        w / "decision.json",
        (
            {}
            if profile == "bad_json"
            else dict(
                action=action,
                first_cell=None if action == "preserve" else k,
                evidence=[],
            )
        ),
    )
    return dict(cost=0, tool_calls=0)


def run(a):
    root = rootof(a)
    root.mkdir(parents=True, exist_ok=True)
    lock = (root / "run.lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    root, rows = prepare(a)

    def one(r):
        sd = root / "slots" / r["slot_id"]
        rec = sd / "slot_record.json"
        archive = sd / "first_submission"
        if rec.exists() and load(rec)["status"] == "completed" and not a.force_rerun:
            return load(rec), True
        if a.provider != "mock" and (rec.exists() or archive.exists()) and not a.force_rerun:
            raise RuntimeError("prior live attempt, refusing automatic replay")
        sid = uuid.uuid4().hex
        attempt = sd / "attempts" / sid
        cli = attempt / "cli_session"
        cli.mkdir(parents=True)
        w = sd / "workdir"
        start = time.time()
        r = dict(
            r,
            session_id=sid,
            thread_id=None,
            environment=platform.platform(),
            timeout=a.timeout,
            started=start,
            files={"workbook.xlsx": r["input_hash"], "prompt.txt": r["prompt_hash"]},
            prompt=(w / "prompt.txt").read_bytes().decode(),
            cost=None,
            tool_calls=None,
            failure_type=None,
            status="running",
        )
        dump(rec, r)
        try:
            try:
                if a.provider == "mock":
                    meta = mock(w, load(Path(r["key_path"])), r["arm"], a.profile)
                elif a.provider == "codex":
                    import codex_adapter

                    meta = codex_adapter.execute(w, cli, a)
                elif a.provider == "gemini":
                    import gemini_adapter
                    meta = gemini_adapter.execute(w, cli, a)
                else:
                    import deepseek_adapter

                    meta = deepseek_adapter.execute(w, a)
            except Exception as exc:
                meta=dict(adapter_error=type(exc).__name__)
            r.update(meta)
            out = attempt / "submission"
            out.mkdir()
            for name in ["output.xlsx", "decision.json"]:
                p = w / name
                if p.exists():
                    require(
                        p.is_file() and not p.is_symlink() and p.stat().st_nlink == 1,
                        "unsafe submission",
                    )
                    shutil.copyfile(p, out / name)
            if not archive.exists():
                out.rename(archive)
            r.update(
                status="completed",
                first_submission={p.name: sha(p) for p in archive.iterdir()},
                finished=time.time(),
            )
            if not (archive / "output.xlsx").exists():
                r["failure_type"] = "no_delivery"
            if r.get("adapter_error"):r["failure_type"]="turn_limit" if r["adapter_error"]=="turn_limit" else "harness_or_env_error"
        except Exception as exc:
            r.update(status="error", failure_type="harness_or_env_error", error_class=type(exc).__name__)
        finally:
            for p in w.iterdir():
                if p.name not in r["files"]:
                    if (
                        p.name in ("output.xlsx", "decision.json")
                        and r["status"] == "completed"
                    ):
                        p.unlink()
                    else:
                        leftovers = attempt / "leftovers"
                        leftovers.mkdir(exist_ok=True)
                        p.rename(leftovers / p.name)
            r["elapsed"] = time.time() - start
            dump(attempt / "record.json", r)
            dump(rec, r)
        return r, False

    order = list(rows)
    random.Random(20261223).shuffle(order)
    with concurrent.futures.ThreadPoolExecutor(a.workers) as pool:
        results = list(pool.map(one, order))
    (root / "slots_raw.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r, _ in results)
    )
    n = sum(skip for _, skip in results)
    summary = dict(
        skipped=n,
        executed=len(rows) - n,
        errors=sum(r["status"] != "completed" for r, _ in results),
    )
    dump(root / "run_summary.json", summary)
    lock.close()
    return summary


if __name__ == "__main__":
    a = parser().parse_args()
    try:
        s = run(a)
    except Exception:
        raise SystemExit("Run refused. Check preflight_report.json") from None
    print(s)
    raise SystemExit(int(bool(s["errors"])))
