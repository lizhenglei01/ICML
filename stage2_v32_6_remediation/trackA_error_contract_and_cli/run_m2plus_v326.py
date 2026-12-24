"""M2+_v326 dev6. Approved JSON object keyed by opaque family ID."""

import sys, json, argparse, random, re, tempfile, time, platform, os
from unittest.mock import patch as replace_attr
from pathlib import Path

sys.dont_write_bytecode = True
if not __debug__:
    raise RuntimeError("Assertions required")
ROOT = Path(__file__).resolve().parent
D = ROOT.parents[1]
TRACK = D / "v32_1_remediation/trackC_registry_and_builder"
DEV = TRACK / "canonical_dev4_manifest.json"
sys.path[:0] = list(
    map(
        str,
        [
            D / "v32_wave1/taskB_builder_ablation",
            D / "v31_3_taskH_builder_ablation",
            TRACK,
        ],
    )
)
import judge_v326 as judge
import shared_control as sc
import desensitize_and_build_dev24 as san
import openpyxl, lxml
from private import dev3_preprocess

PARAM = dict(
    version="M2+_v326",
    seed=731,
    budget=8,
    quota=1,
    tier="easy_tier",
    steps=[-1, 1],
    lock=os.path.join(tempfile.gettempdir(), "icml_v32_lo.lock"),
    order="normalize,blind,drift,static,interior,rebuild,score,package",
    max_error=0,
)


def prompts(k):
    common = """Audit the internal consistency of multi-period series throughout this workbook. Check consecutive runs of at least three numbers or formulas across rows. Down columns, require identical row headings or all blank headings, comparing all nonblank text to the left in order. Look strictly between matching translated formulas on both sides, never beyond the ends. Flag an isolated wrong reference, frozen value, or truncated sum. Exclude cells belonging to another adjacent group of matching formulas and zeros whose expected direct source is marked with a single dot. There is at most one violation. Repair only that cell if found. Otherwise leave the workbook unchanged."""
    delivery = """
Preserve every other cell, format, comment and workbook structure. Save output.xlsx and decision.json with action (fill, repair, preserve or ambiguous), first_cell (sheet name followed by an exclamation mark and cell address, or null) and evidence (an array of strings).
"""
    common += delivery.rstrip()
    prompts = dict(
        C="Fill the missing live formula at " + k + "." + delivery,
        K=common + "\nInspect this location: " + k + ".",
        U=common,
        H=common,
    )
    return prompts


def dump(p, v):
    p.write_text(json.dumps(v, indent=2, ensure_ascii=False, allow_nan=False))


def sha(p):
    return sc.digest(p.read_bytes())


def versions():
    return dict(
        python=platform.python_version(),
        openpyxl=openpyxl.__version__,
        lxml=lxml.__version__,
        libreoffice=judge.version(),
    )


class Engine:
    def __init__(self, allowed=None, protected=(), *, is_astar: bool):
        self.is_astar = is_astar
        self.log = []
        self.allowed = allowed
        self.protected = set(protected)

    def run(self, bs):
        keys = list(map(sc.digest, bs))
        self.log.extend(keys)
        data, log = judge.batch(dict(zip(keys, bs)))
        if log["exit"] or set(data) != set(keys):
            raise ValueError("conversion")
        for key, b in zip(keys, bs):
            errors = log["errors"][key]
            if self.allowed is None:
                if self.is_astar or len(bs) != 1:
                    raise ValueError("missing baseline")
                self.allowed = errors.copy()
            judge.check_errors(
                errors, self.allowed, self.protected, is_astar=self.is_astar
            )
        return [data[k] for k in keys]


def normalize(fid, x, dev):
    if dev:
        src = san.SRC / (fid + ".xlsx")
        assert sha(Path(san.__file__)) == x["sanitizer_sha256"]
    else:
        if x.get("approved") is not True or not isinstance(x["redactions"], dict):
            raise ValueError("approval or redactions missing")
        src = Path(x["path"])
    raw = src.read_bytes()
    assert sc.digest(raw) == x["raw_sha256"]
    old, root = san.clean, san.SRC
    try:
        if dev and "extension_sha256" in x:
            assert sha(Path(dev3_preprocess.__file__)) == x["extension_sha256"]
            dev3_preprocess.extend(san)
        elif not dev:

            def clean(s):
                for a, v in sorted(x["redactions"].items(), key=lambda i: -len(i[0])):
                    s = re.sub(re.escape(a), lambda _: v, s, flags=re.I)
                return s

            san.clean = clean
        with tempfile.TemporaryDirectory() as tmp:
            san.SRC = Path(tmp)
            (san.SRC / "source.xlsx").write_bytes(raw)
            b = san.sanitize("source")
    finally:
        san.clean, san.SRC = old, root
    assert (
        sc.digest(b) == x["canonical_sanitized_sha256" if dev else "canonical_sha256"]
    )
    return b


