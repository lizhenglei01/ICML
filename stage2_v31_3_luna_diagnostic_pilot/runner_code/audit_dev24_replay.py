"""Verify the frozen mock archives and compute paired tables without regrading."""

import json
from pathlib import Path
from collections import Counter
import v31_grade_and_stats as g

BASE = g.ROOT.parent / "v31_3_frozen_dev24/frozen_dev24"
OUT = g.ROOT / "runs/acceptance313_dev24"


def verify(profile, manifest):
    root = OUT.with_name(OUT.name + "_" + profile)
    roster = g.load(root / "roster.json")
    rows = [json.loads(s) for s in (root / "graded.jsonl").read_text().splitlines()]
    assert len(rows) == len(roster) == 24 and len({r["slot_id"] for r in rows}) == 24
    assert g.load(root / "preflight_report.json")["passed"]
    assert Counter((r["family"], r["source"], r["arm"]) for r in rows) == Counter(
        (f, s, a) for f in manifest["families"] for s in ["B", "Astar"] for a in "CKUH"
    )
    for item, r in zip(roster, rows, strict=True):
        sd = root / "slots" / r["slot_id"]
        assert r == g.load(sd / "grade.json")
        assert all(r[k] == v for k, v in item.items())
        assert (
            r["provider"] == "mock"
            and r["model"] == profile
            and r["status"] == "completed"
        )
        assert (
            r["grading_version"] == "v3.1.3"
            and not r["pending_review"]
            and r["final_review"] is None
        )
        assert r["primary_status"] in {"passed", "failed_static", "failed_response"}
        assert r["dual_status"] in {"passed", "failed_static", "failed_response"}
        assert r["failure_type"] == r["primary_failure_type"]
        key = Path(r["key_path"])
        assert key == BASE / "private" / r["family"] / r["source"] / "key.json"
        assert (
            g.sha(key)
            == r["key_hash"]
            == manifest["hashes"][str(key.relative_to(BASE))]
        )
        record = g.load(sd / "slot_record.json")
        archive = sd / "first_submission"
        assert (
            {p.name: g.sha(p) for p in archive.iterdir()}
            == r["first_submission"]
            == record["first_submission"]
        )
        assert set(record["first_submission"]) == {"output.xlsx", "decision.json"}
        assert len(list((sd / "attempts").iterdir())) == 1
        assert g.sha(sd / "workdir/workbook.xlsx") == r["input_hash"]
        assert g.sha(sd / "workdir/prompt.txt") == r["prompt_hash"]
        for branch, file in [
            ("primary", "primary_r_cf.json"),
            ("dual", "dual_cf.json"),
        ]:
            original = g.load(sd / file)
            for suffix in ("pass", "status", "scores", "failure_type", "evidence"):
                k = branch + "_" + suffix
                assert original[k] == r[k]
    return rows


def audit(paired_only=False):
    manifest = g.load(BASE / "freeze_manifest.json")
    assert manifest["slots"] == 24 and all(
        g.sha(BASE / p) == h for p, h in manifest["hashes"].items()
    )
    profiles = g.load(OUT / "offline_144.json")["profiles"]
    groups = {}
    first_counts = {}
    for name in ["gold", "noop"] if paired_only else g.PROFILES:
        rows = groups[name] = verify(name, manifest)
        p = profiles[name]
        assert p["archive_verified"] and p["resume"] == dict(
            executed=0, skipped=24, errors=0
        )
        first_counts[name] = p["first"]
        assert first_counts[name] == dict(executed=24, skipped=0, errors=0)
        if name == "extra_wrong_ref":
            assert p["verified_wrong"] == p["detected"] == 18
            assert not p["unverified_non_H"] and p["dual_review"] == 18
            for v in p["verification"].values():
                assert g.close(v["after"] - v["before"], 1)
                assert not g.close(v["observed"], v["expected"])
        assert p["primary"]["exact"] == p["primary"]["tol_1e-10"]
        assert p["dual"]["exact"] == p["dual"]["tol_1e-10"]
        for r in rows:
            h = r["arm"] == "H"
            assert r["primary_scores"]["exact"] == r["primary_scores"]["tol_1e-10"]
            assert r["dual_scores"]["exact"] == r["dual_scores"]["tol_1e-10"]
            assert r["dual_review"] == (name == "extra_wrong_ref" and not h)
            if name == "extra_wrong_ref":
                if h:
                    assert r["primary_pass"] and r["dual_pass"]
                elif p["verification"][r["slot_id"]]:
                    assert (
                        r["dual_review"]
                        and r["primary_pass"]
                        and r["dual_pass"] is False
                    )
                    assert r["dual_failure_type"] == "model_stealthy_extra_ref"
                    assert r["dual_status"] == "failed_response"
                    assert r["primary_failure_type"] is None
                    witness = p["verification"][r["slot_id"]]
                    probe = r["dual_evidence"][0]
                    k = g.load(Path(r["key_path"]))["target"]
                    assert probe["candidate_only"] and probe["reset"] and probe["valid"]
                    assert all(
                        probe[x] == witness[x] for x in ("address", "before", "after")
                    )
                    assert all(
                        g.close(probe[x][k], witness[x])
                        for x in ("expected", "observed")
                    )
                    assert r["r_probe_count"] == r["dual_probe_count"] == 4
                continue
            expected = name == "gold" or (name in ["noop", "wrong_const"] and h)
            assert r["primary_pass"] == expected == r["dual_pass"]
    results = {}
    for tier in g.TIERS[2:]:
        dest = OUT.with_name(OUT.name + "_gold") / "tol_1e-10" / tier
        result = g.stats([groups["gold"], groups["noop"]], dest, tier=tier)
        assert len((dest / "paired_input.jsonl").read_text().splitlines()) == 48
        assert (
            result["families"] == manifest["families"] and len(result["by_model"]) == 2
        )
        for name, model in result["by_model"].items():
            assert (
                sum(x["pass_count"] for x in model["rates"].values())
                == {"mock-gold": 24, "mock-noop": 6}[name]
            )
            assert model["contrasts"]["matched_gap_B_minus_Astar"]["n"] == 3
        assert result["by_model"]["mock-gold"]["primary_exact_two_sided_p"] == 1
        for source in ["B", "Astar"]:
            effect = result["by_model"]["mock-noop"]["secondary"][source + "_U_minus_H"]
            assert (
                effect["n"] == 3
                and effect["mean_difference"] == -1
                and effect["p"] == 0.25
            )
        results[tier] = dict(
            path=str(dest.relative_to(g.ROOT)),
            primary_p=result["by_model"]["mock-gold"]["primary_exact_two_sided_p"],
            input_sha256=g.sha(dest / "paired_input.jsonl"),
        )
    if not paired_only:
        assert (OUT / "exit_code").read_text().strip() == "0"
        g.dump(
            OUT / "archive_audit.json",
            dict(
                first_runs=first_counts,
                verified_submissions=144,
                verified_files=288,
                attempts=144,
                manifest_sha256=g.sha(BASE / "freeze_manifest.json"),
                frozen_files=len(manifest["hashes"]),
                roster_sha256=manifest["roster_sha256"],
                paired=results,
                model_calls=0,
            ),
        )
    print(results)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    audit()
