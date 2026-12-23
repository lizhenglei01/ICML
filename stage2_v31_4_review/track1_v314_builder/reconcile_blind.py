"""Join sealed public findings to the six answer keys after scanning."""

from pathlib import Path
import hashlib, json


def reconcile():
    raw = Path("blind_audit_raw.json").read_bytes()
    remaining = json.loads(raw)
    rows = []
    for path in sorted(Path("frozen_dev24/private").glob("*/*/key.json")):
        key = json.loads(path.read_bytes())
        for arm in "HU":
            f = key["files"][arm]
            folder = Path(f["folder"]).name
            obs = remaining.pop(folder)
            assert (
                obs["sha256"] == f["input_hash"]
                and obs["prompt_sha256"] == f["prompt_hash"]
            )
            expected = [] if arm == "H" else [key["target"]]
            rows.append(
                dict(
                    family=key["family"],
                    source=key["source"],
                    arm=arm,
                    folder=folder,
                    expected=expected,
                    found=obs["suspects"],
                    match=obs["suspects"] == expected,
                )
            )
    assert not remaining and len(rows) == 12
    return dict(
        raw_sha256=hashlib.sha256(raw).hexdigest(),
        rows=rows,
        matched={arm: sum(r["match"] for r in rows if r["arm"] == arm) for arm in "HU"},
    )


if __name__ == "__main__":
    print(json.dumps(reconcile(), indent=2))