def package(out, fid, p, m, score):
    assert score["target"] == m["target"]
    rows = []
    for layout, prefix, info in [("B", "", score), ("Astar", "A", score["astar"])]:
        k = info["target"]
        for state in "CKUH":
            b = (
                (p / "shared" if prefix else p) / (prefix + state + ".xlsx")
            ).read_bytes()
            if state == "U" and not prefix:
                assert sc.cell(sc.read(b), k).value == m["fault"]
            msg = prompts(k)[state]
            ident = sc.digest((sc.digest(b) + msg).encode())[:24]
            dest = out / "anonymous_inputs" / ident
            dest.mkdir(parents=True, exist_ok=True)
            (dest / "input.xlsx").write_bytes(b)
            (dest / "prompt.txt").write_text(msg)
            rows.append(
                dict(
                    id=ident,
                    family=fid,
                    tier=PARAM["tier"],
                    layout=layout,
                    state=state,
                    input_sha256=sc.digest(b),
                    prompt_sha256=sha(dest / "prompt.txt"),
                )
            )
    return rows


def build(out, fid, b, r, step):
    h = sc.patch(b, {}, True)
    eng = Engine(is_astar=False)
    (v,) = eng.run([b])
    assert v == eng.run([b])[0]
    (base,) = eng.run([h])
    drift = {k for k in base.keys() | v.keys() if base.get(k) != v.get(k)}
    g = sc.Graph(sc.read(b))
    pool = sc.static(g, base, drift, random.Random(PARAM["seed"]), r)
    r.update(baseline_error_cells=eng.allowed, nodes=len(g.nodes), bad=g.bad)
    pool = [m for m in pool if not set(m["closure"]).intersection(eng.allowed)]
    r["strict_count"] = len(pool)
    fallback = step == 2 and not pool
    r["terminal_fallback"] = fallback
    if fallback:
        from terminal_graph import Terminal

        g = Terminal(sc.read(b))
        audit = {}
        candidates = sc.static(g, base, drift, random.Random(PARAM["seed"]), audit)
        pool = [
            m
            for m in candidates
            if not m["downstream"] and not set(m["closure"]).intersection(eng.allowed)
        ]
        r["fallback_audit"] = audit
    r["H_alarms"] = len(judge.blind_hits(judge.load(h)))
    seq = pool[: PARAM["budget"]]
    r.update(
        drift=sorted(drift),
        eligible=len(pool),
        sequence=[m["target"] for m in seq],
        attempts=[],
        selected=None,
    )
    for m in seq:
        k = m["target"]
        a = dict(target=k, operator=m["operator"])
        r["attempts"].append(a)
        if k not in m["scope"][1:-1]:
            a["reject"] = "endpoint"
            continue
        w = judge.load(h)
        try:
            drivers = judge.drivers(w, judge.links(w)[0], k)
        except Exception:
            r["unsupported"] = "unsupported dependency"
            return []
        if len(drivers) != 4:
            a["reject"] = (
                "requires two numeric leaves excluding dates, percentages, identifiers and validated domains"
            )
            continue
        vs = judge.vals(w)
        a["domains"] = [
            dict(
                cell=x,
                value=vs[x].value,
                storage=type(vs[x].value).__name__,
                format=vs[x].number_format,
                probes=[v, v + 2],
            )
            for x, v in drivers[::2]
        ]
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            u = sc.patch(h, {k: m["fault"]})
            files = dict(H=h, U=u, K=u, C=sc.patch(h, {k: None}))
            for t, blob in files.items():
                (p / (t + ".xlsx")).write_bytes(blob)
            try:
                meta = sc.metadata(g, k, a["operator"], m["fault"])
            except (KeyError, ValueError, IndexError) as exc:
                a.update(reject="unsupported rebuild closure", detail=repr(exc))
                continue
            if set(meta["closure"]).intersection(eng.allowed):
                a["reject"] = "contaminated closure"
                continue
            try:
                protected = judge.protection(
                    files,
                    k,
                    drivers
                    + [(x, v) for probe in meta["probes"] for x, v in probe.items()],
                )
                protected.update(meta["closure"])
                judge.check_errors(eng.allowed, eng.allowed, protected, is_astar=False)
            except ValueError:
                a["reject"] = "unsupported dependency or protected error"
                continue
            rebuild = sc.rebuild

            def rebuild_astar(graph, metadata, refs, engine):
                star = Engine(eng.allowed, protected, is_astar=True)
                star.log = engine.log
                return rebuild(graph, metadata, refs, star)

            with replace_attr.object(
                sc, "Engine", lambda: Engine(eng.allowed, protected, is_astar=False)
            ), replace_attr.object(sc, "rebuild", rebuild_astar):
                shared = sc.control(
                    p,
                    dict(
                        method="M2+",
                        attempts=[a],
                        files={t: sc.digest(z) for t, z in files.items()},
                    ),
                )
            if shared["stage"] != "emitted":
                a["detail"] = shared.get("reject")
                a["reject"] = (
                    "shared rebuild: "
                    + shared["stage"]
                    + " "
                    + shared.get("reject", "").split("(")[0]
                )
                continue
            score = judge.score(p, eng.allowed, terminal=fallback)
            if not score["joint"] or any(
                z[2] != 0 for rows in score["checks"].values() for z in rows
            ):
                a["detail"] = score
                a["reject"] = "joint or exact parity failed"
                a["failed_checks"] = [
                    s
                    for s in ("stable", "valid", "unique", "matched", "witness")
                    if not score.get(s)
                ]
                continue
            r.update(
                selected=k,
                fault=m["fault"],
                B_U=score["U"],
                score=score,
                shared_probes=shared["probes"],
                unattempted=r["sequence"][len(r["attempts"]) :],
            )
            return package(out, fid, p, m, score)
    r["unsupported"] = "no passing interior candidate within budget"
    return []


