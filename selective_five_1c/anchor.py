"""All previous artifacts are read-only inputs. No launch or solver dispatch here."""

from pathlib import Path
from datetime import datetime, timezone
import json
from research_archive import git, digest, read, write, verify_inventory
from selective_five_1b.config import (
    STORE as FROZEN,
    PRIVATE,
    check,
    history,
    THEMES,
    TRIALS,
    VERSIONS,
)

BASE = "8ebfe2a4dfe211f5de5418bced34366ac67becfb"
PARENT = "08a2b317c3fa02d25aafa0cf0f42063359ee4861"
LABEL = "selective_five_1c"
RUN = LABEL + "_20261217"
ROOT = Path("artifacts") / RUN
STORE = PRIVATE / RUN
SRC = Path(LABEL)
PUBLIC = Path("experiments") / LABEL
REVIEW = PRIVATE / "selective_five_1b_review_20261217"


def stamp():
    return datetime.now(timezone.utc).isoformat()


def verify():
    prior = history()
    inputs = {}
    for k, c in [("selective_five_1b", BASE), ("selective_five_1b_review", PARENT)]:
        m = json.loads(git("show", c + ":experiments/" + k + "/manifest.json"))
        pin = m["private_archive"]["inventory_sha256"]
        verify_inventory(PRIVATE / m["run_id"], pin)
        inputs[k] = dict(
            anchor=c, inventory_sha256=pin, files=m["private_archive"]["files"]
        )
    p = read(FROZEN / "protocol.json")
    check(prior == p["registration"]["history"], "17 histories")
    check(
        all(digest(Path(k)) == h for k, h in p["source_sha256"].items()),
        "frozen source",
    )
    tasks = {}
    for batch in p["planned_only"]:
        for r in batch:
            name = r["private_key"]
            f = FROZEN / "cases" / name
            public = {item.name: digest(item) for item in (f / "public").iterdir()}
            check(public == r["public_sha256"] and name not in tasks, name)
            tasks[name] = dict(
                public=public,
                expected=digest(f / "private/expected.json"),
                graph=digest(f / "private/graph.json"),
            )
    check(len(tasks) == 40, "coverage")
    return dict(
        prior=prior,
        inputs=inputs,
        tasks=tasks,
        protocol_sha256=digest(FROZEN / "protocol.json"),
    )


if __name__ == "__main__":
    check(not (ROOT / "before.json").exists() and not STORE.exists(), "no overwrite")
    write(ROOT / "before.json", verify())
