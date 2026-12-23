import evaluate_ablation_v32 as j
import json, time

root = j.ROOT


def scoreall():
    folders = list(j.plans()) + list((root / "private").glob("fixed_extra*"))
    memo = {}
    for folder in folders:
        files = sorted(folder.rglob("*.xlsx"))
        key = tuple((x.name, j.sha(x.read_bytes())) for x in files)
        dest = root / "scores_v32" / (folder.name + ".json")
        dest.parent.mkdir(exist_ok=True)
        if key not in memo:
            if dest.exists():
                r = json.loads(dest.read_text())
            else:
                r = j.score(folder, True)
            memo[key] = r
        r = memo[key]
        if "FileNotFound" in r.get("error", "") or (
            folder.name == "fixed_extra" and not files
        ):
            continue
        j.save(dest, r)
        print(folder.name, r["valid"], r["matched"], r.get("error"), flush=True)


if __name__ == "__main__":
    scoreall()
