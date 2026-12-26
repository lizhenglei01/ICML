"""Offline verification of the V3.8 internal review snapshot."""
import csv
import json
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import Counter
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOCK = "e339af9fd77ed8aee5e54b5d29f2c2aae116a730036de09f62becf6ca6a2a1bd"
REPRO = "676072f2ec06d3c1bd3329c37c6b6bb82e8e57d2db50a2c0694d2d8555a25dfc"


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def inventory():
    files = {}
    forbidden = re.compile(
        r"/(?:home|media|mnt|Users)/|organizer[_]sealed|s[k]-|api[_ -]?key|"
        r"bear[e]r\s+\S+|AIza[\w-]{30,}|gh[pousr]_\w{20,}|-----BEGIN .*PRIV[A]TE KEY"
        r"|[.](?:xlsx?|zip|pyc)\b|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", re.I)
    for p in ROOT.rglob("*"):
        name = p.relative_to(ROOT).as_posix()
        assert not p.is_symlink() and not forbidden.search(name), name
        if p.is_dir():
            continue
        assert p.is_file() and p.suffix in {".py", ".md", ".json", ".csv", ".tex", ".svg"}, name
        data = p.read_bytes()
        assert not forbidden.search(data.decode("utf-8")), name
        if name != "MANIFEST_SHA256.json":
            files[name] = dict(bytes=len(data), sha256=sha256(data).hexdigest())
    assert files == read("MANIFEST_SHA256.json"), "inventory mismatch"
    return files


def check_records():
    g = read("global_audit/v38_global_audit_summary.json")
    assert g["discrepancies"] == g["privacy_hits"] == 0
    assert g["ready_for_v38_push"] is True
    gov = read("repro_kit/governance.json")
    human = read("constructor_and_human_status/human_audit_status.json")
    for obj in (g, gov, human):
        assert obj["approved"] is False and obj["model_calls"] == 0
        assert obj["public_release"] == obj["external_model_input"] == "hold"
        assert obj["v38_c26_pending"] == obj["v38_uh26_pending"] == "0/52"
    assert g["human_audit_status"] == gov["human_audit_status"] == "pending 0/104"
    for p in ROOT.glob("*/*.json"):
        obj = read(p)
        for key in gov.keys() & obj.keys():
            if key == "model_calls" and p.parent.name == "live_ledgers":
                continue  # Historical provider usage
            assert obj[key] == gov[key], (p.name, key)
    plan = read("p0a_freeze/v38_primary_analysis_plan.json")
    assert plan == read("repro_kit/v38_primary_analysis_plan.json")
    analysis = read("confirmatory_analysis/v38_confirmatory_summary.json")
    assert plan.pop("protocol_sha256") == g["protocol_sha256"] == analysis["protocol_sha256"] == LOCK
    assert sha256(json.dumps(plan, sort_keys=True, separators=(",", ":")).encode()).hexdigest() == LOCK
    for p in (ROOT / "p0a_freeze").glob("*.csv"):
        assert sha256(p.read_bytes()).hexdigest() == plan["files"][p.name]
    freeze = read("p0a_freeze/v38_independence_audit.json")
    assert len(freeze["families"]) == 13 and not set(freeze["families"]).intersection(freeze["historical13"])
    assert analysis["locked"]["power"] == read("constructor_and_human_status/power_mde.json")
    ledger = g["live_budget_ledger"]
    assert (ledger["total"], ledger["locked"], ledger["planned"]) == ("591/593", 591, 593)
    with (ROOT / "grader_replay/v38_grader_replay_slots.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    counts = Counter(r["provider"] for r in rows)
    assert len(rows) == len({(r["provider"], r["suite"], r["slot_id"]) for r in rows}) == 591
    groups = read("grader_replay/v38_grader_replay_summary.json")["groups"]
    for system, n, planned in (("OpenAI", 232, 232), ("DeepSeek", 232, 232), ("Gemini", 127, 129)):
        provider = system.lower()
        summary = read(f"live_ledgers/{provider}_v38_summary.json")
        assert sum(s["locked"] for s in summary["suites"].values()) == counts[provider] == n
        assert ledger[system]["locked"] == groups["V3.8_" + system]["locks"] == n
        assert ledger[system]["planned"] == planned
        if system == "OpenAI":
            assert summary["model_identity"] == ledger[system]["model_identity"] == "unverified"
    for pool in read("repro_kit/historical_replay.json").values():
        assert pool[0] == 828
        assert pool[0] + len(rows) == groups["Historical_828 + V3.8_All_Locked"]["locks"] == 1419
    assert g["dual_clean_sha256"] == REPRO
    return g["exhibits"]


def exhibits(expected):
    base = ROOT / "tables_and_figs"
    actual = {p.name: sha256(p.read_bytes()).hexdigest() for p in base.iterdir() if p.suffix != ".json"}
    assert actual == expected == read(base / "EXHIBITS_SHA256.json")
    tables = list(base.glob("Table*.csv"))
    figures = list(base.glob("Fig*.svg"))
    assert len(tables) == 9 and len(figures) == 6 and len(actual) == 24
    for p in tables:
        assert p.with_suffix(".tex").name in actual
    for p in figures:
        svg = ET.parse(p).getroot()
        assert svg.tag == "{http://www.w3.org/2000/svg}svg"
        assert all(e.tag.split("}")[-1] not in {"image", "script", "foreignObject"} for e in svg.iter())


def reproduce():
    with tempfile.TemporaryDirectory() as tmp:
        kit = shutil.copytree(ROOT / "repro_kit", Path(tmp) / "kit")
        record = kit / "dual_clean_repro_audit.json"
        record.unlink()
        subprocess.run([sys.executable, "-B", "-I", str(kit / "run_v38_dual_clean_repro.py")],
                       cwd=tmp, check=True)
        result = read(record)
        assert result == read("repro_kit/dual_clean_repro_audit.json") and result["identical"] is True
        for label in ("clean_dir_A", "clean_dir_B"):
            assert result[label] == dict(exit_code=0, sha256=REPRO)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without optimization")
    files = inventory()
    exhibits(check_records())
    reproduce()
    print("PASS V3.8", len(files), "manifest entries, 591/593 locked, 1419 replay, dual SHA256", REPRO)
