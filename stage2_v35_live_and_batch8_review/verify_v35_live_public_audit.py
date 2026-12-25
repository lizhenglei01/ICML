"""Offline audit of published scores and metadata. Uses only the standard library."""

from collections import Counter, defaultdict
from pathlib import Path
from itertools import product
from math import comb
from hashlib import sha256
import csv, json, re

ROOT = Path(__file__).resolve().parent
MANIFEST = "MANIFEST_SHA256.json"
SCRIPT = Path(__file__).name


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf8"))


def rows(name):
    with (ROOT / name).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def check_files():
    manifest = read(MANIFEST)
    paths = list(ROOT.rglob("*"))
    assert not any(p.is_symlink() for p in paths)
    files = {p.relative_to(ROOT).as_posix(): p for p in paths if p.is_file()}
    assert set(files) == set(manifest) | {MANIFEST}
    assert {p.name for p in paths if p.is_dir()} == {
        "T8A",
        "T8B",
        "GPT_Addendum",
        "LineC_Batch8",
        "D2_Batch7",
    }
    # Pin the reviewed file names and payload independently of the mutable manifest.
    payload = {n: digest(p) for n, p in files.items() if n not in (SCRIPT, MANIFEST)}
    assert sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest() == "3703bb63e66ab9090bcaeb342f8bb68bfd14acd84ff7a540cef8ac649867e79a"
    forbidden = re.compile(
        r"(?i)/(?:home|media|mnt|tmp|users|root)/|https?[:]|github[.]com|[\w.+-]+@[\w.-]+|[.](?:xls[x]?|zip|pyc)\b|(?:private(?:_raw)?|organizer[_]only)/|answer[_]key|__pycache[_]_|\bout_\w+|(?:gh[pousr]_|sk-)[\w-]{12,}|(?:token|password|api[_-]?key|secret|bearer)\s*[:= ]\s*\S+|[\"'](?:owner|author|creator|repo|url)[\"']\s*:"
    )
    for n, p in files.items():
        assert not forbidden.search(n + "\n" + p.read_text(encoding="utf8")), n
        if n != MANIFEST:
            assert manifest[n] == dict(bytes=p.stat().st_size, sha256=digest(p)), n


def check_a():
    data = rows("T8A/tier2_openai_152slot_4state_merged.csv")
    assert len(data) == len({r["id"] for r in data}) == 152
    ck = rows("T8A/tier2_openai_ck76_results.csv")
    assert len(ck) == 76 and {r["id"]: r for r in ck} == {
        r["id"]: r for r in data if r["origin"] == "T8A"
    }
    groups = defaultdict(dict)
    for r in data:
        assert r["actual_model_status"] == "unverified" and r["New_K4"] in (
            "True",
            "False",
        )
        groups[r["task"], r["layout"]][r["arm"]] = r["New_K4"] == "True"
    assert len(groups) == 38 and all(set(g) == set("CKUH") for g in groups.values())
    assert [sum(g[k] for g in groups.values()) for k in "CKUH"] == [31, 34, 29, 36]
    assert sum(g["U"] and g["H"] for g in groups.values()) == 27
    c = [r for r in data if r["arm"] == "C"]
    mapping = {
        p["C"]: p["C_group"]
        for p in read("GPT_Addendum/t8a_152slot_sensitivity.json")["pairs"]
    }
    unique = defaultdict(list)
    for r in c:
        unique[mapping[r["id"]]].append(r["New_K4"] == "True")
    assert len(unique) == 36 and sum(sum(v) / len(v) for v in unique.values()) == 29
    clear = [r for r in c if r["ambiguous_C"] == "False"]
    count = Counter(r["task"] for r in clear)
    paired = [r for r in clear if count[r["task"]] == 2]
    for subset, n, k in [(clear, 31, 28), (paired, 26, 24)]:
        assert len(subset) == n and sum(r["New_K4"] == "True" for r in subset) == k


