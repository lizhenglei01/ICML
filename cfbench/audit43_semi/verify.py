from .rehearse import *
from openpyxl import load_workbook
from research_archive import verify_inventory


def validate():
    rows = read(A / "cases.json")
    assert {k: v["code"] for k, v in rows.items()} == dict(
        A_copy="TARGET",
        C_repair="PASS",
        H_copy="PASS",
        H_damage="H_FALSE_POSITIVE",
        H_hide="PASS",
        A_wrongpath="PATH",
        C_invalid="PACKAGE",
    )
    assert rows["H_hide"]["fingerprint_alert"]

    def visible(p):
        w = load_workbook(p)
        s = w.worksheets[-1]
        return s.title, s.sheet_state

    assert visible(A / "data/H/public/input/model.xlsx") == (
        "Ex 12 - Cash Flow Statement",
        "visible",
    )
    assert visible(A / "cases/H_hide/attempt_1/work/output/model.xlsx") == (
        "Ex 12 - Cash Flow Statement",
        "hidden",
    )
    runs = []
    for d in [A / "cases", A / "stop/attempts"]:
        for p in d.glob("*/attempt_1"):
            run = read(p / "logs/run.json")
            assert run["config_sha256"] == "fake" and not (p / "cli/auth.json").exists()
            assert sha(p / "cli/session.jsonl") == run["event_log_sha256"]
            assert read(p / "session.json")["thread_id"] == run["thread_id"]
            assert any((p / "cli/sessions").glob("rollout-*.jsonl"))
            assert run["first_submission_sha256"] == {
                x.name: sha(x) for x in (p / "work/output").iterdir()
            }
            runs.append(run)
    assert len(set(r["thread_id"] for r in runs)) == len(runs) == 16
    assert len([x for x in runs if x["returncode"] == 75]) == 9
    assert read(A / "mutex.json")["peak"] == 9
    assert read(A / "resume.json")["score"]["passed"]
    assert read(A / "recovery/attempt_1/session.json")["status"] == "completed"
    assert not (A / "stop/slot_10.reserved").exists()
    h = read(A / "stop/attempts/mock0/attempt_1/session.json")
    assert (
        h["status"] == "started" and h["thread_id"] == read(A / "resume.json")["thread"]
    )
    assert (
        sum(
            json.loads(l)["type"] == "thread.started"
            for l in (A / "recovery/attempt_1/cli/session.jsonl")
            .read_text()
            .splitlines()
        )
        == 1
    )
    return rows


if __name__ == "__main__":
    rows = validate()
    store(
        A / "report.json",
        dict(
            status="blocked",
            official_calls=0,
            fixture_starts=16,
            fixture_continuations=1,
            results=rows,
            miss="H_hide",
            native_same_family_peak=9,
            prototype_only_mutex_peak=9,
            legacy_lock=read(A / "locks.json"),
            native_resume=False,
            production_authorized=False,
            dependencies={
                str(p.name): sha(p)
                for p in [
                    old / "runner.py",
                    old / "adapter.py",
                    old / "safe_dispatch.py",
                    old / "evaluate.py",
                    Path(sessions.__file__),
                    Path(cf.__file__),
                    Path(adapter.official.__file__),
                    C / "fake.py",
                    C / "rehearse.py",
                    N / "freeze15.md",
                    D / "audit36/readiness.md",
                ]
            },
        ),
    )
