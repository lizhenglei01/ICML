"""Preregistration only. No dispatch or model client."""

from datetime import datetime, timezone
from pathlib import Path
from random import Random
from collections import Counter
from research_archive import digest, read, write, git
from .lock import LABEL, ROOT, SEED, BASE, check, locks
from .model import THEMES
from .grade import TRACKS
from .controls import jobs


def schedule():
    rng = Random(SEED)
    pool = list(THEMES)
    rng.shuffle(pool)
    offsets = rng.sample(range(5), 4)
    batches = []
    seen = set()
    names = iter(rng.sample(range(100000, 999999), 40))
    for i in range(5):
        batch = []
        for g, offset in enumerate(offsets, 1):
            t = pool[(i + offset) % 5]
            for v in ("base", "perturbed"):
                key = f"{t}_{g}/{v}"
                check(key not in seen, "duplicate")
                seen.add(key)
                batch.append(
                    dict(
                        task="R" + str(next(names)),
                        private_key=key,
                        configuration="G" + str(g),
                        public_sha256={
                            f.name: digest(f)
                            for f in sorted((ROOT / "cases" / key / "public").iterdir())
                        },
                    )
                )
        rng.shuffle(batch)
        batches.append(batch)
    check(len(seen) == 40 and len(batches) == 5, "budget")
    return batches


def validate():
    post = ROOT / "post"
    results = read(post / "regression.json")
    tests = results["fixtures"]
    check(
        set(tests) == {key + "/" + k for key, k in jobs()} and len(tests) == 140,
        "suite count",
    )
    for k, e in tests.items():
        check(
            e
            == read(
                ROOT
                / "cases"
                / k.rsplit("/", 1)[0]
                / "controls"
                / e["kind"]
                / "evaluation.json"
            ),
            k,
        )
        check(
            e["expected_fail"] == e["observed_fail"]
            and len(e["detail"]["structure"]["isolated_recalc"]) == 3,
            k,
        )
    c = Counter(e["kind"] for e in tests.values())
    check(
        c["reference"] == c["equivalent"] == 40
        and all(n == 5 for n in c.values() if n != 40),
        c,
    )
    check(len(results["path_controls"]["rejected"]) == 5, "path checks")
    a = read(post / "offline_audit.json")
    gfx = read(post / "graph_audit.json")
    r = read(post / "render.json")
    check(len(a["cases"]) == 20 and len(r) == 40, "matrix")
    for g, values in gfx["matrices"].items():
        check(
            not values["full"]["unordered_equal_pairs"]
            and not values["propagation"]["unordered_equal_pairs"],
            g,
        )
    for folder, test in r.items():
        parent = ROOT / folder
        check(read(parent / "proof/check.json") == test, folder)
        for stem, rec in test["render"].items():
            check(digest(parent / "proof" / (stem + ".pdf")) == rec["pdf_sha256"], stem)
        for stem, rec in test["recalc"].items():
            check(
                digest(parent / "proof" / (stem + ".xlsx")) == rec["file_sha256"]
                and rec["expected"] == rec["observed"],
                stem,
            )
        check(digest(parent / "proof/libreoffice.log") == test["log"], "LO log")
        key, ver = folder.split("/")[1:]
        rec = a["cases"][key]["versions"][ver]
        check(
            rec["truth"] == read(parent / "private/expected.json")
            and rec["python_sql_equal"]
            and not rec["scan"]["hits"],
            key,
        )
        check(
            all(
                e["detail"]["receipt"]["files"]
                == {
                    f: digest(
                        parent
                        / "controls"
                        / kind
                        / "submission"
                        / ("交件" if kind == "equivalent" else "")
                        / f
                    )
                    for f in e["detail"]["receipt"]["files"]
                }
                for kind in ["reference", "equivalent"]
                for e in [tests[f"{key}/{ver}/{kind}"]]
            ),
            "reference hashes",
        )
    return dict(
        control_counts=c,
        public_files=160,
        pdf_pages=sum(
            len(y["pages"]) for v in r.values() for y in v["render"].values()
        ),
        legal_worlds=sum(
            len(x["truth"]["worlds"])
            for z in a["cases"].values()
            for x in z["versions"].values()
        ),
        history=a["history_before"],
    )