def compare(pairs, expected, mcnemar, flip):
    table = Counter(pairs.values())
    assert [table[i] for i in [(1, 1), (1, 0), (0, 1), (0, 0)]] == expected
    a, b = expected[1:3]
    assert (
        2 * sum(comb(a + b, i) for i in range(min(a, b) + 1)) / 2 ** (a + b) == mcnemar
    )
    # Equal group sizes allow sums in place of means.
    delta = Counter()
    for key, (s, t) in pairs.items():
        delta[key[0]] += t - s
    assert len(delta) == 8
    observed = abs(sum(delta.values()))
    assert (
        sum(
            abs(sum(v * w for v, w in zip(delta.values(), signs))) >= observed
            for signs in product((-1, 1), repeat=8)
        )
        / 256
        == flip
    )


def check_b():
    data = rows("T8B/tier1_openai_keep64_results.csv")
    index = {(r["family"], r["layout"], r["arm"], r["protocol"]): r for r in data}
    assert len(index) == len(data) == 64 and all(
        r["actual_model"] == "unverified" for r in data
    )
    assert Counter(r["arm"] for r in data if r["auto"] == "True") == {"H": 8, "U": 1}
    psr, empty = {}, {}
    for f in {r["family"] for r in data}:
        for layout in ("B", "A*"):
            protocols = ("Strict", "Auto-KEEP")
            psr[f, layout] = [
                all(index[f, layout, a, p]["strict_main"] == "True" for a in "UH")
                for p in protocols
            ]
            for a in "UH":
                pair = [index[f, layout, a, p] for p in protocols]
                empty[f, layout, a] = [
                    r["exit_code"] == "0"
                    and not r["action"]
                    and r["raw_file"] == "False"
                    for r in pair
                ]
    compare({k: tuple(v) for k, v in psr.items()}, [1, 7, 3, 5], 0.34375, 0.359375)
    compare(
        {k: tuple(v) for k, v in empty.items()}, [2, 0, 10, 20], 0.001953125, 0.015625
    )


def check_batches():
    d = read("D2_Batch7/frozen_batch7_36slot_manifest.json")
    assert d["approved"] is False and len({r["id"] for r in d["slots"]}) == 36
    xml = read("GPT_Addendum/b7_018_xml_gate_evidence.json")
    assert xml["family"] == "B7_018" and not xml["strict"]
    for name, diff in [("B", 18), ("Astar", 20)]:
        (change,) = xml["layouts"][name]["changes"]
        size = change["file_size"]
        assert size["U"] - size["H"] == size["U_minus_H"] == diff
    base = "LineC_Batch8/"
    funnel = read(base + "batch8_funnel_sanitized.json")
    items = funnel["rows"]
    assert (
        len(items) == 60
        and Counter(x["status"] for x in items.values()) == funnel["counts"]
    )
    net = sorted(
        k
        for k, x in items.items()
        if x.get("strict")
        and all(all(v) for v in x["checks"].values())
        and max(x["max_similarity"].values()) < 0.70
    )
    assert net == funnel["net"]["union70"] == ["B8_003", "B8_007"]
    assert funnel["prior_families"] + len(net) == funnel["cumulative"] == 13
    data = rows(base + "selection_bias_features_526_sanitized.csv")
    counts = {
        "GitHub": [27, 190],
        "Enron": [10, 46],
        "EUSES": [19, 234],
        "All": [56, 470],
    }
    assert len(data) == 526
    assert {
        r["family"]: int(r["built"]) for r in data if r["family"].startswith("B8_")
    } == {k: int(x["success"]) for k, x in items.items()}
    for source, target in counts.items():
        sample = [r for r in data if source == "All" or r["source"] == source]
        assert [sum(r["built"] == v for r in sample) for v in "10"] == target
    tests = read(base + "selection_bias_analysis_526_sanitized.json")["tests"]
    assert len(tests) == 36 and all(t["n"] == counts[t["source"]] for t in tests)
    assert len(read(base + "b0_b6_sanitized.json")["rows"]) == 220


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    check_files()
    check_a()
    check_b()
    check_batches()
    print("PASS V3.5 live and Batch-8 | model_calls=0")
