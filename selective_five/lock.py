"""Only read archives anchored to the historical Git tree."""

from pathlib import Path
from research_archive import git, read, write, digest, verify_inventory
import json

BASE = "fb3667ee707da5b2d45af39e9fbb340006f3fd54"
LABEL = "selective_five"
RUN = LABEL + "_20261217"
ROOT = Path("artifacts") / RUN
PRIVATE = Path("../ICM2027/artifacts_research_archive").resolve()
SEED = 12172026


def check(ok, info):
    if not ok:
        raise ValueError(info)


def locks():
    names = "p0_4a_effort p0_4b_trajectory p0_4c_precheck p0_4c_ab_cd automatic_business_unified automatic_business_difficulty_study chart_applicability_controlled_conflict_blind office_selective_blind office_followup_missing_blind office_followup_revised_blind office_followup_inventory_blind office_partial_cascade office_memory_repeats hotel_recovery_dual".split()
    anchors = dict.fromkeys(names, BASE)
    anchors.update(
        procurement_award_stage1="698be38",
        procurement_award_stage2="3289e62",
        procurement_indirect_pair="fb3667e",
    )
    out = {}
    for name, rev in anchors.items():
        m = json.loads(git("show", rev + ":experiments/" + name + "/manifest.json"))
        pin = m["private_archive"]["inventory_sha256"]
        d = PRIVATE / m["run_id"]
        verify_inventory(d, pin)
        out[name] = dict(
            run_id=d.name,
            anchor=git("rev-parse", rev),
            sha256=pin,
            count=len(read(d / "inventory.json")),
        )
    return out


if __name__ == "__main__":
    a = locks()
    write(ROOT / "before.json", a)
    print({k: v["count"] for k, v in a.items()})
