import sys

sys.dont_write_bytecode = True
from discover_standard_tier import *
import tempfile, collections, csv, argparse, hashlib
import desensitize_and_build_dev24 as sanitizer
import locklo


def dump(p, x):
    p.write_text(
        json.dumps(x, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
    )


def sha(p):
    return ad.digest(p.read_bytes())


def seal(name):
    ref = json.loads(
        next(D.glob("v32_wave1/taskD*/sealed_hashes_before.json")).read_text()
    )
    actual = {k: sha(Path(k)) for k in ref}
    dump(OUT / name, actual)
    assert actual == ref and len(actual) == 222


def normalize(fid, x, dev):
    src = sanitizer.SRC / (fid + ".xlsx") if dev else Path(x["path"])
    raw = src.read_bytes()
    if ad.digest(raw) != x["raw_sha256"]:
        raise ValueError("raw mismatch")
    old = sanitizer.clean
    root = sanitizer.SRC
    try:
        if dev:
            assert sha(Path(sanitizer.__file__)) == x["sanitizer_sha256"]
            if "extension_sha256" in x:
                from private import dev3_preprocess

                assert sha(Path(dev3_preprocess.__file__)) == x["extension_sha256"]
                dev3_preprocess.extend(sanitizer)
        else:
            if x.get("approved") is not True:
                raise ValueError("approval absent")

            def clean(s):
                for a, v in sorted(x["redactions"].items(), key=lambda i: -len(i[0])):
                    s = re.sub(re.escape(a), lambda _: v, s, flags=re.I)
                return s

            sanitizer.clean = clean
        with tempfile.TemporaryDirectory() as t:
            sanitizer.SRC = Path(t)
            (Path(t) / (fid + ".xlsx")).write_bytes(raw)
            b = sanitizer.sanitize(fid)
    finally:
        sanitizer.clean = old
        sanitizer.SRC = root
    if ad.digest(b) != x.get("canonical_sha256", x.get("canonical_sanitized_sha256")):
        raise ValueError("canonical mismatch")
    return b


def easy(w, g, base, reject):
    pool = []
    audit = ad.audit(w, base)
    deps, _ = judge.links(w)
    for k in sorted(set(g.bad) | set(g.nodes)):
        try:
            m = g.candidate(k, base)
            if not ad.interior(m, audit):
                raise ValueError("not interior")
            c = cell(w, k)
            if any(
                re.search(
                    r"/\$?" + c.column_letter + r"\$?" + str(c.row) + r"\b",
                    cell(w, t).value,
                )
                for t in g.rev[k]
                if not cell(w, t).value.startswith("=IF(" + c.coordinate + "=0,")
            ):
                raise ValueError("blank denominator")
            m["closure"] = g.closure(m["scope"] + m["downstream"])
            ad.assign(g, m, base)
            m["probes"] = [{t: v} for t, v in judge.drivers(w, deps, k)]
            if len(m["probes"]) != 4:
                raise ValueError("drivers")
            pool.append(m)
        except Exception as ex:
            reject[k] = (
                "missing graph key"
                if isinstance(ex, KeyError)
                else str(ex) or type(ex).__name__
            )
    return sorted(
        pool, key=lambda m: (m["kind"] != "sum", len(m["closure"]), m["target"])
    )


def runbook(root, fid, b, seen):
    h = patch(b, {}, blind=True)
    w = read(h)
    g = Graph(w)
    e = Engine()
    orig, base = e.run([b, h])
    drift = {k for k in orig.keys() | base.keys() if orig.get(k) != base.get(k)}
    for tier, discover in [("standard_tier", candidates), ("easy_tier", easy)]:
        reject = {}
        pool = discover(w, g, base, reject)
        selected = []
        attempts = 0
        if tier == "standard_tier":
            pool.sort(
                key=lambda m: (m["kind"] in seen, len(m["closure"]), m["kind"] != "sum")
            )
        for m in pool:
            k = m["target"]
            if selected or attempts >= 8:
                reject[k] = "family quota" if selected else "budget"
                continue
            print(fid, tier, k, flush=True)
            try:
                if drift.intersection(m["closure"]):
                    raise ValueError("canonical drift")
                attempts += 1
                blobs, a, star = rebuild(g, m, h, e)
                with tempfile.TemporaryDirectory() as t:
                    s, ev = certify(Path(t), blobs, star, m)
                folder = root / fid / tier
                folder.mkdir(parents=True, exist_ok=True)
                for n, x in (blobs | {"A" + z: v for z, v in star.items()}).items():
                    (folder / (n + ".xlsx")).write_bytes(x)
                dump(
                    folder / "result.json", dict(meta=m, astar=a, score=s, evidence=ev)
                )
                selected.append(k)
                if tier == "standard_tier":
                    seen.add(m["kind"])
                print("PASS", m["kind"], flush=True)
            except (
                ValueError,
                KeyError,
                TypeError,
                IndexError,
                ZeroDivisionError,
            ) as ex:
                reject[k] = (
                    "missing graph key"
                    if isinstance(ex, KeyError)
                    else str(ex) or type(ex).__name__
                )
                print("reject", reject[k][:180], flush=True)
        dump(
            root / fid / (tier + ".json"),
            dict(
                rejected=reject,
                selected=selected,
                attempts=attempts,
                total=len(reject) + len(selected),
            ),
        )


def build(root, manifest, dev):
    seen = set()
    hashes = {}
    used = set()
    root.mkdir(exist_ok=True, parents=True)
    for fid, x in manifest.items():
        assert re.fullmatch("[a-zA-Z0-9_-]+", fid)
        if not dev and x.get("approved") is not True:
            raise ValueError("unapproved")
        b = normalize(fid, x, dev)
        record = hashes[fid] = dict(
            raw_sha256=x["raw_sha256"], canonical_sha256=ad.digest(b)
        )
        if ad.digest(b) in used:
            record["duplicate"] = True
            continue
        used.add(ad.digest(b))
        p = root / fid
        p.mkdir(parents=True, exist_ok=True)
        (p / "canonical.xlsx").write_bytes(b)
        runbook(root, fid, b, seen)
    dump(root / "hashes.json", hashes)


CONSENSUS = """Audit all consecutive series of three or more numeric or formula cells across rows or down columns (vertical runs need identical left text labels). Only inspect interior interruptions bracketed by formulas translating to the same expression from both sides. Exclude cells matching an immediate neighbour and zero placeholders for links to a dot. Restore the translated live formula at the sole violation, if any."""
DELIVERY = """ Preserve everything else. Save output.xlsx and decision.json with action (fill, repair or preserve), first_cell (sheet!address, null if clean) and evidence (list of strings)."""


def readjson(p):
    return json.loads(p.read_bytes())


def table(p, rows, keys):
    with p.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def audit_rules(group, primary):
    w = read(group["H"])
    k = key(locate(w, primary["output"]))
    u = read(group["U"])
    rules = [primary]
    for c in cells(w):
        if c.data_type != "f" or key(c) == k or not independent_safe(c):
            continue
        try:
            classify(c)
            candidate = rule(w, key(c))
            if not violations(w, candidate) and not violations(u, candidate):
                rules.append(candidate)
        except (ValueError, KeyError, IndexError):
            continue
        if len(rules) >= 3:
            break
    rules.sort(key=lambda p: json.dumps(p["output"]))
    assert [x for p in rules for x in violations(u, p)] == [k]
    return (
        " ".join(map(policy_prompt, rules)).replace(" No other metric is in scope.", "")
        + " Only these metrics are in scope. Correct at most one error."
    )


def independent_safe(c):
    try:
        return independent(c)
    except Exception:
        return False


def exception(source, record):
    # Approved departure from a live consensus. U and H differ only in authorization.
    data = {}
    files = {}
    for prefix in ("", "A"):
        for arm in "CU":
            w = read((source / (prefix + arm + ".xlsx")).read_bytes())
            nums = {key(c): c.value for c in cells(w) if num(c.value)}
            if "Approval register" in w.sheetnames:
                raise ValueError("register collision")
            reg = w.create_sheet("Approval register")
            reg.append(["Controlled synthetic exception", "Approved (1=yes, 0=no)"])
            reg.append(["Only interruption in a consensus run", 0])
            for col in reg.columns:
                reg.column_dimensions[col[0].column_letter].width = 48
            regkey = key(reg.cell(reg.max_row, reg.max_column))
            files[prefix + arm] = patch(ad.pack(w), nums, blind=True)
        files[prefix + "K"] = files[prefix + "U"]
        files[prefix + "H"] = patch(files[prefix + "U"], {regkey: 1}, blind=True)
        assert judge.diff(read(files[prefix + "H"]), read(files[prefix + "U"])) == [
            regkey
        ]
        assert xml(files[prefix + "H"]) == xml(files[prefix + "U"])
        for arm in "CKUH":
            xml(files[prefix + arm])
        for arm in "HU":
            for j, (x, v) in enumerate(record["score"]["drivers"]):
                if prefix:
                    x = record["astar"]["inputs"][x]
                files[prefix + arm + str(j)] = judge.intervene(
                    files[prefix + arm], x, v
                )
    data, log = judge.batch(files)
    if log["exit"] or log["errors"]:
        raise ValueError("exception recalculation")
    checks = {}
    mp = record["astar"]["mapping"]
    k = record["meta"]["target"]
    for z in "HU":
        checks[z] = []
        for j in ["", "0", "1", "2", "3"]:
            l, r = data[z + j], data["A" + z + j]
            err = max(
                (
                    abs(l[x] - r[y])
                    if num(l.get(x)) and num(r.get(y))
                    else 0 if l.get(x) == r.get(y) else float("inf")
                )
                for x, y in mp.items()
            )
            if err > 1e-10:
                raise ValueError("exception mismatch")
            checks[z].append([l[k], r[mp[k]], err])
    out = source.parent / "H_exception"
    out.mkdir(exist_ok=True)
    for n in ["", "A"]:
        for arm in "CKUH":
            (out / (n + arm + ".xlsx")).write_bytes(files[n + arm])
    dump(
        out / "result.json",
        dict(
            meta=dict(record["meta"], tier="H_exception"),
            astar=record["astar"],
            score=dict(checks=checks),
            register=regkey,
            source="controlled_synthetic_augmentation",
            parent=sha(source / "result.json"),
        ),
    )


def export(root, out, augment=False):
    hashes = readjson(root / "hashes.json")
    roster = []
    blind = []
    funnel = []
    rejected = {}
    panels = []
    zero = []
    for fid, x in hashes.items():
        if x.get("duplicate"):
            funnel.append(
                dict(
                    family=fid,
                    tier="all",
                    total=0,
                    attempts=0,
                    accepted=0,
                    reasons="canonical duplicate",
                )
            )
            zero.append(fid)
            continue
        count = 0
        for tier in ["standard_tier", "easy_tier", "H_exception"]:
            folder = root / fid / tier
            if tier == "H_exception":
                if not augment:
                    continue
                src = folder.parent / "easy_tier"
                try:
                    if (
                        not (src.parent / "easy_tier.json").exists()
                        or not readjson(src.parent / "easy_tier.json")["selected"]
                    ):
                        raise ValueError("no eligible parent")
                    exception(src, readjson(src / "result.json"))
                except (ValueError, KeyError) as ex:
                    funnel.append(
                        dict(
                            family=fid,
                            tier=tier,
                            total=1,
                            attempts=1,
                            accepted=0,
                            reasons=str(ex),
                        )
                    )
                    continue
                q = dict(selected=[True], total=1, attempts=1, rejected={})
            else:
                q = readjson(root / fid / (tier + ".json"))
            if tier == "standard_tier":
                rejected[fid] = q["rejected"]
            funnel.append(
                dict(
                    family=fid,
                    tier=tier,
                    total=q["total"],
                    attempts=q["attempts"],
                    accepted=len(q["selected"]),
                    reasons=json.dumps(
                        collections.Counter(q["rejected"].values()), sort_keys=True
                    ),
                )
            )
            if not q["selected"]:
                continue
            count += 1
            item = readjson(folder / "result.json")
            for arm, rows in item["score"]["checks"].items():
                for i, (l, r, err) in enumerate(rows):
                    panels.append(
                        dict(
                            family=fid,
                            tier=tier,
                            state=arm,
                            scenario=i,
                            B=l,
                            Astar=r,
                            max_abs_error=err,
                        )
                    )
            for layout, prefix, meta in [("B", "", "meta"), ("Astar", "A", "astar")]:
                group = {
                    z: (folder / (prefix + z + ".xlsx")).read_bytes() for z in "CKUH"
                }
                prompt = CONSENSUS
                if tier == "standard_tier":
                    prompt = audit_rules(group, item["evidence"][layout]["policy"])
                if tier == "H_exception":
                    prompt += " Exception: the visible Approval register overrides this rule. Preserve the sole interruption if approved. Restore consensus if pending. Do not edit the register."
                k = item[meta]["target"]
                for arm, b in group.items():
                    msg = (
                        prompt
                        + DELIVERY
                        + {
                            "C": " Fill the missing formula at " + k + ".",
                            "K": " Inspect this location: " + k + ".",
                        }.get(arm, "")
                    )
                    ident = ad.digest((ad.digest(b) + msg).encode())[:24]
                    p = out / "anonymous_inputs" / ident
                    p.mkdir(parents=True, exist_ok=True)
                    (p / "input.xlsx").write_bytes(b)
                    (p / "prompt.txt").write_text(msg)
                    roster.append(
                        dict(
                            id=ident,
                            family=fid,
                            tier=tier,
                            layout=layout,
                            state=arm,
                            input_sha256=ad.digest(b),
                            prompt_sha256=sha(p / "prompt.txt"),
                            result_sha256=sha(folder / "result.json"),
                            kind=item["meta"]["kind"],
                        )
                    )
                    blind.append(
                        dict(
                            audit_id=ident,
                            workbook=str((p / "input.xlsx").relative_to(out)),
                            prompt=str((p / "prompt.txt").relative_to(out)),
                            status="pending",
                        )
                    )
        if not count:
            zero.append(fid)
    assert len({x["id"] for x in roster}) == len(roster)
    dump(out / "standard_tier_rejected.json", rejected)
    dump(out / "frozen_manifest.json", dict(inputs=hashes, items=roster))
    digest = sha(out / "frozen_manifest.json")
    (out / "roster.sha256").write_text(digest + "  frozen_manifest.json\n")
    table(
        out / "anonymous_blind_audit.csv",
        sorted(blind, key=lambda x: x["audit_id"]),
        [
            "audit_id",
            "workbook",
            "prompt",
            "status",
            "decision",
            "location",
            "formula",
            "reason",
            "reviewer",
        ],
    )
    table(
        out / "funnel.csv",
        funnel,
        ["family", "tier", "total", "attempts", "accepted", "reasons"],
    )
    table(
        out / "scenarios.csv",
        panels,
        ["family", "tier", "state", "scenario", "B", "Astar", "max_abs_error"],
    )
    summary = dict(
        families=len(hashes),
        duplicates=sum(bool(v.get("duplicate")) for v in hashes.values()),
        zero_output=zero,
        coverage={
            t: sorted({x["family"] for x in roster if x["tier"] == t})
            for t in ["easy_tier", "standard_tier", "H_exception"]
        },
        standard_classes=sorted(
            {x["kind"] for x in roster if x["tier"] == "standard_tier"}
        ),
        roster_sha256=digest,
        assets=len(roster),
        max_abs_error=max((x["max_abs_error"] for x in panels), default=None),
        model_calls=0,
        cold_or_holdout_workbooks_parsed=0 if root.name == "dev4" else None,
        sealed_hash_only_count=222 if root.name == "dev4" else None,
        standard_pure_automatic=0,
        standard_public_policy=sum(row["tier"] == "standard_tier" for row in roster)
        // 8,
        panels=len(panels),
        credential_scans=0,
        standard_gate="V3.2 numerical and structural checks plus public policy uniqueness, not legacy consensus joint",
    )
    dump(
        out
        / (
            "dev4_mainline_dryrun_summary.json"
            if root.name == "dev4"
            else "summary.json"
        ),
        summary,
    )
    return summary


def main():
    if not __debug__:
        raise RuntimeError("enable assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--manifest", type=Path, help="approved JSON object keyed by family ID"
    )
    parser.add_argument("--exception", action="store_true")
    args = parser.parse_args()
    dev = args.manifest is None
    manifest = readjson(
        TRACK / "canonical_dev4_manifest.json" if dev else args.manifest
    )
    if not dev:
        for fid, x in manifest.items():
            if (
                x.get("approved") is not True
                or not isinstance(x["redactions"], dict)
                or not re.fullmatch("[a-f0-9]{64}", x["canonical_sha256"])
            ):
                raise ValueError("approval or lock missing")
    out = OUT if dev else OUT / ("pool_" + sha(args.manifest)[:16])
    out.mkdir(exist_ok=True)
    root = out / ("dev4" if dev else "pool")
    if dev:
        seal("run_before.json")
    try:
        print(judge.version(), flush=True)
        build(root, manifest, dev)
        result = export(root, out, args.exception)
        print(result, flush=True)
    finally:
        if dev:
            seal("after.json")
    if dev:
        after = readjson(OUT / "after.json")
        result["sealed_changed"] = sum(
            v != after[k] for k, v in readjson(OUT / "run_before.json").items()
        )
        assert result["sealed_changed"] == 0
        dump(OUT / "dev4_mainline_dryrun_summary.json", result)


if __name__ == "__main__":
    main()
