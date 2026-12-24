from pathlib import Path
import csv, json, sys, hashlib, re, time, os

D = Path(__file__).resolve().parent
S = D.parents[1]
F = S / "v32_6_remediation/trackA_error_contract_and_cli"
P = D / "private_isolated_inputs"
O = D / "private_runs"
I = "C059 C033 C018 C061 C030 C040".split()


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_bytes())


def dump(p, x):
    Path(p).write_text(
        json.dumps(x, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )


def frozen():
    return {n: sha(F / n) for n in ("run_m2plus_v326.py", "judge_v326.py")}


def orig(i):
    assert i in I
    return S / "v31_merged_coldstart_registry/sealed_gpt_22groups" / (i + ".xlsx")


def stat(p):
    return [p.stat().st_size, p.stat().st_mtime_ns, p.stat().st_ctime_ns]


def prepare():
    a = load(
        S
        / "v32_5_builder_generalization/task2_tier2_rights_audit/tier2_17_deep_audit.json"
    )
    r = list(
        csv.DictReader(
            open(
                S
                / "v32_1_remediation/trackC_registry_and_builder/reconciled_61_families_70_files.csv"
            )
        )
    )
    e = load(
        S / "v32_3_mainline_e2e/p0_2_coldstart_subpool_rights/raw_audit_evidence.json"
    )
    notice = ""
    records = {}
    for i in I:
        x = next(x for x in a if x["candidate_id"] == i)
        y = next(x for x in r if x["file_id"] == i)
        z = next(x for x in e if x["candidate_id"] == i)
        p = orig(i)
        h = x["sealed_sha256"]
        assert (
            p.name == y["filename"] == z["file"]
            and x["merged_family_id"] == y["merged_family_id"] == z["family"]
            and x["pinned_commit"] == y["commit"] == z["commit"]
            and x["repo"] == y["repo"]
        )
        assert (
            x["repo_license_spdx"] == "MIT"
            and x["license_excerpt"] in z["license"]
            and "Permission is hereby granted" in z["license"]
        )
        assert (
            h == y["sha256"] == z["sha256"] and x["xlsx_size_bytes"] == p.stat().st_size
        )
        if i == "C033":
            assert (
                h == "af05c78000c66f15ee6e200cc7d969fc75895f5497913457f95595fb8ad1b3fe"
                and p.stat().st_size == 116510
            )
        assert sha(p) == h
        notice += i + " @ " + y["commit"] + "\n" + z["license"] + "\n"
        records[i] = dict(
            family=y["merged_family_id"],
            commit=y["commit"],
            sha256=h,
            stat=stat(p),
            approved=True,
            license="MIT",
        )
    n = P / "NOTICE_MIT_GITHUB6.txt"
    n.write_text(notice)
    dump(
        "approval_and_mit_notices.json",
        dict(
            owner_approved_at="2026-12-24T19:03:47+08:00",
            scope="仅限本机隔离离线构题盲测",
            external_model_input="hold",
            public_release="hold",
            model_calls=0,
            notice=str(n.relative_to(D)),
            notice_sha256=sha(n),
            records=records,
            before=frozen(),
        ),
    )
    for i in I:
        p = orig(i)
        q = P / p.name
        with q.open("xb") as f:
            f.write(p.read_bytes())
        q.chmod(0o400)
        assert sha(q) == records[i]["sha256"]


if __name__ == "__main__":
    prepare()
