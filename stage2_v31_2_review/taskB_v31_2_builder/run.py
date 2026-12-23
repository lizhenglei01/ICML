from auto_discover import *

BASE = Path(__file__).resolve().parent

config = dict(local_development_authorized=True)
seed = 731


def save(p, x):
    (BASE / p).write_text(json.dumps(x, indent=2, default=str))


def signatures(products):
    return {
        src: {arm: [digest(b), digest(t)] for arm, (b, t) in states.items()}
        for src, (m, states) in products.items()
    }


if __name__ == "__main__":
    results = {}
    for p in sorted(Path(BASE, "private").glob("dev_*.xlsx")):
        r, products = discover_and_build(p, config, seed)
        results[p.stem] = r
        print(
            p,
            r.get("reject"),
            r.get("target"),
            r.get("astar"),
            r["seconds"],
            flush=True,
        )
        for src, (m, states) in products.items():
            root = p.parent / p.stem / src
            root.mkdir(parents=True, exist_ok=True)
            m.update(family=p.stem, source=src, files={})
            for arm, (b, t) in states.items():
                folder = (
                    Path(BASE, "public")
                    / digest(f"{seed}-{p.stem}-{src}-{arm}".encode())[:16]
                    if t
                    else root / "unmatched"
                )
                folder.mkdir(parents=True, exist_ok=True)
                (folder / "input.xlsx").write_bytes(b)
                (folder / "prompt.txt").write_bytes(t)
                m["files"][arm] = dict(
                    folder=str(folder.relative_to(BASE)),
                    input_hash=digest(b),
                    prompt_hash=digest(t),
                )
            save(root / "key.json", m)
        r["signatures"] = signatures(products)
        save("v31_funnel.json", results)
