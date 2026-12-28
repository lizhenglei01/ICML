# Static review snapshot. Paths, extensions, namespaces and environment references may be placeholders.
from screen_mega_mit import *


def history():
    xs = list(sources())
    keys = {
        k: x["id"]
        for x, p in xs
        for k in (x["id"], x["sha256"], x["sha256"][:12], p.name)
    }
    roots = [p for p in S.glob("v3[3-9]*") if p.is_dir()] + list(S.glob("v40*"))
    cmd = [
        "rg",
        "--no-ignore",
        "-i",
        "-F",
        "-l",
        "-g",
        "*.{csv,json,jsonl,tsv,ndjson}",
        "-g",
        "!p7*/**",
        "-g",
        "!**/p7*/**",
    ]
    for k in keys:
        cmd += ["-e", k]
    hits = defaultdict(list)
    for fn in subprocess.check_output(cmd + roots).decode().splitlines():
        p = Path(fn)
        b = p.read_bytes().lower()
        for i in set(i for k, i in keys.items() if k.lower().encode() in b):
            hits[i].append(str(p.relative_to(S)))
    return hits


from collections import defaultdict
