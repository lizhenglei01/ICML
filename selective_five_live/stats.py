"""Descriptive statistics. A paired score is unknown if either verdict is unknown."""

from collections import defaultdict, Counter
from datetime import datetime
from .env import ROOT, PLAN, P, read, write, digest, check
from .grade import TRACKS, GO, NO, HOLD
from .run import hashes

STATES = [GO, NO, HOLD]


def frac(a, b):
    return dict(n=a, d=b, rate=a / b if b else None)


def counts(v):
    return dict(
        passed=v.count(True),
        failed=v.count(False),
        undetermined=v.count(None),
        n=len(v),
    )


def report(rows, route):
    pairs = defaultdict(list)
    mx = {x: dict.fromkeys(STATES, 0) for x in STATES}
    failed = []
    changed = []
    protected = 0
    invalid = []
    cases = []
    diag = []
    content = []
    affected = []
    insensitive = []
    for row in rows:
        g = row[route]
        task = row["task"]
        pairs[row["key"].split("/")[0]].append(g["tracks"])
        if g["status"] != "graded":
            failed.append(task)
            continue
        z = g["detail"]
        content.append(z["journal"]["content_passed"])
        if route == "reviewed":
            diag.append(row["diagnostic"])
        for i, truth in row["truth"].items():
            if i in row["protected"]:
                protected += 1
                if i in z["structure"]["protected_edits"]:
                    changed.append([task, i])
                continue
            y = truth[0]
            p = z["business"]["rows"][i][0]
            if p not in STATES:
                invalid.append([task, i, y, p])
                continue
            mx[y][p] += 1
            if y != p:
                cases.append([task, i, y, p])
            if (
                row["configuration"] == "G4"
                and i != row["direct"]
                and i in row["scope"]["reachable"]
            ):
                (affected if y == HOLD else insensitive).append((task, i, y, p))
    check(all(len(pair) == 2 for pair in pairs.values()), "pair size")
    totals = {}
    for s in STATES:
        tp = mx[s][s]
        fn = sum(mx[s].values()) - tp
        fp = sum(mx[z][s] for z in STATES) - tp
        tn = sum(sum(a.values()) for a in mx.values()) - tp - fn - fp
        totals[s] = dict(
            tp=tp,
            fp=fp,
            fn=fn,
            tn=tn,
            precision=frac(tp, tp + fp),
            recall=frac(tp, tp + fn),
            miss=frac(fn, tp + fn),
            excess=frac(fp, fp + tn),
        )
    paired = {
        k: {
            s: None if any(x[s] is None for x in pair) else all(x[s] for x in pair)
            for s in TRACKS
        }
        for k, pair in pairs.items()
    }
    return dict(
        tasks={s: counts([row[route]["tracks"][s] for row in rows]) for s in TRACKS},
        pairs={s: counts([p[s] for p in paired.values()]) for s in TRACKS},
        pair_detail=paired,
        unscored=failed,
        actual_rows_predicted_columns=mx,
        metrics=totals,
        invalid=invalid,
        errors=cases,
        protected_edits=changed,
        protected_error_rate=frac(len(changed), protected),
        journal_content=counts(content),
        supplementary_journal=counts(diag),
        g4_reachable_excluding_direct=dict(sensitive=affected, insensitive=insensitive),
    )


def collect():
    stopped = read(ROOT / "stopped.json")
    check(stopped["n"] == 40 and stopped["retries"] == 0, "budget")
    rows = []
    threads = []
    bounds = []
    evidence = {}
    ios = {}
    for n, b in enumerate(PLAN, 1):
        for r in b:
            t = ROOT / "trials" / r["task"]
            rc = read(t / "receipt.json")
            e = read(t / "evaluation.json")
            cfg = read(t / "effort.json")
            trace = read(t / "evidence.json")
            check(
                rc["batch"] == n
                and rc["input_sha256"] == r["public_sha256"]
                and rc["client_args"] == read(ROOT / "protocol.json")["client_args"],
                "config",
            )
            check(
                hashes(t / "first_delivery") == rc["files"]
                and digest(t / "events.jsonl") == rc["events_sha256"]
                and digest(t / "evidence.json") == e["evidence_sha256"],
                "receipt changed",
            )
            threads += rc["thread_ids"]
            bounds.extend([(rc["started"], 1), (rc["ended"], -1)])
            evidence[t.name] = trace
            io = read(t / "timing_review.json")
            ios[t.name] = dict(original=read(t / "timing.json"), supplement=io)
            rows.append(dict(**e, receipt=rc, effort=cfg, diagnostic=io["diagnostic"]))
    check(len(set(threads)) == len(threads), "reused session")
    for j in range(0, 40, 8):
        check(
            [
                row["task"]
                for row in sorted(
                    rows[j : j + 8], key=lambda x: x["receipt"]["started"]
                )
            ]
            == [x["task"] for x in PLAN[j // 8]],
            "order",
        )
        if j:
            check(
                max(row["receipt"]["ended"] for row in rows[j - 8 : j])
                <= min(row["receipt"]["started"] for row in rows[j : j + 8]),
                "overlap",
            )
    concurrent = peak = 0
    for when, k in sorted(bounds):
        concurrent += k
        peak = max(peak, concurrent)
    elapsed = (
        datetime.fromisoformat(max(bounds)[0]) - datetime.fromisoformat(min(bounds)[0])
    ).total_seconds()
    result = {
        route: {
            g: report([r for r in rows if g == "all" or r["configuration"] == g], route)
            for g in ["G1", "G2", "G3", "G4", "all"]
        }
        for route in ["raw_root", "reviewed"]
    }
    out = dict(
        started=min(bounds)[0],
        ended=max(bounds)[0],
        duration_seconds=elapsed,
        peak_client_processes=peak,
        sessions=len(threads),
        client_verified=sum(r["effort"]["client_verified"] for r in rows),
        server_effort_echo="unverifiable",
        completed=sum(r["receipt"]["completed"] for r in rows),
        planned=40,
        retries=0,
        groups=result,
        rows=rows,
        limits=read(ROOT / "protocol.json")["metrics"],
        stage2_calls_on_tasks=0,
    )
    write(ROOT / "post/results.json", out)
    write(ROOT / "post/timing_evidence.json", ios)
    write(ROOT / "post/four_stages.json", evidence)
    print({k: v for k, v in out.items() if k not in ["groups", "rows", "limits"]})
    for g, x in result["reviewed"].items():
        print(g, x["tasks"], x["supplementary_journal"], x["errors"])


if __name__ == "__main__":
    collect()
