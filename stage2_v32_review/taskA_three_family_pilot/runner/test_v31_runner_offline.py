import contextlib, io, sys, uuid, shutil
import deepseek_adapter as deep
from v31_runner import run
from v31_grade_and_stats import *


def args(name, *rest):
    return parser().parse_args(["--run-id", name, *rest])


def denial(a, why):
    try:
        prepare(a)
    except ValueError as e:
        assert why in str(e) and not load(rootof(a) / "preflight_report.json")["passed"]
        return str(e)
    raise AssertionError(why)


def negative():
    checks = {}
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        base = Path(tmp) / "fixture"
        shutil.copytree(ROOT / "mock_fixture", base)
        m = load(base / "private/dev_01/B/key.json")
        for name, arm, file, reason in [
            ("byte", "K", "input.xlsx", "K/U"),
            ("character", "H", "prompt.txt", "U/H"),
        ]:
            p = base / m["files"][arm]["folder"] / file
            b = p.read_bytes()
            p.write_bytes(b[:-1] + bytes([b[-1] ^ 1]))
            checks[name] = denial(args("deny_" + name, "--dataset", str(base)), reason)
            p.write_bytes(b)
        a = args("deny_leak")
        root, rows = prepare(a)
        p = root / "slots" / rows[0]["slot_id"] / "workdir/gold_manifest.json"
        p.touch()
        try:
            checks["leak"] = denial(a, "unexpected")
        finally:
            p.unlink()
    for provider in ["deepseek", "codex"]:
        for opts in [["--model", "offline"], ["--confirm-live"]]:
            name = "deny_" + provider + str(len(opts))
            # Gate only, never dispatch a provider.
            a = args(name, "--provider", provider, *opts)
            checks[name] = denial(a, "--confirm-live")
            proc = subprocess.run(
                [
                    sys.executable,
                    "v31_runner.py",
                    "--run-id",
                    name,
                    "--provider",
                    provider,
                    *opts,
                ],
                cwd=ROOT,
                capture_output=True,
            )
            assert proc.returncode and not (rootof(a) / "slots").exists()
    return checks


def transport():
    fake = uuid.uuid4().hex
    log = io.StringIO()
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp, contextlib.redirect_stdout(
        log
    ), contextlib.redirect_stderr(log):
        w = Path(tmp)
        (w / "prompt.txt").write_text("offline")
        shutil.copyfile(
            next((ROOT / "mock_fixture/public").glob("*/input.xlsx")),
            w / "workbook.xlsx",
        )
        for model in ("deepseek-chat", "deepseek-reasoner"):
            a = args(
                "offline", "--model", model, "--base-url", "https://offline.invalid/v1"
            )

            def send(url, h, b, t):
                assert (
                    url == "https://offline.invalid/v1/chat/completions"
                    and h["Authorization"] == "Bearer " + fake
                    and fake not in json.dumps(b)
                    and b["model"] == model
                    and b["tools"] == [deep.TOOL]
                )
                if len(b["messages"]) == 1:
                    code = 'import openpyxl,os; assert not os.getenv("DEEPSEEK_API_KEY"); print(len(openpyxl.load_workbook("workbook.xlsx").worksheets))'
                    fn = dict(name="python", arguments=json.dumps(dict(code=code)))
                    return dict(
                        choices=[
                            dict(
                                message=dict(
                                    role="assistant",
                                    content=None,
                                    tool_calls=[
                                        dict(id="a", type="function", function=fn)
                                    ],
                                )
                            )
                        ]
                    )
                assert (
                    b["messages"][-1]["tool_call_id"] == "a"
                    and b["messages"][-1]["content"].strip().isdigit()
                )
                return dict(
                    choices=[
                        dict(
                            message=dict(role="assistant", content="ok"),
                            finish_reason="stop",
                        )
                    ]
                )

            assert deep.execute(w, a, send, fake)["tool_calls"] == 1
            try:
                deep.execute(
                    w, a, lambda *x: (_ for _ in ()).throw(ValueError(fake)), fake
                )
            except RuntimeError as e:
                assert fake not in str(e)
            else:
                raise AssertionError()
        assert fake not in log.getvalue() and all(
            fake.encode() not in p.read_bytes() for p in w.iterdir()
        )
    return "passed"


def credentials():
    pat = re.compile(
        rb'(?i)sk-[\w-]{16,}|AKIA[A-Z0-9]{16}|Bearer\s+[\w.~-]{12,}|(?:api[_-]?key|access_token|password)["\x27 ]*[:=]\s*["\x27]?[\w.-]{8,}|-----BEGIN .*PRIVATE[ ]KEY-----'
    )
    hits = []
    n = 0
    scanned = {}
    for p in ROOT.rglob("*"):
        if not p.is_file():
            continue
        n += 1
        raw = p.read_bytes()
        fingerprint = digest(raw)
        if fingerprint not in scanned:
            match = bool(pat.search(raw))
            if zipfile.is_zipfile(io.BytesIO(raw)):
                with zipfile.ZipFile(io.BytesIO(raw)) as z:
                    match |= any(pat.search(z.read(i)) for i in z.infolist())
            scanned[fingerprint] = match
        if scanned[fingerprint]:
            hits.append(str(p.relative_to(ROOT)))
    dump(ROOT / "credential_scan.json", dict(files=n, hits=hits))
    assert not hits, hits
    return len(hits)


