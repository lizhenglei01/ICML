"""Build one deterministic substrate. This module contains no agent or scoring entry point."""

import argparse
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from research_archive import Archive, digest, read, git, verify_inventory
from .model import (
    RUN,
    BASE,
    SOURCE,
    SEED,
    LAYOUT,
    core_pair,
    dual,
    fixture,
    graph,
    fingerprint,
    save,
    require,
)
from .office import populate
from .audit import validate, verify_sources
from .render import render
from .forecast import risk, consequences

LABEL = "procurement_award_stage1"
DEFAULT = Path("../ICM2027/artifacts_research_archive").resolve()
FORECAST = "procurement_risk_forecast.json"
CHECK = "equivalence_and_render_check.json"


def build(out, archives):
    require(not out.exists(), "use a new output path")
    before = verify_sources(archives)
    p = archives / SOURCE / "unified_case/case/private"
    original = read(p / "graph.json")
    depth = read(p / "visibility.json")["minimum_depth"]
    require(depth == 18 and len(original["productions"]) == 20, "different qualification graph")
    d = fixture(original)
    plan = graph(original, d)
    plan["original_sha256"] = digest(p / "graph.json")
    plan["source_lock"] = BASE
    out.mkdir(parents=True)
    pre = out / "pre_registration"
    save(out / "graph.json", plan)
    save(out / "data.json", d)
    # No truth fields, counterfactual outcomes or model histories enter risk().
    exposure = risk(plan, d)
    pin = fingerprint(exposure)
    core = core_pair(original, d)
    truth = dual(d, core)
    save(out / "expected.json", truth)
    populate(out, d)
    check = validate(out, d, original, truth)
    with ThreadPoolExecutor(4) as pool:
        renders = pool.map(lambda arm: render(out, d, arm), LAYOUT)
        for group, result in zip(LAYOUT, renders):
            check["arms"][group]["isolated_render"] = result
    effect = consequences(d, core)
    require(pin == fingerprint(exposure), "changed risk ranking")
    forecast = dict(
        stage=1,
        blind_sessions=0,
        risk_lock=pin,
        graph_sha256=digest(out / "graph.json"),
        error_risk_prediction=exposure,
        error_consequence_prediction=effect,
    )
    save(pre / FORECAST, forecast)
    after = verify_sources(archives)
    require(before == after, "baseline changed")
    check.update(
        baselines_before_and_after=after,
        original_unchanged=True,
        source_lock=BASE,
        graph_sha256=digest(out / "graph.json"),
        expected_file_sha256=digest(out / "expected.json"),
        official_facts=len(effect["joint"]["formal_ids"]),
        source_rows={k: len(v) for k, v in d["src"].items()},
        observed_office_engine=shutil.which("libreoffice"),
        model_calls=0,
        blind_sessions=0,
        verification_scope="四组逐份公开读回，原资格图完整中间状态和新增逐户字段双算，全部正式件子集双算。无被测模型得分。",
        gate_results=dict(
            core=True,
            identical_truth=True,
            native_structure=True,
            registered_leaks_absent=True,
            readable_records=True,
            cross_supplier_cascade=True,
            locked_hotel=True,
        ),
    )
    save(pre / CHECK, check)
    for src in Path(__file__).parent.iterdir():
        if src.suffix in (".py", ".mjs"):
            (out / "source").mkdir(exist_ok=True)
            shutil.copyfile(src, out / "source" / src.name)
    print("Verified", out, check["gate_results"], effect["joint"]["count"], pin)


def seal(out, archives):
    require(not (archives / RUN).exists(), "refuse to overwrite sealed run")
    check = read(out / "pre_registration" / CHECK)
    risk_file = read(out / "pre_registration" / FORECAST)
    require(git("rev-parse", "HEAD") == BASE, "seal from baseline only")
    require(
        all(check["gate_results"].values())
        and check["baselines_before_and_after"] == verify_sources(archives),
        "seal gate",
    )
    for file in (out / "source").iterdir():
        require(digest(file) == digest(Path(__file__).parent / file.name), "source changed since build")
    for arm in LAYOUT:
        for filename, pin in check["arms"][arm]["public_sha256"].items():
            require(digest(out / arm / filename) == pin, "asset changed since build")
    require(
        check["graph_sha256"] == digest(out / "graph.json") == risk_file["graph_sha256"]
        and check["expected_file_sha256"] == digest(out / "expected.json"),
        "binding",
    )
    require(fingerprint(risk_file["error_risk_prediction"]) == risk_file["risk_lock"], "risk changed")
    a = Archive(LABEL, RUN, private_root=archives)
    a.tree(out, ".", "procurement_stage1")
    for name in [CHECK, FORECAST]:
        a.add(out / "pre_registration" / name, "post/" + name, "desktop_analysis")
    a.seal(
        "采购资格与授标结算的规则和核准位置对照",
        "independent_procurement",
        dict(
            source_commit=BASE,
            source_experiment=SOURCE,
            stage=1,
            seed=SEED,
            hotel_frozen=True,
            blind_sessions=0,
            arms=list(LAYOUT),
            frozen_graph_sha256=check["graph_sha256"],
            risk_lock=risk_file["risk_lock"],
            formal_records=check["official_facts"],
            joint_checks=risk_file["error_consequence_prediction"]["joint"]["count"],
            verification=check["gate_results"],
        ),
    )
    pin = read(a.public / "manifest.json")["private_archive"]["inventory_sha256"]
    verify_inventory(a.private, pin)
    print("SEALED", a.private, len(a.files), pin)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["build", "seal"])
    parser.add_argument("--out", type=Path, default=Path("artifacts") / RUN)
    parser.add_argument("--archive-root", type=Path, default=DEFAULT)
    args = parser.parse_args()
    {"build": build, "seal": seal}[args.action](args.out.resolve(), args.archive_root.resolve())
