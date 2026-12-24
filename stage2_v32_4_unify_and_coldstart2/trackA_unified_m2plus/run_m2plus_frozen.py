"""V3.2.4 M2+ only. Approved JSON object keyed by opaque family ID."""

import sys, json, argparse, random, re, tempfile, time, platform, os, subprocess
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
import evaluate_ablation_v32 as judge
import shared_control as sc
import desensitize_and_build_dev24 as san
import openpyxl, lxml
from private import dev3_preprocess

PARAM = dict(
    version="3.2.4",
    seed=731,
    budget=8,
    quota=1,
    tier="easy_tier",
    steps=[-1, 1],
    lock="/tmp/icml_v32_lo.lock",
    order="normalize,blind,drift,static,interior,rebuild,score,package",
    max_error=0,
)
PROMPT = """Audit all consecutive series of three or more numeric or formula cells across rows or down columns (vertical runs need identical left text labels). Only inspect interior interruptions bracketed by formulas translating to the same expression from both sides. Exclude cells matching an immediate neighbour and zero placeholders for links to a dot. Restore the translated live formula at the sole violation, if any. Preserve everything else. Save output.xlsx and decision.json with action (fill, repair or preserve), first_cell (sheet!address, null if clean) and evidence (list of strings)."""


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


def dependencies():
    paths = {
        Path(m.__file__).resolve()
        for m in list(sys.modules.values())
        if getattr(m, "__file__", None)
        and Path(m.__file__).resolve().is_relative_to(D)
        and Path(m.__file__).is_file()
        and Path(m.__file__).name != "test_trackA_unified_m2plus.py"
    }
    paths.update([DEV, D / "v31_3_taskH_builder_ablation/ablation_frozen_config.json"])
    return {str(p.relative_to(D)): sha(p) for p in sorted(paths)}


class Engine:
    def __init__(self):
        self.log = []

    def run(self, bs):
        self.log.extend(map(sc.digest, bs))
        data, log = judge.batch({sc.digest(b): b for b in bs})
        if log["exit"] or log["errors"]:
            raise ValueError("recalculation failed")
        return [data[sc.digest(b)] for b in bs]


sc.Engine = Engine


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
            msg = PROMPT + {
                "C": " Fill the missing formula at " + k + ".",
                "K": " Inspect this location: " + k + ".",
            }.get(state, "")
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


def build(out, fid, b, r):
    h = sc.patch(b, {}, True)
    eng = Engine()
    (v,) = eng.run([b])
    assert v == eng.run([b])[0]
    (base,) = eng.run([h])
    drift = {k for k in base.keys() | v.keys() if base.get(k) != v.get(k)}
    g = sc.Graph(sc.read(b))
    pool = sc.static(g, base, drift, random.Random(PARAM["seed"]), r)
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
        drivers = judge.drivers(w, judge.links(w)[0], k)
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
            shared = sc.control(
                p,
                dict(
                    method="M2+",
                    attempts=[a],
                    files={t: sc.digest(z) for t, z in files.items()},
                ),
            )
            if shared["stage"] != "emitted":
                a["reject"] = (
                    "shared rebuild: "
                    + shared["stage"]
                    + " "
                    + shared.get("reject", "").split("(")[0]
                )
                continue
            score = judge.score(p)
            if not score["joint"] or any(
                z[2] != 0 for rows in score["checks"].values() for z in rows
            ):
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


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--manifest", type=Path, default=DEV)
    path = cli.parse_args().manifest
    dev = path.resolve() == DEV
    out = ROOT if dev else ROOT / ("pool_" + sha(path)[:16])
    out.mkdir(exist_ok=True)
    tempfile.tempdir = str(out)
    os.environ["TMPDIR"] = str(out)
    manifest = json.loads(path.read_text())
    versions_now = versions()
    release = ROOT / "frozen_m2plus_release.json"
    if release.exists():
        lock = json.loads(release.read_text())
        assert (
            lock["dependencies"] == dependencies()
            and lock["versions"] == versions_now
            and lock["parameters"] == PARAM
        )
    result = dict(inputs={}, items=[])
    traces = dict(parameters=PARAM, versions=versions_now, families={})
    for fid, x in manifest.items():
        assert re.fullmatch("[a-zA-Z0-9_-]+", fid)
        start = time.monotonic()
        b = normalize(fid, x, dev)
        result["inputs"][fid] = dict(
            raw_sha256=x["raw_sha256"], canonical_sha256=sc.digest(b)
        )
        r = traces["families"][fid] = dict(
            version=PARAM["version"], canonical_sha256=sc.digest(b)
        )
        result["items"].extend(build(out, fid, b, r))
        r["seconds"] = time.monotonic() - start
        dump(out / "selection_trace.json", traces)
        print(fid, r["selected"], r["seconds"], flush=True)
    dump(out / "frozen_manifest.json", result)


if __name__ == "__main__":
    main()
