"""Offline audit. No imports from the experiment runners."""

import argparse, csv, json, re, hashlib, tempfile, py_compile
from pathlib import Path
from collections import Counter

root = Path(__file__).resolve().parents[1]
summary = root / "independent_audit/v32_1_independent_audit_summary.json"
manifest = root / "SHA256SUMS.txt"
dirs = {p.name[5]: p for p in root.glob("track*")}


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def read(p):
    return p.read_text(encoding="utf-8-sig")


def data(t, n):
    return json.loads(read(dirs[t] / (n + ".json")))


def rows(t, n):
    return list(csv.DictReader(read(dirs[t] / (n + ".csv")).splitlines(keepends=True)))


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def scan():
    secret = re.compile(
        r"""(?i)-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----|\b(?:sk-[\w-]{16,}|gh[pousr]_\w{20,}|github_pat_\w{20,}|A(?:KIA|SIA)[A-Z0-9]{16}|AIza[\w-]{30,}|ya29\.[\w.-]{20,}|eyJ[\w-]{10,}\.[\w-]+\.[\w-]+|bearer\s+[\w.~+/-]{10,})|(?:api[_-]?key|access[_-]?token|password|client_secret|auth_token)["']?\s*[:=]\s*["']?[\w.+/-]{16,}|private_blind_audit_key[.]json|manual[_]seed"""
    )
    names = re.compile(
        "(?i)"
        + "|".join(
            [
                "de" + "ll",
                "micro" + "soft",
                "tc" + "s",
                "ama" + "zon",
                "ms" + "ft",
                "in" + "fosys",
                "wi" + "pro",
                "sie" + "mens",
                "hita" + "chi",
                "cg[ _]?power",
            ]
        )
    )
    host = re.compile(
        r"(?i)/(?:home|root|media|mnt|users|tmp|run/user|opt|var/tmp)/|[A-Z]:\\(?:Users|Documents)\\"
    )
    n = 0
    with tempfile.TemporaryDirectory() as tmp:
        for p in sorted(root.rglob("*")):
            check(
                not p.is_symlink()
                and p.name.lower()
                not in ("__pycache__", "private", "cache", "anonymous_inputs"),
                p,
            )
            if p.is_dir():
                continue
            check(
                p.suffix.lower() in (".md", ".json", ".jsonl", ".csv", ".py", ".txt")
                and p.stat().st_size < 5000000,
                p,
            )
            txt = read(p)
            for pat in [
                secret,
                names,
                host,
            ]:
                m = pat.search(
                    txt.replace("/" + "tmp" + "/icml_v32_lo.lock", "")
                    if pat is host and p.suffix == ".py"
                    else txt
                )
                if m:
                    raise ValueError((p, txt.count("\n", 0, m.start()) + 1))
            if p.suffix == ".py":
                n += 1
                py_compile.compile(str(p), cfile=str(Path(tmp) / str(n)), doraise=True)
            if p.suffix == ".json":
                json.loads(txt)
            if p.suffix == ".jsonl":
                list(map(json.loads, txt.splitlines()))
    return dict(
        compiled=n, forbidden=0, credential_hits=0, identity_hits=0, host_path_hits=0
    )


def compare(table, records):
    check(
        len(table) == len(records)
        and all(
            all(str(r[k] if r[k] is not None else "") == v for k, v in row.items())
            for row, r in zip(table, records)
        ),
        "CSV vs JSON",
    )


def pilot():
    src = root.parent / "stage2_v32_review/taskA_three_family_pilot/unified_slots.json"
    slots = json.loads(read(src))
    replay = data("B", "pilot180")
    stats = data("A", "unified_stats")
    key = "tol_1e-10_StaticStrict+R_CF"
    check(
        replay["source_sha"] == sha(src)
        and len(slots) == stats["total_rows"] == len(replay["records"]) == 180,
        "pilot provenance",
    )
    compare(rows("B", "pilot180"), replay["records"])
    for x, y in zip(slots, replay["records"]):
        check(
            all(
                x[k] == y[k]
                for k in ("system", "slot", "family", "source", "arm", "output_sha")
            )
            and y["old_verdict"] == ("PASS" if x[key] else "FAIL"),
            "pilot join",
        )
    result = {}
    for system, group in stats["systems"].items():
        scores = {
            (x["family"], x["source"], x["seed"], x["arm"]): x[key]
            for x in slots
            if x["system"] == system
        }
        check(
            len(scores) == group["n"] and sum(scores.values()) == group["passed"],
            system,
        )
        if "PSR_pairs" in group:
            pairs = sum(
                v and scores[f, s, i, "H"]
                for (f, s, i, a), v in scores.items()
                if a == "U"
            )
            check(pairs == group["PSR_pairs"], system)
            if system in ("codex", "deepseek", "gemini"):
                result[system] = [len(scores), sum(scores.values()), pairs]
    check(
        result == dict(codex=[24, 19, 2], deepseek=[24, 19, 1], gemini=[24, 24, 6]),
        "live",
    )
    g = [x[key] for x in slots if x["system"] not in result]
    check([len(g), sum(g)] == [108, 46], "G")
    return dict(rows=len(slots), live_n_pass_pairs=result, G_pass=sum(g))


