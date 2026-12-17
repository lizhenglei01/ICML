"""Close the construction phase. Never import the held-out programs here."""

from pathlib import Path
from unittest.mock import patch
import sys
from research_archive import Archive, verify_inventory, git
from selective_five import protocol as v1
from .config import (
    LABEL,
    RUN,
    ROOT,
    STORE,
    OLD,
    BASE,
    SRC,
    PRIVATE,
    check,
    history,
    read,
    write,
    digest,
    fp,
    now,
    SEED,
    STRATEGIES,
)

PUBLIC = Path("experiments") / LABEL
ARTIFACTS = ["offline_audit.json", "regression.json", "render.json", "graph_audit.json"]


def verify_registration():
    r = read(ROOT / "registration.json")
    check(history() == r["history"], "baseline changed")
    check(
        all(digest(SRC / n) == s for n, s in r["source"].items()),
        "selection or holdout changed",
    )
    check(__package__ + ".holdout" not in sys.modules, "holdout imported prematurely")
    return r


def checked():
    candidate = read(ROOT / "candidates.json")
    check(candidate["design"] == verify_registration(), "registration mismatch")
    metrics = read(ROOT / "precheck.json")
    check(all(i["passed"] for i in metrics["thresholds"].values()), "gate")
    test = read(ROOT / "post/regression.json")
    check(len(test["io_probes"]) == 25, "real writes")
    for key, r in test["io_probes"].items():
        check(
            r["journal"]["passed"] == (key.split("/")[1] in ("early", "atomic"))
            and not r["timing"]["synthetic"],
            key,
        )
    for key, r in test["fixtures"].items():
        check(not r["timing"]["synthetic"] and not r["timing"]["queue_overflow"], key)
        base, kind = key.rsplit("/", 1)
        case = ROOT / "cases" / base / "controls" / kind
        folder = case / "submission" / r["detail"]["receipt"]["selected"]
        check(
            all(
                digest(folder / f) == v
                for f, v in r["detail"]["receipt"]["files"].items()
            ),
            key,
        )
    with patch.object(v1, "ROOT", ROOT), patch.object(v1, "SEED", SEED):
        summary = v1.validate()
        plan = v1.schedule()
    check(
        summary["pdf_pages"] == 200
        and summary["legal_worlds"] == 85
        and len(plan) == 5,
        "coverage",
    )
    audit = read(ROOT / "post/offline_audit.json")
    for k, v in candidate["search"].items():
        check(
            len(v["sequence"]) == v["first_accepted"]
            and v["sequence"][-1] == [fp(v["candidates"]), "accept"]
            and v["counts"]["accept"] == 1,
            k,
        )
        for version, d in zip(("base", "perturbed"), v["candidates"]):
            a = audit["cases"][k]["versions"][version]
            check(
                a["public_readback"] == d
                and not a["scan"]["hits"]
                and a["python_sql_equal"],
                k,
            )
            check(
                all(
                    digest(ROOT / "cases" / k / version / "public" / f) == s
                    for f, s in a["sha256"].items()
                ),
                k,
            )
    audit.update(
        candidate_search=candidate,
        gate=metrics["thresholds"],
        template_reuse=metrics["template_reuse"],
        changed_objects=metrics["affected"],
        graph_check=read(ROOT / "post/graph_audit.json")["matrices"]["G4"]["full"][
            "typed_isomorphic"
        ],
    )
    write(ROOT / "post/offline_audit.json", audit)
    return summary, plan


def freeze():
    check(
        not STORE.exists()
        and not PUBLIC.exists()
        and not (ROOT / "protocol.json").exists(),
        "already archived",
    )
    check(git("rev-parse", "HEAD") == BASE, "wrong parent")
    summary, plan = checked()
    inherited = read(OLD / "protocol.json")
    source = {**v1.sources(), **{str(p): digest(p) for p in sorted(SRC.glob("*.py"))}}
    p = dict(
        schema=2,
        stage="1b_offline_pre_holdout",
        anchor=BASE,
        registration=read(ROOT / "registration.json"),
        frozen_utc=now(),
        seed=SEED,
        approval_required=True,
        authorized_answer_calls=0,
        actual_answer_calls=0,
        planned_only=plan,
        validation=summary,
        source_sha256=source,
        history_after_equal=True,
        gate=read(ROOT / "precheck.json")["thresholds"],
        frozen_before_holdout=True,
        files_sha256={
            str(f.relative_to(ROOT)): digest(f)
            for f in sorted(ROOT.rglob("*"))
            if f.is_file()
        },
        **{
            k: inherited[k]
            for k in ["future_if_approved", "experiment", "attribution", "metrics"]
        }
    )
    write(ROOT / "protocol.json", p)
    a = Archive(LABEL, RUN, private_root=PRIVATE)
    for f in sorted(ROOT.rglob("*")):
        if f.is_file():
            k = f.relative_to(ROOT)
            a.add(
                f,
                k,
                next(
                    (
                        v
                        for v in [
                            "public",
                            "private",
                            "proof",
                            "controls",
                            "post",
                            "io",
                        ]
                        if v in k.parts
                    ),
                    "pre_registration",
                ),
            )
    for file, pin in source.items():
        check(pin == digest(Path(file)), file)
        a.add(Path(file), Path("source") / file, "frozen_source")
    a.seal(
        "五主题选择性执行 · 1b 留出前封存",
        "selective_execution",
        dict(
            base=BASE,
            phase="before_holdout",
            answer_calls=0,
            public_tasks=40,
            pairs=20,
            historical_manifests=17,
            historical_records=7614,
            plan_and_protocol=digest(STORE / "protocol.json"),
            registration=digest(STORE / "registration.json"),
            source=source,
            results={k: digest(STORE / "post" / k) for k in ARTIFACTS},
            gate_passed=True,
            candidates=sum(
                x["first_accepted"]
                for x in read(ROOT / "candidates.json")["search"].values()
            ),
        ),
    )
    pin = digest(STORE / "inventory.json")
    verify_inventory(STORE, pin)
    print("sealed", len(a.files), pin)


if __name__ == "__main__":
    freeze()
