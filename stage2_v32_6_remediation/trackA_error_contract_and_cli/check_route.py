"""Offline compatibility check for canonical and seed-731 B/U hashes."""

import argparse, csv, json
from pathlib import Path


def check(review, manifest):
    path = review / "stage2_v32_1_review/trackC_registry_and_builder/ablation_fixed.csv"
    with path.open() as f:
        ref = [r for r in csv.DictReader(f) if r["method"] == "M2+"]
    out = {}
    for fid in sorted({r["book"] for r in ref}):
        rows = [r for r in ref if r["book"] == fid]
        (u,) = [
            z["input_sha256"]
            for z in manifest["items"]
            if (z["family"], z["layout"], z["state"]) == (fid, "B", "U")
        ]
        matches = sorted(int(r["seed"]) for r in rows if r["U"] == u)
        out[fid] = dict(
            canonical_match=all(
                r["canonical_sha256"] == manifest["inputs"][fid]["canonical_sha256"]
                for r in rows
            ),
            B_U_731_match=731 in matches,
            matched_seeds=matches,
        )
    return dict(
        families=out,
        output_parity=len(out) == 4
        and all(r["canonical_match"] and r["B_U_731_match"] for r in out.values()),
        scope="canonical input and B-U digest parity only, not selection trace, content equivalence or approval",
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("review", type=Path)
    cli.add_argument("--manifest", type=Path, required=True)
    a = cli.parse_args()
    print(json.dumps(check(a.review, json.loads(a.manifest.read_bytes()))))
