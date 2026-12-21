"""Finite, equal-cost counterfactual probe selection. No remote calls."""

from cfbench.v33_holdout_bench import ROOT, P, book, read, patch, recalc, dump, sha
from openpyxl.formula.tokenizer import Tokenizer
from openpyxl.utils import range_boundaries, get_column_letter as col
from collections import deque
import re, random, math, itertools, tempfile, time, json, sys, zipfile

DEV = ROOT.parent / "data_v31"
OUT = ROOT / "ablation"


def refs(sheet, formula):
    for tok in Tokenizer(formula).items:
        if tok.subtype != "RANGE":
            continue
        s, _, r = tok.value.replace("$", "").rpartition("!")
        if not re.fullmatch(r"[A-Z]{1,3}\d+(:[A-Z]{1,3}\d+)?", r):
            continue
        l, t, h, b = range_boundaries(r)
        if (b - t + 1) * (h - l + 1) > 2000:
            continue
        for i in range(l, h + 1):
            for j in range(t, b + 1):
                yield (s.strip("'").replace("''", "'") or sheet, col(i) + str(j))


def ancestors(cells, key):
    prev = {key: None}
    todo = deque([key])
    paths = {}
    while todo:
        k = todo.popleft()
        f = cells.get(k)
        if (
            type(f) == float
            and abs(f) > 1e-6
            and abs(f) != 1
            and not 1900 <= f <= 2100
            and not 30000 <= f <= 60000
        ):
            path = []
            p = k
            while p:
                path.append(p)
                p = prev[p]
            paths[k] = path
        if str(f).startswith("="):
            for ref in refs(k[0], f):
                if ref not in prev:
                    prev[ref] = k
                    todo.append(ref)
    return paths


def setup(a):
    if a.startswith("old"):
        fam = a[3:]
        m = read(DEV / (fam + "_double/private/target.json"))
        return DEV / "families" / fam / "gold.xlsx", (m["sheet"], m["cell"])
    d = ROOT / "suite" / a
    return d / "gold.xlsx", tuple(read(d / "audit.json")["target"][:2])


def greedy(sets, k):
    chosen = []
    covered = set()
    for _ in range(min(k, len(sets))):
        i = max(
            (i for i in range(len(sets)) if i not in chosen),
            key=lambda i: len(sets[i] - covered),
        )
        chosen.append(i)
        covered |= sets[i]
    return chosen


if __name__ == "__main__" and sys.argv[1] == "inspect":
    for a in sys.argv[2:]:
        src, key = setup(a)
        cells = book(src)
        paths = ancestors(cells, key)
        print(
            a,
            len(paths),
            [(k, round(cells[k], 6)) for k in list(paths)[:8]],
            flush=True,
        )

# Manually restricted continuous line items only, no calendar, selectors or headcounts.
INDICES = dict(
    olddbg02=[8, 11, 14, 20, 21, 24],
    olddbg11=[0, 1, 3, 4],
    oldfm01=[0, 1, 2, 3, 4],
    oldfm02=[0, 1, 2, 3, 4, 5],
    oldfm12=[0, 1, 2, 3, 4],
    oldfm15=[0, 1],
    dbg03=[0, 1],
    dbg04=[0, 1, 2, 3, 4, 5],
    dbg05=[0, 1],
    dbg09=[0, 1, 2],
)


def prepare(a):
    src, key = setup(a)
    cells = book(src)
    paths = ancestors(cells, key)
    roots = [list(paths)[i] for i in INDICES[a]]
    probes = [{k: 1 + sign * 0.01} for k in roots for sign in (1, -1)]
    probes += [{k: 1.01 for k in roots}, {k: 0.99 for k in roots}]
    plan = read(ROOT.parent / "pilot_v32_loc_decomp_fill7/verified_plan.json")
    fixed = (
        tuple(plan["precedent_probes"][a[3:]])
        if a.startswith("old")
        else next(refs(key[0], cells[key]))
    )
    return src, key, cells, paths, roots, probes, fixed


