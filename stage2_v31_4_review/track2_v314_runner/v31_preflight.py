import argparse, os, tempfile, html
from engine import Path, json, re, zipfile, read, pack, digest, cells, num

ROOT = Path(__file__).resolve().parent
OLD = ROOT.parent / "v30_taskB_unknown_builder"
PROFILES = "gold noop wrong_const extra_wrong_ref collateral_damage bad_json".split()


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def dump(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=p.parent, delete=False) as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, allow_nan=False)
    os.replace(f.name, p)


def load(p):
    return json.loads(p.read_bytes())


def sha(p):
    return digest(p.read_bytes())


K = 4


def validate_evidence(m):
    probes, truth = m.get("probes"), m.get("reference")
    require(
        isinstance(probes, list)
        and len(probes) == K
        and isinstance(truth, list)
        and len(truth) == K + 1,
        "expected 4 probes and 5 references",
    )
    k = m["target"]
    fields = {k, *m["downstream"]}
    seen = set()
    for q in probes:
        require(isinstance(q, dict) and len(q) == 1, "malformed probe")
        x, v = next(iter(q.items()))
        require(
            isinstance(x, str)
            and re.fullmatch(r".+![A-Z]{1,3}[1-9]\d*", x)
            and x not in fields
            and num(v)
            and (x, v) not in seen,
            "invalid or duplicate probe",
        )
        seen.add((x, v))
    # Different interventions may legitimately have identical output vectors.
    for row in truth:
        require(
            isinstance(row, dict)
            and set(row) == fields
            and num(row[k])
            and all(
                num(row[t])
                or isinstance(row[t], str)
                and row[t].strip()
                and row[t].lower()
                not in {"nan", "inf", "-inf", "infinity", "-infinity"}
                for t in m["downstream"]
            ),
            "invalid reference",
        )
    # Reference interventions in this dynamic protocol must move the target.
    # Candidate-only Dual tests never enter this loop and may legitimately cancel.
    from engine import close

    require(
        all(not close(t[k], truth[0][k]) for t in truth[1:]),
        "inactive reference intervention",
    )
    return list(zip(probes, truth[1:], strict=True))


def pairs(fs):
    require(set(fs) == set("CKUH"), "incomplete quartet")
    require(fs["K"]["input_hash"] == fs["U"]["input_hash"], "K/U workbook mismatch")
    require(fs["U"]["prompt_hash"] == fs["H"]["prompt_hash"], "U/H prompt mismatch")
    require(
        len({f["input_hash"] for f in fs.values()}) == 3
        and fs["K"]["prompt_hash"] != fs["U"]["prompt_hash"],
        "invalid quartet",
    )


def anon(t):
    for x, y in [("Microsoft", "FirmOne"), ("MSFT", "FirmOne"), ("Dell", "FirmTwo")]:
        t = t.replace(x, y)
    return t


def fixture():
    # Only these three keys are read. Strip all prose, images and comment bodies in the mock derivative.
    base = ROOT / "mock_fixture"
    audit = []
    for name in ("dev_01/B", "dev_01/Astar", "dev_03/B"):
        m = load(OLD / "private" / name / "key.json")
        pairs(m["files"])
        n = json.loads(anon(json.dumps(m)))
        for arm, f in m["files"].items():
            src = OLD / f["folder"]
            p = src / "input.xlsx"
            q = src / "prompt.txt"
            require(
                sha(p) == f["input_hash"] and sha(q) == f["prompt_hash"], "source drift"
            )
            w = read(p.read_bytes())
            for s in w:
                s.title = anon(s.title)
                s._images = []
                for c in s._cells.values():
                    if c.data_type == "f":
                        c.value = anon(c.value)
                    elif (
                        isinstance(c.value, str)
                        and c.data_type == "s"
                        and not re.fullmatch(r"(?:FY)?\d{2,4}[AE]?", c.value)
                    ):
                        c.value = "Label" + digest(c.value.encode())[:10]
                    if c.comment:
                        c.comment.text = "Note"
            rel = "public/" + digest((name + arm).encode())[:18]
            dest = base / rel
            dest.mkdir(parents=True, exist_ok=True)
            b = pack(w)
            t = anon(q.read_bytes().decode()).encode()
            (dest / "input.xlsx").write_bytes(b)
            (dest / "prompt.txt").write_bytes(t)
            n["files"][arm] = dict(
                folder=rel, input_hash=digest(b), prompt_hash=digest(t)
            )
            audit.append(dict(group=name, arm=arm, original=f, derived=n["files"][arm]))
        pairs(n["files"])
        dump(base / "private" / name / "key.json", n)
    dump(base / "provenance.json", audit)
    return base


