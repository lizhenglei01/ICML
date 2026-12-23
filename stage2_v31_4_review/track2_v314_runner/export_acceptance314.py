"""Verify and export only allowlisted V3.1.4 offline evidence. No model calls."""

import json
from pathlib import Path
import audit_dev24_replay as audit
from audit_dev24_replay import g, BASE

OUT = g.ROOT / "runs/acceptance314_dev24"
DRY = OUT.parent / "preflight314_dryrun"
DIGEST = "d1f0f58ecb93e5a7f8f0760418f78b95391e8cb493046f403dea0ce7f0138269"
IDENTITY = "family source arm input_hash prompt_hash key_hash".split()
FIELDS = (
    IDENTITY
    + """slot_id first_submission primary_status primary_pass primary_failure_type
 dual_status dual_pass dual_failure_type dual_review r_probe_count r_effective_responses
 dual_probe_count dual_effective_responses""".split()
)


def clean(text):
    assert "/" not in text and "\\" not in text
    assert not any(
        n.casefold() in text.casefold() for n in g.load(BASE / "company_names.json")
    )
    return text


def dry_check():
    report = g.load(DRY / "preflight_report.json")
    assert report == dict(passed=True, slots=24, roster_sha256=DIGEST)
    assert not list(DRY.glob("slots/*/attempts"))
    roster = g.load(DRY / "roster.json")
    assert all(
        (r["provider"], r["model"], r["effort"]) == ("codex", "gpt-6-luna", "medium")
        for r in roster
    )
    signatures = sorted([[r[k] for k in IDENTITY] for r in roster])
    assert g.digest(json.dumps(signatures, ensure_ascii=False).encode()) == DIGEST
    assert len({r["slot_id"] for r in roster}) == 24
    guard = g.load(g.ROOT / "v31_4_guard_results.json")
    assert guard["model_calls"] == 0 and guard["tests"]["preflight_slots"] == 24
    public = dict(
        report,
        provider="codex",
        model="gpt-6-luna",
        effort="medium",
        model_calls=0,
        guard=guard["tests"],
    )
    clean(json.dumps(public))
    g.dump(OUT / "deidentified_preflight.json", public)
    return {r["slot_id"]: [r[k] for k in IDENTITY] for r in roster}


def export():
    slots = dry_check()
    manifest = g.load(BASE / "freeze_manifest.json")
    assert manifest["roster_sha256"] == DIGEST
    audit.OUT = OUT
    audit.audit()
    summary = g.load(OUT / "offline_144.json")
    assert summary["model_calls"] == 0
    evidence = []
    totals = dict(primary_reference=0, dual_reference=0, dual_candidate=0)
    for profile in g.PROFILES:
        root = OUT.with_name(OUT.name + "_" + profile)
        for r in audit.verify(profile, manifest):
            sid = r["slot_id"]
            assert [r[k] for k in IDENTITY] == slots[sid]
            attempts = list((root / "slots" / sid / "attempts").iterdir())
            assert len(attempts) == 1 and attempts[0].name == r["session_id"]
            out = dict(
                profile=profile, attempts=len(attempts), **{k: r[k] for k in FIELDS}
            )
            m = g.load(Path(r["key_path"]))
            g.validate_evidence(m)
            k = m["target"]
            assert (
                r["r_probe_count"]
                == r["r_effective_responses"]
                == len(r.get("r_evidence", []))
            )
            assert (
                r["dual_probe_count"]
                == r["dual_effective_responses"]
                == len(r["dual_evidence"])
            )
            for branch, probes in [
                ("primary", r.get("r_evidence", [])),
                ("dual", r["dual_evidence"]),
            ]:
                refs = []
                for q in probes:
                    assert (
                        q["valid"]
                        and q["reset"]
                        and not g.close(q["before"], q["after"])
                    )
                    if q["candidate_only"]:
                        assert (
                            branch == "dual"
                            and profile == "extra_wrong_ref"
                            and r["arm"] != "H"
                        )
                        totals["dual_candidate"] += 1
                        continue
                    before, after = q["reference_before"][k], q["expected"][k]
                    assert q["reference_changed"] and not g.close(before, after)
                    assert before == m["reference"][0][k]
                    idx = m["probes"].index({q["address"]: q["after"]})
                    assert after == m["reference"][idx + 1][k]
                    refs.append([before, after])
                    totals[branch + "_reference"] += 1
                out[branch + "_reference_target_pairs"] = refs
            if profile == "extra_wrong_ref" and r["arm"] != "H":
                witness = summary["profiles"][profile]["verification"][sid]
                q = r["dual_evidence"][0]
                out["verification"] = dict(
                    address_sha256=g.digest(witness["address"].encode()),
                    observed_before=q["observed_before"][k],
                    expected_before=q["reference_before"][k],
                    **{
                        f: witness[f]
                        for f in ("before", "after", "observed", "expected")
                    }
                )
                assert g.close(q["observed_before"][k], q["reference_before"][k])
            evidence.append(out)
    assert len(evidence) == len({(r["profile"], r["slot_id"]) for r in evidence}) == 144
    assert totals["dual_candidate"] == sum("verification" in r for r in evidence) == 18
    target = OUT / "deidentified_144_slots.jsonl"
    text = clean("".join(json.dumps(r, allow_nan=False) + "\n" for r in evidence))
    target.write_text(text)
    assert [json.loads(s) for s in target.read_text().splitlines()] == evidence
    info = dict(
        roster_sha256=DIGEST,
        slots=len(evidence),
        sha256=g.sha(target),
        verified_probes=totals,
        model_calls=0,
    )
    g.dump(OUT / "evidence_summary.json", info)
    print(info)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    export()