def measure(a):
    src, key, cells, paths, roots, probes, fixed = prepare(a)
    files = {"gold": src}
    OUT.mkdir(exist_ok=True)
    if a.startswith("old"):
        rows = read(
            ROOT.parent
            / "pilot_v32_loc_decomp_fill7/pilot_v32_loc_decomp_fill7_report.json"
        )["rows"]
        for r in rows:
            if r["family"] != a[3:] or r["condition"] != "A":
                continue
            case = r["family"] + "_" + r["kind"]
            folder = {"luna": "pilot_v31_luna18", "astra": "pilot_v31_model2_18"}[
                r["model"]
            ]
            path = (
                ROOT.parent
                / folder
                / "attempts"
                / case
                / "attempt_1/work/output/model.xlsx"
            )
            assert sha(path) == r["submission_sha"]["model.xlsx"]
            files[r["model"] + "_" + r["kind"]] = path
    # Execute full native submissions. No scores from earlier runs enter the feature construction.
    vals = {}
    times = {}
    with tempfile.TemporaryDirectory(dir="/dev/shm") as td:
        t = P(td)
        for label, path in files.items():
            x = book(path)
            batch = []
            for j, probe in enumerate([{}, *probes, {fixed: 1.01}]):
                mods = {}
                for k, m in probe.items():
                    val = x[k]
                    mods[k] = (
                        val * m
                        if type(val) == float
                        else "=(" + val[1:] + ")*" + str(m)
                    )
                f = t / f"{label}_{j}.xlsx"
                patch(path, f, mods)
                batch.append(f)
            start = time.perf_counter()
            dest = recalc(t, batch)
            times[label] = time.perf_counter() - start
            vals[label] = [book(dest / f.name, True)[key] for f in batch]
            assert all(type(v) == float for v in vals[label])
        dump(
            OUT / (a + ".json"),
            dict(
                files={k: sha(f) for k, f in files.items()},
                key=key,
                roots=[dict(path=paths[k], value=cells[k]) for k in roots],
                fixed=fixed,
                values=vals,
                times=times,
            ),
        )


if __name__ == "__main__" and sys.argv[1] == "measure":
    measure(sys.argv[2])


def different(x, y):
    return not math.isclose(x, y, rel_tol=1e-8, abs_tol=1e-10)


def evaluate(a):
    from openpyxl import Workbook

    src, key, cells, paths, roots, probes, fixed = prepare(a)
    m = read(OUT / (a + ".json"))
    assert m["files"]["gold"] == sha(src)
    y = m["values"]["gold"]
    assert len(y) == len(probes) + 2
    # Replay actual native outputs, with independent mutant formulas at the response layer.
    # All formulas equal the reference at the nominal point. Training sees only stale branches.
    w = Workbook()
    s = w.active
    mutants = {}
    train = []
    test = []
    valid = []
    active = [
        i
        for i in range(len(roots))
        if different(y[2 * i + 1], y[0]) or different(y[2 * i + 2], y[0])
    ]
    assert active, a
    for i in active:
        x = col(2 + i)
        for op in [">", "<"]:
            train.append(f"=IF({x}@{op}1,A$1,A@)")
        test += [f"=A@+A$1*({x}@-1)^2", f"=IF({x}@<0.995,AVERAGE(A@,A$1),A@)"]
    for i, j in zip(active, active[1:]):
        test.append(f"=A@+A$1*({col(2+i)}@-{col(2+j)}@)")
    test += ["=A$1", "=MIN(A@,A$1)", "=MAX(A@,A$1)"]
    valid = ["=+A@", "=SUM(A@:A@)", "=A@*1", "=AVERAGE(A@,A@)"]
    formulas = train + test + valid
    for j, probe in enumerate([{}, *probes, {fixed: 1.01}]):
        s.append(
            [y[j]]
            + [probe.get(k, 1.0) for k in roots]
            + [f.replace("@", str(j + 1)) for f in formulas]
        )
    with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
        t = P(t)
        p = t / "mutants.xlsx"
        w.save(p)
        start = time.perf_counter()
        v = book(recalc(t, [p]) / p.name, True)
        replay = time.perf_counter() - start
    for i, f in enumerate(formulas):
        mutants[i] = [
            v[s.title, col(2 + len(roots) + i) + str(j + 1)] for j in range(len(y))
        ]
        assert not different(mutants[i][0], y[0])
    sets = [
        {i for i in range(len(train)) if different(mutants[i][j], y[j])}
        for j in range(1, len(probes) + 1)
    ]
    graph = [{tuple(k) for r in probe for k in paths[r]} for probe in probes]
    # Materialize selection before consulting held-out outcomes or submissions.
    records = []
    for k in [1, 3, 5]:
        rng = random.Random(20261221)
        choices = dict(
            static=[[]],
            random=[rng.sample(range(len(probes)), k) for _ in range(100)],
            fixed=[[len(probes)]],
            graph=[greedy(graph, k)],
            coverage=[greedy(sets, k)],
        )
        opt = max(
            len(set().union(*(sets[i] for i in pick)))
            for pick in itertools.combinations(range(len(sets)), k)
        )
        actual = len(set().union(*(sets[i] for i in choices["coverage"][0])))
        assert actual + 1e-10 >= (1 - 1 / math.e) * opt
        for method, picks in choices.items():

            def hits(trace):
                return sum(
                    any(different(trace[j], y[j]) for j in [0] + [i + 1 for i in pick])
                    for pick in picks
                ) / len(picks)

            held = [hits(mutants[i]) for i in range(len(train), len(train) + len(test))]
            benign = [
                hits(mutants[i]) for i in range(len(train) + len(test), len(formulas))
            ]
            valid_real = {}
            bad_real = {}
            if a.startswith("old"):
                for row in read(
                    ROOT.parent
                    / "pilot_v32_loc_decomp_fill7/pilot_v32_loc_decomp_fill7_report.json"
                )["rows"]:
                    if row["family"] == a[3:] and row["condition"] == "A":
                        label = row["model"] + "_" + row["kind"]
                        (valid_real if row["fixed"] else bad_real)[label] = hits(
                            m["values"][label]
                        )
            records.append(
                dict(
                    method=method,
                    k=k,
                    selected=picks[0],
                    number_draws=len(picks),
                    train_opt=opt,
                    greedy_hits=actual,
                    held=sum(held),
                    n=len(held),
                    equiv=sum(benign),
                    ne=len(benign),
                    real_bad=bad_real,
                    real_good=valid_real,
                    seconds=sum(m["times"].values())
                    / len(y)
                    / len(m["times"])
                    * (1 + len(picks[0])),
                )
            )
    dump(
        OUT / (a + ".eval.json"),
        dict(
            records=records,
            active=active,
            replay_s=replay,
            train=train,
            heldout=test,
            controls=valid,
            root_order=roots,
            probes=[[list(k) + [v] for k, v in p.items()] for p in probes],
            fixed=fixed,
            train_sets=[sorted(x) for x in sets],
        ),
    )


