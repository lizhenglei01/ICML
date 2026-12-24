"""Count each distinct evidenced slot once per family, even for partial groups."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from itertools import product
import re

KEYS = set(product(("B", "Astar"), "CKUH"))


def count_slots(items, joint_gate, delivery_root):
    """joint_gate maps family to the verified all_gates boolean of this run."""
    root = Path(delivery_root).resolve()
    groups = defaultdict(list)
    valid = defaultdict(set)
    submitted = defaultdict(set)
    for row in items:
        family = row.get("family")
        if not isinstance(family, str) or not family.strip():
            continue
        key = row.get("layout"), row.get("state")
        groups[family].append(key)
        ident = row.get("id")
        if (joint_gate.get(family) is not True or key not in KEYS
                or not isinstance(ident, str) or not re.fullmatch(r'[\w.-]+', ident)
                or ident in ('.', '..')):
            continue
        for name, field in [('input.xlsx', 'input_sha256'), ('prompt.txt', 'prompt_sha256')]:
            path = root / ident / name
            if path.resolve() != path or not path.is_file() or not path.stat().st_size:
                break
            if sha256(path.read_bytes()).hexdigest() != row.get(field):
                break
        else:
            valid[family].add(key)
            submitted[family].add(ident)
    return dict(raw_inputs=len(items),
                complete_sets=sum(len(rows) == len(submitted[f]) == 8 and valid[f] == KEYS
                                  for f, rows in groups.items()),
                valid_slots=sum(map(len, valid.values())))
