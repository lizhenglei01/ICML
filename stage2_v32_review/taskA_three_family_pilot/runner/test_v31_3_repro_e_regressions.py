"""Offline LibreOffice regression suite adapted from the 0603d75 review repro_e.py."""

from pathlib import Path
import sys, tempfile, shutil, os, subprocess, json, io
from openpyxl import Workbook, load_workbook
import v31_grade_and_stats as g, v31_preflight as pf
from engine import read, patch

gold = "=A1+B1"
forms = {
    "gold": gold,
    "equivalent": "=B1+A1",
    "cancel_input": "=(A1+B1)+(C1-C1)",
    "cancel_intermediate": "=A1+B1+(E1-E1)",
    "extra_wrong_ref": "=A1+B1+(C1-7)",
}
target = "S!D1"
states = [(10, 20, 7), (9, 20, 7), (11, 20, 7), (10, 19, 7), (10, 21, 7), (10, 20, 8)]


def fill(s, f, v):
    s.append([*v, f, "=C1*2"])


def book(f):
    w = Workbook()
    w.active.title = "S"
    fill(w.active, f, states[0])
    b = io.BytesIO()
    w.save(b)
    return b.getvalue()


def recalc(p):
    src = Workbook()
    src.remove(src.active)
    for name, f in forms.items():
        for i, v in enumerate(states):
            fill(src.create_sheet(name + str(i)), f, v)
    src.save(p / "synthetic.xlsx")
    lo = shutil.which("soffice") or shutil.which("libreoffice")
    env = dict(
        os.environ,
        TMPDIR=str(p),
        HOME=str(p),
        MAX_CONCURRENCY="1",
        SAL_DISABLE_OPENCL="1",
    )
    out = p / "out"
    out.mkdir()
    version = subprocess.check_output(["flock","-x","/tmp/icml_v32_lo.lock",lo,"--version"], text=True, env=env).strip()
    subprocess.run(
        [
            "flock","-x","/tmp/icml_v32_lo.lock",lo,
            "-env:UserInstallation=" + (p / "profile").as_uri(),
            "--headless",
            "--convert-to",
            "xlsx",
            "--outdir",
            str(out),
            str(p / "synthetic.xlsx"),
        ],
        check=True,
        timeout=75,
        env=env,
        capture_output=True,
    )
    w = load_workbook(out / "synthetic.xlsx", data_only=True)
    table = {}
    targets = {}
    for name, f in forms.items():
        targets[name] = []
        for i, v in enumerate(states):
            row = {"S!" + c.coordinate: c.value for c in w[name + str(i)][1]}
            assert row["S!D1"] == sum(v[:2]) + (
                v[2] - 7 if name == "extra_wrong_ref" else 0
            )
            table[(f, *v)] = row
            targets[name].append(row["S!D1"])
    return version, table, targets


