from pathlib import Path
import json, hashlib, collections

BASE = (
    Path(__file__).resolve().parents[2]
    / "artifacts_research_archive/phase3_mechanism_local"
)
ROOT = BASE / "audit44_semi"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def save(p, x):
    with p.open("x") as fh:
        json.dump(x, fh, ensure_ascii=False, indent=2)


def audit():
    out = {}
    for d in (
        "pilot_v31_luna18",
        "pilot_v31_model2_18",
        "pilot_v32_loc_decomp",
        "pilot_v32_loc_decomp_fill7",
    ):
        directory = BASE / d
        stats = collections.Counter()
        for p in (directory / "attempts").glob("*/attempt_1/logs/run.json"):
            x = json.loads(p.read_text())
            work = p.parents[1] / "work"
            stats["records"] += 1
            stats["config_hash_present"] += len(x.get("config_sha256", "")) == 64
            stats["fixture_flag"] += x.get("config_sha256") == "fake"
            stats["isolation_claim"] += "not mounted" in x.get("isolation", "")
            stats["mount_record"] += any(
                k in x for k in ["mountinfo", "mounts", "bwrap_argv"]
            )
            stats["terminal_completed"] += x.get("terminal_event") == "turn.completed"
            files = {str(f.relative_to(work)) for f in work.rglob("*") if f.is_file()}
            stats["work_expected_only"] += files.issubset(
                {"TASK.md", "input/model.xlsx", "output/model.xlsx"}
            )
            stats["input_match"] += sha(work / "input/model.xlsx") == x[
                "public_input_sha256"
            ].get("model.xlsx")
            stats["task_match"] += sha(work / "TASK.md") == x["task_sha256"]
        out[d] = dict(
            stats=stats,
            sources={
                n: sha(directory / n)
                for n in ["adapter.py", "runner.py", "safe_dispatch.py"]
            },
        )
    save(ROOT / "history.json", out)


if __name__ == "__main__":
    audit()