def scan(work, names=()):
    require(
        not work.is_symlink()
        and {p.name for p in work.iterdir()} == {"workbook.xlsx", "prompt.txt"}
        and all(
            p.is_file() and not p.is_symlink() and p.stat().st_nlink == 1
            for p in work.iterdir()
        ),
        "unexpected workdir entry",
    )

    def inspect(t):
        t = html.unescape(t)
        t = re.sub(
            r"(?i)Microsoft Excel Compatible / Openpyxl|schemas[.]microsoft[.]com|urn:schemas-microsoft-",
            "",
            t,
        )
        require(
            not re.search(
                r"(?i)gold|manifest|private|answer|healthy|buggy|microsoft(?![.\-:]| Excel Compatible| Yi Baiti)|dell|msft|cg[ _]?power|siemens|hitachi",
                t,
            )
            and not any(x.casefold() in t.casefold() for x in names),
            "forbidden public text",
        )

    inspect((work / "prompt.txt").read_bytes().decode())
    with zipfile.ZipFile(work / "workbook.xlsx") as z:
        inspect(z.comment.decode(errors="ignore"))
        require(
            sum(i.file_size for i in z.infolist()) <= 50000000
            and len(z.namelist()) == len(set(z.namelist())),
            "invalid package",
        )
        for i in z.infolist():
            inspect(i.filename)
            inspect(i.comment.decode(errors="ignore"))
            require(
                i.filename.endswith((".xml", ".rels", ".vml")), "opaque workbook part"
            )
            t = re.sub('typeface="Microsoft [^"]+"', "", z.read(i).decode())
            inspect(t)
            if ">" in t:
                inspect(
                    re.sub("<[^>]+>", " ", t)
                    .replace("Microsoft Excel Compatible", "Excel")
                    .replace("Microsoft Yi Baiti", "Font")
                )


def parser():
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("--run-id", required=True)
    p.add_argument("--provider", choices=["mock", "codex", "deepseek"], default="mock")
    p.add_argument("--model")
    p.add_argument("--confirm-live", action="store_true")
    p.add_argument("--workers", type=int, default=9)
    p.add_argument("--profile", choices=PROFILES, default="gold")
    p.add_argument("--force-rerun", action="store_true")
    p.add_argument("--dataset", type=Path)
    p.add_argument(
        "--pilot-roster-sha256",
        help="gate24 digest from a separately verified dev24 freeze",
    )
    p.add_argument("--company-names", type=Path)
    p.add_argument("--effort", default="medium")
    p.add_argument("--base-url", default="https://api.deepseek.com")
    p.add_argument("--timeout", type=int, default=900)
    return p


def rootof(a):
    require(re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}", a.run_id), "invalid run id")
    return ROOT / "runs" / a.run_id