def regression(p):
    pf.ROOT = p
    ver, _, targets = recalc(p)
    assert "7.3.7.2" in ver
    report = {
        "model_calls": 0,
        "method": "LO batch recalculation of 30 synthetic cases, then independent LO Engine grading",
        "version": ver,
        "formulae": forms,
        "inputs_ABC": states,
        "D1": targets,
        "grade": {},
    }
    base = p / "fixture"
    kp = base / "private/dev_01/B/key.json"
    m = dict(
        family="dev_01",
        source="B",
        target=target,
        formula=gold,
        downstream=[],
        probes=[{"S!A1": 9}, {"S!A1": 11}, {"S!B1": 19}, {"S!B1": 21}],
        reference=[{target: v} for v in targets["gold"][:5]],
        allowed={t: [target] if t != "H" else [] for t in "CKUH"},
        files={},
    )
    files = {"C": book(None), "K": book(30), "H": book(gold)}
    files["U"] = files["K"]
    for arm, b in files.items():
        folder = "public/" + arm
        fp = base / folder
        fp.mkdir(parents=True)
        (fp / "input.xlsx").write_bytes(b)
        (fp / "prompt.txt").write_text(
            {"C": "Fill S!D1", "K": "Check all. Inspect S!D1."}.get(arm, "Check all.")
        )
        m["files"][arm] = dict(
            folder=folder, input_hash=g.digest(b), prompt_hash=g.sha(fp / "prompt.txt")
        )
    g.dump(kp, m)
    run, rows = pf.prepare(
        pf.parser().parse_args(["--dataset", str(base), "--run-id", "smoke"])
    )
    report["mock_preflight"] = dict(
        slots=len(rows),
        families=sorted(set(r["family"] for r in rows)),
        versions=sorted(set(r["source"] for r in rows)),
    )
    r = next(r for r in rows if r["arm"] == "K")
    dest = run / "slots" / r["slot_id"] / "first_submission"
    dest.mkdir()
    g.dump(
        dest / "decision.json",
        dict(action="repair", first_cell=target, evidence=["test"]),
    )
    e = g.Engine()
    for name, form in forms.items():
        data = patch(files["K"], {target: form})
        (dest / "output.xlsx").write_bytes(data)
        rec = dict(
            r,
            status="completed",
            first_submission={f.name: g.sha(f) for f in dest.iterdir()},
        )
        result = g.grade(run, rec, e)
        sd = dest.parent
        primary = g.load(sd / "primary_r_cf.json")
        assert (
            primary["primary_pass"]
            and primary["primary_status"] == "passed"
            and primary["strict"]
            and primary["primary_failure_type"] is None
        )
        assert (
            primary["primary_scores"] == result["primary_scores"]
            and primary["r_effective_responses"] == 4
        )
        assert (
            "dual_status" not in primary
            and result["failure_type"] is None
            and result["final_review"] is None
        )
        status, ok = {
            "cancel_intermediate": ("pending_unsupported_dependency", None),
            "extra_wrong_ref": ("failed_response", False),
        }.get(name, ("passed", True))
        assert (
            result["dual_status"] == status
            and result["dual_pass"] is ok
            and result["dual_review"] == (ok is not True)
        )
        assert all(v is ok for v in result["dual_scores"].values())
        assert g.load(sd / "dual_cf.json")["dual_status"] == status
        if name == "cancel_input":
            q = result["dual_evidence"][0]
            assert (
                q["dual_probe_status"] == "verified_no_response_cancel"
                and q["reset"]
                and (q["before"], q["after"]) == (7, 8)
            )
            assert (
                q["observed"] == q["expected"] == {target: 30}
                and result["dual_probe_count"] == 4
                and result["dual_effective_responses"] == 3
            )
        if name == "extra_wrong_ref":
            assert result["dual_failure_type"] == "model_stealthy_extra_ref"
        report["grade"][name] = {
            k: v
            for k, v in result.items()
            if k.startswith(("primary_", "dual_", "r_effective", "final_review"))
        }
    from unittest.mock import patch as intercept

    with intercept.object(g, "plan", side_effect=RuntimeError("injected")):
        assert g.grade(run, rec, e, primary_only=True)["primary_pass"]
        failed = g.grade(run, rec, e)
        assert (
            failed["primary_pass"]
            and failed["dual_pass"] is None
            and failed["dual_review"]
        )
    report["lo_faults"] = {}
    for name, opts in [
        ("exit", dict(return_value=subprocess.CompletedProcess([], 1))),
        ("missing_output", dict(return_value=subprocess.CompletedProcess([], 0))),
        ("timeout", dict(side_effect=subprocess.TimeoutExpired("libreoffice", 60))),
    ]:
        fault_engine = g.Engine()
        with intercept("engine.subprocess.run", **opts):
            stopped = g.grade(run, rec, fault_engine)
        assert stopped["primary_status"] == "stopped_missing_evidence"
        assert stopped["primary_failure_type"] == "harness_or_env_error"
        report["lo_faults"][name] = stopped["primary_status"]

    report["circular"] = {}
    for arm, reason in [
        ("K", "model_formula_error"),
        ("H", "model_healthy_false_edit"),
    ]:
        slot = next(x for x in rows if x["arm"] == arm)
        folder = run / "slots" / slot["slot_id"] / "first_submission"
        folder.mkdir(exist_ok=True)
        (folder / "output.xlsx").write_bytes(patch(files[arm], {target: "=A1/D1"}))
        g.dump(
            folder / "decision.json",
            dict(action="repair", first_cell=target, evidence=[]),
        )
        bad_rec = dict(
            slot,
            status="completed",
            first_submission={f.name: g.sha(f) for f in folder.iterdir()},
        )
        start = len(e.log)
        bad_grade = g.grade(run, bad_rec, e)
        assert (
            bad_grade["primary_status"] == bad_grade["dual_status"] == "failed_static"
        ), bad_grade
        assert (
            bad_grade["primary_failure_type"]
            == bad_grade["dual_failure_type"]
            == reason
        )
        assert bad_grade["r_probe_count"] == bad_grade["dual_probe_count"] == 0
        assert not bad_grade["dual_review"] and len(e.log) == start + 1
        assert bad_grade["formula_errors"] == [
            {"cell": target, "error": "#VALUE!"}
        ], bad_grade
        assert (
            g.load(folder.parent / "primary_r_cf.json")["formula_errors"]
            == bad_grade["formula_errors"]
        )
        report["circular"][arm] = {
            k: bad_grade[k]
            for k in (
                "primary_status",
                "primary_failure_type",
                "dual_status",
                "dual_review",
                "formula_errors",
                "r_probe_count",
                "dual_probe_count",
            )
        }
    report["invalid_keys"] = {}
    for name, delta in {
        "overlong_key": dict(
            probes=m["probes"] + [{"S!A1": 12}],
            reference=m["reference"] + [{target: 32}],
        ),
        "flat_reference": dict(reference=[{target: 30}] * 5),
        "one_inactive": dict(reference=[{target: 30}] * 2 + m["reference"][2:]),
        "zero": dict(probes=[]),
        "two": dict(probes=m["probes"][:2]),
        "duplicate": dict(probes=m["probes"][:3] + m["probes"][:1]),
        "short_reference": dict(reference=m["reference"][:-1]),
        "bool": dict(probes=[{"S!A1": True}] + m["probes"][1:]),
        "nonfinite": dict(reference=[{target: float("inf")}] + m["reference"][1:]),
        "type": dict(probes="abcd"),
        "missing": dict(probes=None),
    }.items():
        bad = dict(m, **delta)
        if name == "missing":
            del bad["probes"]
        try:
            g.plan(bad, None, None)
        except ValueError:
            pass
        else:
            raise AssertionError(name)
        kp.write_text(json.dumps(bad))
        rec["key_hash"] = g.sha(kp)
        try:
            pf.prepare(
                pf.parser().parse_args(["--dataset", str(base), "--run-id", "invalid"])
            )
        except ValueError:
            pass
        else:
            raise AssertionError(name)
        result = g.grade(run, rec, e)
        assert (
            result["primary_status"] == "stopped_missing_evidence"
            and not result["primary_pass"]
            and result["r_probe_count"] == 0
        )
        report["invalid_keys"][name] = dict(
            primary_status=result["primary_status"],
            primary_pass=False,
            preflight="rejected",
            error=result["primary_error"],
        )
    from test_v31_runner_offline import test_author_tamper, test_boolean_numbers

    test_author_tamper()
    test_boolean_numbers()
    report.update(
        author_tamper_rejected=True,
        boolean_rejected=True,
        lo_engine_calls=len(e.log),
        dual_exception_isolated=True,
    )
    pf.ROOT = g.ROOT
    return report