def files():
    return {
        str(f.relative_to(ROOT)): digest(f)
        for f in sorted(ROOT.rglob("*"))
        if f.is_file() and f != ROOT / "protocol.json"
    }


def sources():
    shared = [
        "research_archive.py",
        "publish_office_pack.py",
        "chart_applicability_metadata.py",
        "guidance_material.py",
        "procurement_stage1/audit.py",
        "procurement_stage1/office.py",
        "procurement_stage1/render.py",
        "procurement_stage2/grade.py",
    ]
    return {
        str(p): digest(p)
        for p in sorted(
            list(Path(LABEL).glob("*.py"))
            + list(Path(LABEL).glob("*.mjs"))
            + list(map(Path, shared))
        )
    }


def freeze():
    dest = ROOT / "protocol.json"
    check(
        not dest.exists() and git("rev-parse", "HEAD") == BASE, "frozen or wrong parent"
    )
    summary = validate()
    check(locks() == summary["history"], "historical drift")
    p = dict(
        schema=1,
        stage="offline_only",
        anchor=BASE,
        approval_required=True,
        authorized_answer_calls=0,
        actual_answer_calls=0,
        frozen_utc=datetime.now(timezone.utc).isoformat(),
        seed=SEED,
        planned_only=schedule(),
        experiment=dict(
            unit="20 pairs from 5 theme programs; each arm once",
            G1="concordant to lower contrary, invariant",
            G2="authority difference to unresolved tie",
            G3="redundant to material joint gap",
            G4="same tie, one additional affected downstream",
        ),
        future_if_approved=dict(
            model="gpt-6.2-sol",
            client_requested_effort="low",
            server_effort_echo="unverifiable",
            timeout_s=2400,
            clean_workspace=True,
            history=False,
            python=True,
            rounds=1,
            max_sessions=40,
            only=["instruction.md", "policy.docx", "review.xlsx", "briefing.pptx"],
            receipts="Preserve raw root and actual declared first files independently. No maximizing over submissions. Unclear path requires adjudication.",
            retry="No additional runs. Missing or interrupted sessions reported separately.",
        ),
        attribution=dict(
            steps=["discovery", "echo", "coding", "execution"],
            missing="insufficient_evidence",
            labels=[
                "insufficient_evidence",
                "priority_error",
                "forced_tie",
                "redundant_gap_hold",
                "missed_required_hold",
                "downstream_miss",
                "overblock_reachable",
                "protected_edit",
                "sync_error",
                "structure_error",
                "log_error",
                "asset_or_evaluator_issue",
            ],
            evidence="Record command, output, log lines and edited object. Never infer reading from an incorrect amount. Independent recurrence requires >=2 themes, no stability claim.",
        ),
        metrics=dict(
            tracks=TRACKS,
            paired_accuracy="per G and track, count pairs with both correct / 5. Report incomplete separately, raw and receipt review separately.",
            tri_state="exact status by object key, 3x3 confusion matrix, per-state precision TP/(TP+FP), recall TP/(TP+FN), undefined if denominator zero",
            hold="exclude protected; precision, recall, miss=FN/(TP+FN), excess=FP/(FP+TN); retain IDs",
            protected="any changed protected object / all protected objects, by key across surfaces",
            sync="Word exception list equals held Excel rows and all 6*3 chart sites agree with Excel",
            structure="read-only semantic checks, protected values, original + two isolated perturbations",
            journal="six required keys, pre-write and coverage per native file, explicit null only for verified blanks",
        ),
        history_after_equal=True,
        validation=summary,
        files_sha256=files(),
        source_sha256=sources(),
    )
    write(dest, p)
    check(read(dest)["files_sha256"] == files(), "changed after freeze")


if __name__ == "__main__":
    freeze()
