"""Offline grading only. No provider imports or submissions."""

import csv, random, itertools
from run_24n_coldstart_eval_v329 import (
    W,
    E,
    J,
    stats,
    need,
    read,
    save,
    verify,
    sha,
    context,
    args,
    models,
    Path,
    tempfile,
    io,
    json,
    shutil,
)
import v31_grade_and_stats as vg
from probe_selector_v321 import select

scores = ["strict_primary_pass", "roundtrip_sensitivity_pass", "k4_pass", "k6_pass"]


class Calc:
    def __init__(self, errors):
        self.errors = errors
        self.cache = {}

    def run(self, blobs):
        todo = {E.digest(b): b for b in blobs if E.digest(b) not in self.cache}
        if todo:
            rows, meta = J.batch(todo)
            need(not meta["exit"] and rows.keys() == todo.keys(), "conversion failed")
            for h, row in rows.items():
                self.cache[h] = (row, meta["errors"][h])
        result = []
        for b in blobs:
            row, err = self.cache[E.digest(b)]
            if err != self.errors:
                raise E.FormulaErrors(err or {"baseline": "changed"})
            result.append(row)
        return result


def tail(j, out, profile):
    if j.row["arm"] != "H" or not vg.decision(out, {}, "H").get("correct"):
        return False
    try:
        b = E.read((out / "output.xlsx").read_bytes())
    except Exception:
        return False
    raw = j.gold.read_bytes()
    a = E.read(raw)
    buf = io.BytesIO()
    a.save(buf)
    noop = buf.getvalue()
    if (
        profile == "synthetic_tail"
        and j.control
        and j.row["system"] == "mock_openai"
        and j.row["source"] == "B"
    ):
        key = next(
            E.key(c) for c in E.cells(E.read(noop)) if E.num(c.value) and c.value == 0
        )
        noop = J.intervene(noop, key, 5e-17)
    c = E.read(noop)
    change = vg.compare(a, b, [])["changes"]
    if (
        not change
        or change != vg.compare(a, c, [])["changes"]
        or not vg.compare(c, b, [])["preserved"]
    ):
        return False
    for k in change:
        x, y = E.cell(a, k), E.cell(b, k)
        if not (
            x.data_type == y.data_type == "n"
            and E.num(x.value)
            and E.num(y.value)
            and E.close(x.value, y.value)
        ):
            return False
        y.value = x.value
    return vg.compare(a, b, [])["preserved"]


def reference(j, calc):
    b = j.gold.read_bytes()
    w = E.read(b)
    base = [E.cell(w, k).value for k in j.drivers]
    plans = [dict(zip(j.drivers, q)) for q in [base] + select(base, ["real"] * 2, 6)]
    fields = [j.target, *j.children]
    qs = [{}] + j.probes + plans
    rows = calc.run([E.patch(b, q) if q else b for q in qs])
    for q, row in zip(qs, rows):
        need(
            all(E.close(row.get(k), v) for k, v in q.items())
            and all(E.num(row.get(k)) or isinstance(row.get(k), str) for k in fields),
            "invalid reference",
        )
    key = dict(
        target=j.target,
        formula=E.cell(w, j.target).value,
        probes=j.probes,
        downstream=j.children,
        allowed={a: [] if a == "H" else [j.target] for a in "CKUH"},
        reference=[{k: r[k] for k in fields} for r in rows[:5]],
    )
    return key, plans, rows[5:]


