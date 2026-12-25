from pathlib import Path
import csv, json, subprocess, hashlib, random, itertools, argparse, io
from statistics import mean
from fractions import Fraction as F
from collections import Counter, defaultdict

D = Path(__file__).resolve().parent
R = D.parent
SHA = "9c64055ca484d37f6918203dbea4c950d6e3bdf8"
FLAGS = dict(
    model_calls=0,
    public_release="hold",
    external_model_input="hold",
    human_audit_status="pending",
)


def manifest(t):
    base = R.parent / "stage2_v351_deepening_review"
    return next(base.glob({"A":"P0C*/frozen_planB*json", "B":"P0BD*/frozen*152*json", "C":"P0BD*/frozen*39*json"}[t]))


def history():
    b = (R.parent / "stage2_v35_live_and_batch8_review/T8A/tier2_openai_152slot_4state_merged.csv").read_bytes()
    assert (
        hashlib.sha256(b).hexdigest()
        == "ce61778c6055074d0978515295fc62453957d967216eb87305c703e04549357c"
    )
    rows = list(csv.DictReader(io.StringIO(b.decode())))
    for r in rows:
        for k in ["New_K4", "New_K6", "decision", "static"]:
            r[k] = {"True": True, "False": False}[r[k]]
        r["changed"] = int(r["changed"])
    return rows


def validate(rows, tag):
    plan = {r["id"]: r for r in json.loads(manifest(tag).read_text())["slots"]}
    seen = set()
    keys = set()
    for x in rows:
        i = x["id"]
        key = tuple(x[k] for k in ("family", "task", "layout", "arm"))
        if i in seen or key in keys:
            raise ValueError("duplicate key")
        if i not in plan or any(
            x[k] != plan[i][k] for k in ("family", "task", "layout", "arm")
        ):
            raise ValueError("unexpected key")
        for k in ["input_sha256", "prompt_sha256"]:
            if x.setdefault(k, plan[i][k]) != plan[i][k]:
                raise ValueError("hash mismatch")
        seen.add(i)
        keys.add(key)
    if seen != plan.keys():
        raise ValueError(f"missing {len(plan.keys()-seen)} slots")


def effects(vals):
    out = {}
    for mode in ("target", "family"):
        v = [sum(g) if mode == "target" else mean(g) for g in vals.values()]
        denom = sum(map(len, vals.values())) if mode == "target" else len(v)
        p = sum(
            abs(sum(a * b for a, b in zip(v, s))) >= abs(sum(v))
            for s in itertools.product((-1, 1), repeat=len(v))
        ) / 2 ** len(v)
        out[mode] = dict(pp=round(float(100 * sum(v) / denom), 2), p=p)
    return out


def summarize(rows):
    pairs = defaultdict(dict)
    unrated = 0
    for x in sorted(rows, key=lambda r: r["id"]):
        y = x["New_K4"]
        if x.get("infra") or type(y) != bool or x.get("grading_stop"):
            unrated += 1
            continue
        pairs[x["family"], x["task"], x["layout"]][x["arm"]] = int(y)

    def grid(arms):
        return dict(
            sorted(
                Counter(
                    "".join(str(g[a]) for a in arms)
                    for g in pairs.values()
                    if set(arms) <= g.keys()
                ).items()
            )
        )

    targets = defaultdict(dict)
    ku = defaultdict(list)
    interaction = defaultdict(list)
    for (f, t, l), g in pairs.items():
        if "K" in g and "U" in g:
            targets[f, t][l] = F(g["K"] - g["U"])
    for (f, t), g in targets.items():
        ku[f].append(mean(g.values()))
        if "B" in g and "A*" in g:
            interaction[f].append(g["B"] - g["A*"])
    edits = [
        r
        for r in rows
        if r["arm"] in "KU"
        and not r.get("infra")
        and not r.get("grading_stop")
        and type(r["New_K4"]) == bool
    ]
    uh = grid("UH")
    cu = grid("CU")
    result = dict(
        n=len(rows),
        families=len({x["family"] for x in rows}),
        targets=len({x["task"] for x in rows}),
        unrated=unrated,
        passed={
            a: sum(g.get(a, 0) for g in pairs.values())
            for a in sorted({x["arm"] for x in rows})
        },
        PSR=[uh.get("11", 0), sum(uh.values())],
        UH=uh,
        KU=grid("KU"),
        CKU=grid("CKU"),
        CU_failure_overlap=cu.get("00", 0) if cu else None,
        requests=len(edits),
        rewritten=sum(bool(x["changed"]) for x in edits),
        rewritten_pass=sum(x["New_K4"] for x in edits if x["changed"]),
        false_preserve=sum(
            x["action"] == "preserve" and not x["decision"] for x in edits
        ),
        hit_no_write=sum(x["decision"] and not x["changed"] for x in edits),
    )
    if not unrated:
        if ku:
            result["K_minus_U"] = effects(ku)
        if interaction:
            result["interaction"] = effects(interaction)
    return result


def regress():
    rows = history()
    validate(rows, "B")
    res = summarize(rows)
    rng = random.Random(20261225)
    for _ in range(20):
        rng.shuffle(rows)
        validate(rows, "B")
        assert summarize(rows) == res
    for bad, msg in [(rows + [rows[0]], "duplicate"), (rows[1:], "missing")]:
        try:
            validate(bad, "B")
        except ValueError as e:
            assert msg in str(e)
        else:
            raise AssertionError(msg)
    return dict(**res, shuffles=20, duplicate_rejected=True, missing_rejected=True)


def main():
    p = argparse.ArgumentParser()
    for t in "ABC":
        p.add_argument("-" + t, type=Path, help="completed score export JSON")
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    results = {"history": regress(), **FLAGS}
    diff = []
    for tag, suite in zip("ABC", ["extrap112", "sys2_152", "bcrop39"]):
        path = getattr(args, tag)
        if not path:
            continue
        data = json.loads(path.read_text())
        if data["suite"] != suite:
            raise ValueError("suite mismatch")
        rows = data["rows"]
        validate(rows, tag)
        results[tag] = summarize(rows)
        if tag == "A":
            merged = history() + rows
            results["merged13"] = summarize(merged)
            results["conservative11"] = summarize(
                [x for x in merged if x["family"] not in ("B7_016", "B7_026")]
            )
        for x in rows:
            scores = [x["static"], x["New_K4"], x["New_K6"], x.get("Domain-Safe K24")]
            if len(set(scores) - {None}) > 1 or x.get("grading_stop"):
                diff.append(
                    [
                        tag,
                        hashlib.sha256(x["id"].encode()).hexdigest(),
                        *scores,
                        x.get("grading_stop", False),
                        x.get("infra"),
                    ]
                )
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "summary.json").write_text(json.dumps(results, indent=2))
        with (args.out / "grader_disagreements.csv").open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(
                [
                    "suite",
                    "id_sha256",
                    "Static",
                    "New_K4",
                    "New_K6",
                    "Domain-Safe K24",
                    "stop",
                    "infra",
                ]
            )
            w.writerows(sorted(diff))
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