if __name__ == "__main__" and sys.argv[1] == "evaluate":
    for a in sys.argv[2:]:
        evaluate(a)
        print(a, "PASS", flush=True)


def summarize():
    by = {a: read(OUT / (a + ".eval.json")) for a in INDICES}
    times = {a: read(OUT / (a + ".json"))["times"] for a in by}
    stats = []
    lines = [
        "# 有限预算下的反事实复核",
        "",
        "原六族与四个留出结构上的离线回放。每个交件以基线加最多 k 次干预评估，静态只读基线，固定法只运行一次原固定探针。比例是目标层面，非整题通过率。随机列为 100 次抽样的均值。",
        "",
        "|集合|方法|k|合成留出检出|等价误拒|真实错目标检出|真实正确目标误拒|均摊秒/件|",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for scope in ["dev", "new"]:
        for method in ["static", "random", "fixed", "graph", "coverage"]:
            for k in (1, 3, 5):
                group = [
                    r
                    for a, x in by.items()
                    if a.startswith("old") == (scope == "dev")
                    for r in x["records"]
                    if r["method"] == method and r["k"] == k
                ]

                def ratio(n, d):
                    return [sum(r[n] for r in group), sum(r[d] for r in group)]

                def real(field):
                    v = [x for r in group for x in r[field].values()]
                    return [sum(v), len(v)]

                rates = [
                    ratio("held", "n"),
                    ratio("equiv", "ne"),
                    real("real_bad"),
                    real("real_good"),
                ]
                seconds = sum(r["seconds"] for r in group) / len(group)
                stats.append(
                    dict(scope=scope, method=method, k=k, rates=rates, seconds=seconds)
                )
                lines.append(
                    "|"
                    + scope
                    + "|"
                    + method
                    + "|"
                    + str(k)
                    + "|"
                    + "|".join(f"{u:.2f}/{v}" if v else "—" for u, v in rates)
                    + f"|{seconds:.2f}|"
                )
    lines += [
        "",
        "## 口径与限制",
        "",
        "通过公式引用反向追踪，在人工限定的连续金额和比例上单独或联合上下浮动 1%。公式解析只覆盖可解析的直接地址与有界区域。固定法在原六族沿用原上游 1% 干预，留出用首个直接引用。图覆盖按被触达的依赖路径节点数，完整方法按可区分的训练错解数贪心选取。每个错解被首次检出后不再计增益，故边际增益递减。每步覆盖至少剩余最优差距的 1/k，k 步覆盖至少 1−(1−1/k)^k ≥ 1−1/e，仅适用于固定等价成本的有限训练池。各预算另以枚举校验。",
        "",
        "训练池是单向冻结，留出池用曲率、阈值、相对变化差与封顶保底。合成测试在工作簿真实响应轨迹上用独立 Calc 小表重放，未逐个植回完整工作簿。等价负控同样是响应层重写。新四族按可解析性选取，非独立确证。真实 36 份首交按原目标标签逐件重算，标签部分源自固定扰动，存在对该基线的偏好。静态已可检出的错误不能证明新算法增益。秒数取各族批量重算实测时间按文件数和所用预算分摊，排除图构建、模拟及缓存读取。",
        "",
        "详细路径、探针顺序、实测耗时、模型交件哈希和命中表见 ablation/。",
    ]
    dump(
        ROOT / "v33_dep_verifier_ablation.json",
        dict(
            summary=stats,
            by_family=by,
            times=times,
            rate_order=[
                "held",
                "equivalent_rejection",
                "real_bad",
                "real_good_rejection",
            ],
        ),
    )
    (ROOT / "v33_dep_verifier_ablation.md").write_text("\n".join(lines) + "\n")