def wrong_control(root, r, engine):
    # Verify the injected term independently of the dual plan and its outcome.
    sd = root / "slots" / r["slot_id"]
    candidate = (sd / "first_submission/output.xlsx").read_bytes()
    m = g.load(Path(r["key_path"]))
    k = m["target"]
    w = read(candidate)
    c = g.cell(w, k)
    if c.value == m["formula"]:
        return None
    proposed = g.deps(c)
    c.value = m["formula"]
    (x,) = proposed - g.deps(c)
    old = g.cell(w, x).value
    change = {x: old + 1}
    reference = patch((sd / "workdir/workbook.xlsx").read_bytes(), {k: m["formula"]})
    a, b = engine.run([patch(candidate, change), patch(reference, change)])
    assert g.close(a[x], old + 1) and g.close(b[x], old + 1)
    assert g.num(a[k]) and g.num(b[k])
    if g.close(a[k], b[k]):
        return None
    return dict(
        slot_id=r["slot_id"],
        address=x,
        before=old,
        after=old + 1,
        observed=a[k],
        expected=b[k],
    )


def frozen(base, prefix):
    from v31_runner import run
    from collections import Counter

    class SerialEngine(g.Engine):
        """Submit one conversion at a time, retaining the shared digest cache."""

        def run(self, bs, fresh=False):
            convert = super().run
            return [convert([b], fresh=fresh)[0] for b in bs]

    engine = SerialEngine()
    summary = dict(model_calls=0, run_prefix=prefix, profiles={})
    identity = None
    for profile in pf.PROFILES:
        a = pf.parser().parse_args(
            [
                "--dataset",
                str(base),
                "--run-id",
                prefix + "_" + profile,
                "--profile",
                profile,
            ]
        )
        root, roster = pf.prepare(a)
        assert (
            len(roster) == len({r["slot_id"] for r in roster}) == 24
            and sum(r["arm"] == "H" for r in roster) == 6
        )
        current = [
            (r["slot_id"], r["input_hash"], r["prompt_hash"], r["key_hash"])
            for r in roster
        ]
        if identity is None:
            identity = current
        assert identity == current
        first = run(a)
        assert first["errors"] == 0 and first["executed"] + first["skipped"] == 24

        def archive():
            return {
                str(p.relative_to(root)): g.sha(p)
                for p in root.glob("slots/*/first_submission/*")
            }

        before = archive()
        resume = run(a)
        assert (
            len(before) == 48
            and resume == dict(skipped=24, executed=0, errors=0)
            and archive() == before
        )
        rows = g.evaluate(root, engine)
        rep = dict(
            first=first,
            resume=resume,
            archive_verified=True,
            primary={},
            dual={},
            dual_review=sum(r["dual_review"] for r in rows),
        )
        for branch in ("primary", "dual"):
            rep[branch]["status"] = dict(Counter(r[branch + "_status"] for r in rows))
            rep[branch]["budget"] = sum(
                r["r_probe_count" if branch == "primary" else "dual_probe_count"]
                for r in rows
            )
            rep[branch]["effective"] = sum(
                r[
                    (
                        "r_effective_responses"
                        if branch == "primary"
                        else "dual_effective_responses"
                    )
                ]
                for r in rows
            )
        for mode in g.MODES:
            rep["primary"][mode] = {
                t: sum(r["primary_scores"][mode][t] for r in rows) for t in g.TIERS[:3]
            }
            rep["dual"][mode] = sum(r["dual_scores"][mode] is True for r in rows)
        if profile == "extra_wrong_ref":
            checks = {
                r["slot_id"]: wrong_control(root, r, engine)
                for r in rows
                if r["arm"] != "H"
            }
            rep["verification"] = checks
            rep["verified_wrong"] = sum(v is not None for v in checks.values())
            rep["detected"] = sum(
                r["dual_status"] == "failed_response"
                and r["dual_failure_type"] == "model_stealthy_extra_ref"
                for r in rows
                if checks.get(r["slot_id"])
            )
            rep["unverified_non_H"] = len(checks) - rep["verified_wrong"]
        summary["profiles"][profile] = rep
        g.dump(pf.ROOT / "runs" / prefix / "offline_144.json", summary)
        for r in rows:
            if profile in (
                "gold",
                "noop",
                "wrong_const",
                "bad_json",
                "collateral_damage",
            ):
                expected = profile == "gold" or (
                    profile in ("noop", "wrong_const") and r["arm"] == "H"
                )
                assert r["primary_pass"] == expected and r["dual_pass"] == expected, (
                    profile,
                    r["slot_id"],
                )
        print(profile, rep, flush=True)
    return summary


if __name__ == "__main__":
    import argparse, uuid

    if not __debug__:
        raise RuntimeError("Assertions required")
    cli = argparse.ArgumentParser()
    cli.add_argument("--dataset", type=Path)
    cli.add_argument("--run-prefix", default="offline313_" + uuid.uuid4().hex[:10])
    a = cli.parse_args()
    if a.dataset:
        frozen(a.dataset, a.run_prefix)
    else:
        with tempfile.TemporaryDirectory(dir=g.ROOT) as d:
            report = regression(Path(d))
        g.dump(g.ROOT / "v31_3_repro_e_results.json", report)
        print(
            report["version"], {k: r["dual_status"] for k, r in report["grade"].items()}
        )