def grade(root, j, calc, ref):
    m, plans, truth = ref
    rec = verify(root, j)
    x = j.row
    first = rec["first"]
    status = rec["status"]
    out = root / "private" / x["slot"] / "first_submission"
    with tempfile.TemporaryDirectory(dir=root / "private") as tmp:
        t = Path(tmp)
        sd = t / "slots" / x["slot"]
        w = sd / "workdir"
        w.mkdir(parents=True)
        shutil.copyfile(j.d / "input.xlsx", w / "workbook.xlsx")
        shutil.copyfile(j.d / "prompt.txt", w / "prompt.txt")
        shutil.copytree(out, sd / "first_submission")
        kp = t / "key.json"
        save(kp, m)
        info = dict(
            slot_id=x["slot"],
            arm=x["arm"],
            provider=x["system"],
            key_path=str(kp),
            key_hash=sha(kp),
            status="completed",
            first_submission=first,
            input_hash=x["input_sha"],
            prompt_hash=x["prompt_sha"],
        )
        g = vg._primary(t, info, calc, {})
    static = g["scores"]["tol_1e-10"]["StaticStrict"]
    strict = g["business"]
    k4 = k6 = False
    if static:
        b = (out / "output.xlsx").read_bytes()
        try:
            rows = calc.run([E.patch(b, q) for q in plans])
            matches = []
            for q, r, expected in zip(plans, rows, truth, strict=True):
                need(all(E.close(r.get(k), v) for k, v in q.items()), "probe reset")
                matches.append(
                    all(E.close(r.get(k), expected[k]) for k in m["reference"][0])
                )
            k4 = all(matches[:5])
            k6 = all(matches)
        except E.FormulaErrors:
            try:
                rows = calc.run([E.patch(b, q) for q in plans[:5]])
                k4 = all(
                    E.close(r.get(k), expected[k])
                    for r, expected in zip(rows, truth)
                    for k in m["reference"][0]
                )
            except E.FormulaErrors:
                pass
    sensitivity = strict or tail(j, out, status)
    adjud = "scored"
    if status in ("infra_error", "network_error", "model_mismatch"):
        adjud = "infra"
    elif len(first) < 2:
        adjud = (
            "timeout_no_delivery"
            if status in ("timeout", "TimeoutExpired", "TimeoutError")
            else "no_delivery"
        )
    return dict(
        x,
        output_sha=first.get("output.xlsx"),
        decision_sha=first.get("decision.json"),
        adjudication=adjud,
        failure_type=g.get("failure_type"),
        decision_correct=g["decision"].get("correct", False),
        changed_count=len(g["changes"]),
        delivery_status=status,
        primary_status=(
            "passed" if strict else "failed_response" if static else "failed_static"
        ),
        **{stats.DEFAULT_SCORE: strict},
        **dict(zip(scores, [strict, sensitivity, k4, k6]))
    )


def seal(root, jobs):
    return dict(
        archive=E.digest(
            json.dumps([verify(root, j) for j in jobs], sort_keys=True).encode()
        ),
        reports={
            name: sha(root / name)
            for name in (
                "stats.json",
                "main24n_summary.csv",
                "deidentified_24n_slots.jsonl",
                "roster.json",
            )
        },
        code={
            name: sha(W / name)
            for name in (
                "grade_and_report_24n_v329.py",
                "run_24n_coldstart_eval_v329.py",
                "main24n.py",
            )
        },
    )


def report(root, jobs):
    tempfile.tempdir = str(root / "private")
    need("7.3.7.2" in J.version(), "LO version")
    manifest = read(root / "roster.json")["roster"]
    need(manifest == [j.row for j in jobs], "roster drift")
    rows = []
    for _, group in itertools.groupby(
        sorted(jobs, key=lambda j: (j.row["family"], j.row["source"])),
        key=lambda j: (j.row["family"], j.row["source"]),
    ):
        group = list(group)
        j = group[0]
        calc = Calc(j.errors)
        ref = reference(j, calc)
        rows.extend(grade(root, i, calc, ref) for i in group)
    p = root / "deidentified_24n_slots.jsonl"
    p.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))
    rows = stats.read(p)
    tables = {}
    flat = []
    a, b = manifest.copy(), rows.copy()
    random.Random(32).shuffle(a)
    random.Random(731).shuffle(b)
    for score in scores:
        table = stats.summary(manifest, rows, score)
        need(table == stats.summary(a, b, score), "shuffle variance")
        tables[score] = table
        for system, v in table["systems"].items():
            record = dict(system=system, score=score)
            metrics = dict(
                passed=v["total"],
                PSR=v["paired_safe"],
                layout=v["KminusU_layout_interaction"],
            )
            for src, version in v["versions"].items():
                metrics.update(
                    {
                        src + "_" + k: val
                        for k, val in version.items()
                        if k != "U_H_joint_counts"
                    }
                )
            for k, val in metrics.items():
                for prop in ("sum", "evaluable", "total", "estimate"):
                    record[k + "_" + prop] = val[prop]
            flat.append(record)
    with (root / "main24n_summary.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(flat[0]))
        writer.writeheader()
        writer.writerows(flat)
    save(root / "stats.json", dict(shuffle_invariant=True, results=tables))
    save(root / "report_lock.json", seal(root, jobs))
    print([(r["system"], r["score"], r["passed_sum"], r["PSR_sum"]) for r in flat])


if __name__ == "__main__":
    a = args()
    h, jobs, root = context(a)
    need(read(root / "roster.json")["manifest_sha256"] == h, "manifest drift")
    report(root, jobs)
