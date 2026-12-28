from block_generator import ROOT, source, patch, calc, diff
from dial_grader import compare, recalculate, grade
from pathlib import Path
import json


def grade_frozen(family, arm, output_path):
    if not family.isalnum() and not family.replace("_", "").isalnum():
        raise ValueError(family)
    meta = json.loads((ROOT / "private" / family / "key.json").read_text())
    return grade(
        source(family).read_bytes(),
        Path(output_path).read_bytes(),
        [tuple(k) for k in meta["targets"][arm]],
        {tuple(k): v for k, v in meta["drivers"]},
    )