def holdout():
    b = dirs["B"]
    policy = data("B", "frozen_probe_policy")
    frozen = data("B", "frozen_holdout96_manifest")
    check(
        frozen["policy_hash"] == sha(b / "frozen_probe_policy.json")
        and frozen["builder_hash"] == sha(b / "build_holdout_96.py")
        and policy["sha256"] == sha(b / "probe_selector_v321.py")
        and all(
            sha(b / name) == digest
            for name, digest in policy["files"].items()
            if name
            in {
                "common.py",
                "legacy.py",
                "dev_regression/post.json",
                "dev_regression/dev_regression_pre_fix.json",
            }
        )
        and len(policy["files"]) == 4,
        "policy",
    )
    blind = data("B", "blind_results")
    check(
        blind["manifest"] == sha(dirs["B"] / "frozen_holdout96_manifest.json"), "freeze"
    )
    items = frozen["items"]
    labels = {x["id"]: x["label"] for x in items}
    check(
        len(items) == 96 and Counter(labels.values()) == {"PASS": 48, "FAIL": 48},
        "labels",
    )
    compare(rows("B", "verdicts"), blind["records"])
    result = {}
    for k, expected in [(4, 28), (6, 16)]:
        group = [x for x in blind["records"] if x["method"] == "V3.2.1" and x["k"] == k]
        check(len(group) == 96 and {x["id"]: x["label"] for x in group} == labels, k)
        fa = sum(x["verdict"] == "PASS" and labels[x["id"]] == "FAIL" for x in group)
        (m,) = [
            x
            for x in rows("B", "metrics")
            if x["method"] == "V3.2.1" and x["family"] == "ALL" and int(x["k"]) == k
        ]
        check(fa == expected == int(m["FA"]) and float(m["FAR"]) == fa / 48, k)
        result[f"K{k}"] = f"{fa}/48"
    return dict(n=len(labels), FAR=result)


def registry():
    files = rows("C", "reconciled_61_families_70_files")
    reps = [x["family_id"] for x in files if x["is_representative"] == "1"]
    check(
        len(files) == len({x["sha256"] for x in files}) == 70
        and len(reps) == len(set(reps)) == 61
        and set(reps) == {x["family_id"] for x in files},
        "representatives",
    )
    merged = len({x["merged_family_id"] for x in files})
    summary = data("C", "reconciled_registry_summary")
    check(
        merged == 60
        and [
            summary[k] for k in ("files", "representatives", "distinct_merged_families")
        ]
        == [70, 61, 60],
        "merged",
    )
    ids = {x["repo"] for x in files}
    for name in ("github_metadata", "license_headers"):
        log = data("C", name)
        check(
            set(log) <= ids
            and all(
                re.fullmatch("[0-9a-f]{64}", v)
                for v in [
                    *ids,
                    *(x["source_url"] for x in files),
                    *(x["endpoint"] for x in log.values()),
                ]
            ),
            name,
        )
    candidates = rows("C", "all_static_candidates")
    valid = {x["u_sha256"] for x in candidates if x["valid_B"] == "True"}
    joint = {x["u_sha256"] for x in candidates if x["joint"] == "True"}
    total = data("C", "builder_summary")["total"]
    check(
        len(candidates) == len(valid) == total["valid_B"] == 130
        and joint <= valid
        and len(joint) == total["joint"] == 111,
        "builder",
    )
    return dict(
        files=len(files),
        local=len(reps),
        merged=merged,
        valid_B=len(valid),
        joint=len(joint),
    )


def power(n):
    # Enumerate discordant wins and losses under probabilities .35, .15, .50.
    from math import comb, fsum

    terms = []
    for m in range(n + 1):
        for wins in range(m + 1):
            tail = sum(comb(m, j) for j in range(min(wins, m - wins) + 1))
            if 2 * tail / 2**m <= 0.05:
                terms.append(
                    comb(n, m)
                    * comb(m, wins)
                    * 0.35**wins
                    * 0.15 ** (m - wins)
                    * 0.5 ** (n - m)
                )
    return fsum(terms)


def design():
    plan = data("D", "power_cost_v321")
    compare(rows("D", "power_cost_v321"), plan["rows"])
    counts = sorted({r["families"] * r["systems"] * 2 * 4 for r in plan["rows"]})
    protocol = read(dirs["D"] / "v32_1_preregistration_protocol.md")
    check(
        len(plan["rows"]) == 64
        and counts == [288, 480, 720, 960]
        and all(f"|{n//24}|{n}|" in protocol for n in counts),
        "24N",
    )
    exact = {f"n{n}_delta20": power(n) for n in (40, 120)}
    check(
        all(abs(plan["reference"][k] - p) < 1e-12 for k, p in exact.items())
        and [round(p, 4) for p in exact.values()] == [0.3544, 0.8622],
        "McNemar",
    )
    return dict(slots=counts, exact_McNemar=exact)


def audit():
    return dict(
        scan=scan(),
        pilot=pilot(),
        holdout=holdout(),
        registry=registry(),
        design=design(),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--build", action="store_true")
    build = parser.parse_args().build
    result = json.dumps(audit(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if build:
        summary.write_text(result, encoding="utf8")
    check(read(summary) == result, "summary mismatch")
    hashes = "".join(
        f"{sha(p)}  {p.relative_to(root)}\n"
        for p in sorted(root.rglob("*"))
        if p.is_file() and p != manifest
    )
    if build:
        manifest.write_text(hashes, encoding="utf8")
    check(read(manifest) == hashes, "manifest mismatch")
    check(scan() == json.loads(result)["scan"], "final scan")
    print("PASS", len(hashes.splitlines()), "files verified")