def test_boolean_numbers():
    for eq in (exact, close):
        for x in (True, False):
            assert not eq(x, int(x)) and not eq(float(x), x) and not eq(x, x)
        assert eq(1, 1.0) and eq("PASS", "PASS")


def test_author_tamper():
    from openpyxl import Workbook
    from openpyxl.comments import Comment

    w = Workbook()
    w.active["B2"].comment = Comment("unchanged", "original")
    stream = io.BytesIO()
    w.save(stream)
    a, b = (read(stream.getvalue()) for _ in range(2))
    b.active["B2"].comment.author = "edited"
    result = compare(a, b, ["Sheet!A1"])
    assert not result["preserved"] and result["author_changes"] == ["Sheet!B2"]


def test_probe_budget():
    from openpyxl import Workbook

    w = Workbook()
    w.active.append(["=B1+C1+(D1-5)", 2, 3, 5])
    m = dict(
        target="Sheet!A1",
        formula="=B1+C1",
        downstream=[],
        probes=[{"Sheet!B1": 1}, {"Sheet!B1": 3}, {"Sheet!C1": 2}, {"Sheet!C1": 4}],
        reference=[{"Sheet!A1": v} for v in (5, 4, 6, 4, 6)],
    )
    rp, dp = plan(m, w, w.active["A1"])
    assert len(rp) == len(dp) == K == 4
    assert dp[0] == ({"Sheet!D1": 6}, None) and dp[1:] == rp[:3]

    class Short:
        def run(self, jobs):
            assert len(jobs) == 5
            return [{"Sheet!A1": 5}]

    data = pack(w)
    try:
        probe_run(Short(), data, data, dp, m)
    except ValueError as exc:
        assert "incomplete numeric" in str(exc)
    else:
        raise AssertionError("truncated evidence accepted")


def test_all():
    if not __debug__:
        raise RuntimeError("Tests require assertions")
    test_boolean_numbers()
    test_author_tamper()
    test_probe_budget()
    assert (ROOT / "mock_fixture/provenance.json").exists()
    rep = dict(
        grading_version="v3.1.3",
        real_model_calls=0,
        regressions=dict(
            boolean_rejected=True,
            author_tamper_rejected=True,
            independent_budget=K,
            truncation_rejected=True,
        ),
        negative=negative(),
        transport=transport(),
        profiles={},
    )
    e = Engine()
    groups = {}
    prefix = "test_" + uuid.uuid4().hex[:8] + "_"
    rep["run_prefix"] = prefix
    for profile in PROFILES:
        a = args(prefix + profile, "--profile", profile)
        root = rootof(a)
        assert run(a) == dict(skipped=0, executed=12, errors=0)
        if profile == "gold":
            hashes = lambda: {
                str(p): sha(p) for p in root.glob("slots/*/first_submission/*")
            }
            before = hashes()
            rep["resume"] = run(a)
            assert (
                rep["resume"] == dict(skipped=12, executed=0, errors=0)
                and len(before) == 24
                and before == hashes()
            )
        rows = groups[profile] = evaluate(root, e)
        scores = rep["profiles"][profile] = {}
        for mode in MODES:
            scores[mode] = {t: sum(r["scores"][mode][t] for r in rows) for t in TIERS}
            for r in rows:
                assert (
                    r["r_probe_count"]
                    == (4 if r["live"] and r["business_preserved"] else 0)
                )
                static_ok = any(r["workbook_scores"][m][TIERS[1]] for m in MODES)
                assert r["dual_probe_count"] == (4 if static_ok else 0)
                if profile == "extra_wrong_ref" and r["arm"] != "H":
                    assert r["dual_evidence"][0]["candidate_only"]
                    assert r["dual_review"] and not r["dynamic"][mode]["dual"][0]
                v = list(r["scores"][mode].values())
                h = r["arm"] == "H"
                if profile == "gold":
                    assert all(v)
                if profile == "noop":
                    assert v == [h] * 4
                if profile == "wrong_const":
                    assert v == [True, h, h, h]
                if profile == "extra_wrong_ref":
                    assert v == [True, True, True, h]
                if profile == "collateral_damage":
                    assert not r["preserved"] and not any(v[1:])
                if profile == "bad_json":
                    assert not any(v) and r["decision"]["status"] == "invalid"
        print(profile, scores, flush=True)
    for mode in MODES:
        result = stats(
            [groups["gold"], groups["noop"]],
            ROOT if mode == MODES[1] else ROOT / mode,
            mode,
        )
        stats(
            [groups["gold"], groups["noop"]], ROOT / "dual" / mode, mode, tier=TIERS[3]
        )
        for model in result["by_model"].values():
            for q in model["secondary"].values():
                assert (
                    0 <= q["p"] <= 1
                    and -1
                    <= q["paired_bootstrap95"][0]
                    <= q["paired_bootstrap95"][1]
                    <= 1
                )
        assert len(result["families"]) == 2 and len(result["by_model"]) == 2
    rep.update(
        paired=True,
        lo_calls=len(e.log),
        lo_version=subprocess.check_output(
            ["flock","-x","/tmp/icml_v32_lo.lock","libreoffice","--version"], text=True
        ).strip(),
        credential_hits=None,
    )
    dump(ROOT / "v31_offline_selftest.json", rep)
    rep["credential_hits"] = credentials()
    dump(ROOT / "v31_offline_selftest.json", rep)


if __name__ == "__main__":
    test_all()