def prepare(a):
    root = rootof(a)
    report = dict(passed=False)
    try:
        live = a.provider != "mock"
        require(
            not live or (a.confirm_live and a.model and a.model.strip()),
            "live requires --confirm-live and --model",
        )
        require(a.workers > 0 and a.timeout > 0, "invalid limits")
        require(not live or a.dataset, "explicit frozen dataset required")
        base = a.dataset.resolve() if a.dataset else ROOT / "mock_fixture"
        require(not live or base != (ROOT / "mock_fixture"), "mock only")
        if not a.dataset and not (base / "provenance.json").exists():
            fixture()
        names_file = a.company_names or base / "company_names.json"
        names = load(names_file) if names_file.exists() else []
        require(
            not live
            or (
                isinstance(names, list)
                and names
                and all(isinstance(x, str) and x for x in names)
            ),
            "live requires company_names.json",
        )
        rows = []
        keys = sorted((base / "private").glob("*/*/key.json"))
        require(keys, "empty dataset")
        if live:
            expected = {
                (f, s) for f in ("dev_01", "dev_02", "dev_04") for s in ("B", "Astar")
            }
            require(
                len(keys) == 6
                and {(p.parents[1].name, p.parent.name) for p in keys} == expected,
                "pilot expects three development families and both versions",
            )
            require(not a.force_rerun, "no forced resubmission in pilot")
            require(
                re.fullmatch("[0-9a-f]{64}", a.pilot_roster_sha256 or ""),
                "pilot roster digest required",
            )
        for kp in keys:
            m = load(kp)
            validate_evidence(m)
            fam = m["family"]
            s = m["source"]
            fs = m["files"]
            require(
                kp == base / "private" / fam / s / "key.json"
                and s in ("B", "Astar")
                and (kp.parents[1] / "B/key.json").is_file(),
                "invalid family",
            )
            actual = {}
            for arm, f in fs.items():
                src = (base / f["folder"]).resolve()
                require(src.is_relative_to(base / "public"), "invalid public path")
                actual[arm] = dict(
                    input_hash=sha(src / "input.xlsx"),
                    prompt_hash=sha(src / "prompt.txt"),
                )
            pairs(actual)
            if live:

                def prompt_bytes(arm):
                    return (base / fs[arm]["folder"] / "prompt.txt").read_bytes()

                suffix = ("\nInspect this location: " + m["target"] + ".").encode()
                require(prompt_bytes("K") == prompt_bytes("U") + suffix, "K cue drift")
            for arm, h in actual.items():
                f = fs[arm]
                require(all(f[k] == v for k, v in h.items()), "frozen hash mismatch")
                sid = digest(f"{fam}:{s}:{arm}".encode())[:20]
                sd = root / "slots" / sid
                w = sd / "workdir"
                src = base / f["folder"]
                rec = dict(
                    slot_id=sid,
                    family=fam,
                    source=s,
                    arm=arm,
                    key_path=str(kp),
                    key_hash=sha(kp),
                    astar_eligible=(kp.parents[1] / "Astar/key.json").is_file(),
                    provider=a.provider,
                    model=a.model if live else a.profile,
                    effort=a.effort,
                    **h,
                )
                if live and not (sd / "slot_record.json").exists():
                    require(
                        not (sd / "attempts").exists()
                        and not (sd / "first_submission").exists(),
                        "interrupted pilot slot requires adjudication",
                    )
                if (sd / "slot_record.json").exists():
                    prev = load(sd / "slot_record.json")
                    if live:
                        require(
                            prev.get("status") == "completed",
                            "interrupted pilot slot requires adjudication",
                        )
                    if prev["status"] == "completed":
                        archive = sd / "first_submission"
                        require(
                            archive.is_dir()
                            and {p.name: sha(p) for p in archive.iterdir()}
                            == prev["first_submission"],
                            "first submission drift",
                        )
                    require(
                        all(prev.get(k) == v for k, v in rec.items()),
                        "resume identity mismatch",
                    )
                w.mkdir(parents=True, exist_ok=True)
                for x, y, k in [
                    ("workbook.xlsx", "input.xlsx", "input_hash"),
                    ("prompt.txt", "prompt.txt", "prompt_hash"),
                ]:
                    if not (w / x).exists():
                        with (w / x).open("xb") as fp:
                            fp.write((src / y).read_bytes())
                    require(sha(w / x) == h[k], "staged input drift")
                scan(w, names)
                rows.append(rec)
        if live:
            fields = (
                "family",
                "source",
                "arm",
                "input_hash",
                "prompt_hash",
                "key_hash",
            )
            signatures = sorted([[r[k] for k in fields] for r in rows])
            roster_sha = digest(json.dumps(signatures, ensure_ascii=False).encode())
            report["roster_sha256"] = roster_sha
            require(
                len(rows) == 24 and roster_sha == a.pilot_roster_sha256,
                "wrong pilot roster",
            )
        roster = root / "roster.json"
        if roster.exists():
            require(load(roster) == rows, "roster drift")
        dump(roster, rows)
        report.update(passed=True, slots=len(rows))
        return root, rows
    except Exception as e:
        report["error"] = str(e) if type(e) == ValueError else type(e).__name__
        raise
    finally:
        dump(root / "preflight_report.json", report)


if __name__ == "__main__":
    a = parser().parse_args()
    try:
        prepare(a)
    except Exception:
        raise SystemExit("Preflight refused. See preflight_report.json") from None