V = D / "v32_4_unify_and_coldstart2"
A = V / "trackA_unified_m2plus"
B = V / "trackB_coldstart2_offline"
P = ROOT / "private_diag"


def load(p):
    return json.loads(p.read_bytes())


def inputs():
    dev = load(DEV)
    cold = load(B / "private_isolated_inputs/coldstart2_manifest.json")
    assert list(dev) == ["dev_01", "dev_02", "dev_03", "dev_04"] and list(cold) == [
        "C058",
        "C063",
    ]
    for fid, x in cold.items():
        x["path"] = B / "private_isolated_inputs" / (fid + ".xlsx")
    return dev | cold


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--step", type=int, choices=(1, 2), default=2)
    cli.add_argument("--family")
    cli.add_argument("--manifest", type=Path)
    args = cli.parse_args()
    external = args.manifest is not None
    manifest = load(args.manifest) if external else inputs()
    if (
        not isinstance(manifest, dict)
        or not manifest
        or (args.family and args.family not in manifest)
    ):
        cli.error("invalid manifest or family")
    out = P / (
        "external_" + sha(args.manifest) if external else "dev_step" + str(args.step)
    )
    out.mkdir(parents=True, exist_ok=True)
    deps = {
        n: sha(Path(sys.modules[n].__file__))
        for n in [
            "judge_v326",
            "shared_control",
            "run_builder_ablation",
            "locklo",
            "desensitize_and_build_dev24",
            "private.dev3_preprocess",
            *sc.CFG["modules"].keys(),
        ]
        if n in sys.modules
    }
    deps.update(
        {
            f.name: sha(f)
            for f in [Path(__file__), ROOT / "terminal_graph.py", ROOT / "offline.sh"]
        }
    )
    deps.update(sc.CFG["modules"])
    config = dict(
        parameters=dict(PARAM, step=args.step),
        versions=versions(),
        dependencies=deps,
        model_calls=0,
        manifest_hash=sha(args.manifest) if external else sha(DEV),
        input_pins={
            key: [
                v.get("raw_sha256"),
                v.get("canonical_sha256", v.get("canonical_sanitized_sha256")),
            ]
            for key, v in manifest.items()
            if isinstance(v, dict)
            and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", key)
            and all(
                re.fullmatch("[0-9a-f]{64}", str(h))
                for h in [
                    v.get("raw_sha256"),
                    v.get("canonical_sha256", v.get("canonical_sanitized_sha256")),
                ]
            )
        },
    )
    assert "7.3.7.2" in config["versions"]["libreoffice"]
    dump(out / "_config.json", config)
    for i, (fid, x) in enumerate(manifest.items()):
        if args.family and fid != args.family:
            continue
        valid = bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", fid))
        name = fid if valid else "_invalid_" + str(i)
        r = dict(items=[], status="failed", config_sha256=sha(out / "_config.json"))
        try:
            if not valid:
                raise ValueError("invalid family")
            if external:
                x = dict(x, path=args.manifest.resolve().parent / x["path"])
            b = normalize(fid, x, not external and fid.startswith("dev_"))
            r.update(raw_sha256=x["raw_sha256"], canonical_sha256=sc.digest(b))
            r["items"] = build(out, fid, b, r, args.step)
            r["status"] = "success" if r["items"] else "unsupported"
        except Exception as exc:
            r["failure"] = type(exc).__name__
        try:
            dump(out / (name + ".json"), r)
        except (TypeError, ValueError):
            r = dict(status="failed", items=[], failure="invalid diagnostic")
            dump(out / (name + ".json"), r)
        print(name, r["status"], flush=True)


if __name__ == "__main__":
    if not os.environ.get("V326_OFFLINE"):
        for i, arg in enumerate(sys.argv):
            if arg == "--manifest" and i + 1 < len(sys.argv):
                sys.argv[i + 1] = str(Path(sys.argv[i + 1]).resolve())
            elif arg.startswith("--manifest="):
                sys.argv[i] = "--manifest=" + str(Path(arg.split("=", 1)[1]).resolve())
        os.execvp(
            "bash",
            ["bash", str(ROOT / "offline.sh"), Path(__file__).name, *sys.argv[1:]],
        )
    main()
