"""Offline review of sealed public exports only."""
import csv
import hashlib
import json
import random
import re
import sys
from pathlib import Path

if not __debug__:
    raise RuntimeError("Enable assertions")
sys.dont_write_bytecode = True
root = Path(__file__).resolve().parent
one = root / "track1_c061_live24"
live = one / "live_c061_24slots"
two = root / "track2_asset_expansion"
three = root / "track3_enron18_m2plus_cli"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def scan():
    manifest = root / "MANIFEST_SHA256.json"
    sensitive = re.compile(
        r"/(?:home|media|mnt|Users|root|Volumes)/|[A-Z]:[\\/]Users[\\/]|"
        r"[\w.+-]+@[\w.-]+\.[a-z]{2,}|-----BEGIN [A-Z ]*PRIVATE KEY|"
        r"(?:sk-|gh[pousr]_|github_pat_|AKIA|AIza)[\w-]{16,}|bearer\s+[\w.-]{12,}|"
        r"""(?:api[_-]?key|password|secret|access_token)["']?\s*[:=]\s*["']?[\w./+-]{12,}""",
        re.I)
    actual = {}
    for p in root.rglob("*"):
        assert not p.is_symlink(), p
        if p.is_dir():
            continue
        name = p.relative_to(root).as_posix()
        assert p.suffix in {".py", ".md", ".txt", ".csv", ".json", ".jsonl"}, name
        assert "private" not in p.parts and p.name not in {
            "prompt.txt", "c061_live_approval_manifest.json"}, name
        data = p.read_bytes()
        text = data.decode("utf8")
        assert not sensitive.search(name + "\n" + text) and "\0" not in text, name
        if p.suffix == ".py":
            compile(data, name, "exec")
        if p != manifest:
            actual[name] = digest(data)
    assert actual == read(manifest)
    print("SHA256, privacy scan and compilation passed", len(actual))


def track1():
    sys.path.insert(0, str(one))
    import main24n
    roster = read(live / "roster.json")["roster"]
    rows = main24n.read(live / "deidentified_24n_slots.jsonl")
    records = main24n.read(live / "live_records.jsonl")
    telemetry = {p.stem: read(p) for p in (live / "telemetry").glob("*.json")}
    assert len(telemetry) == len(records) == len(rows) == 24
    assert telemetry == {r["slot_id"]: r for r in records}
    lock = read(live / "report_lock.json")
    assert lock["archive"] == read(live / "first_run.json")["first_digest"]
    for folder, group in [(one, "code"), (live, "reports")]:
        for name, sha in lock[group].items():
            assert Path(name).name == name and digest((folder / name).read_bytes()) == sha
    scores = ["strict_primary_pass", "roundtrip_sensitivity_pass", "k4_pass", "k6_pass"]
    stats = read(live / "stats.json")
    assert stats["shuffle_invariant"] and set(stats["results"]) == set(scores)
    expected = {"gemini": (8, 8, 2, 2), "openai": (7, 8, 1, 2), "deepseek": (2, 2, 0, 0)}
    grid = {}
    for r in rows:
        t = telemetry[r["slot"]]
        assert t["family"] == r["family"] == "C061"
        key = r["system"], r["source"], r["arm"]
        assert key == (t["system"], t["layout"], t["state"])
        assert r["delivery_status"] == t["error_type"]
        assert r["adjudication"] == dict(none="scored", missing_submission="no_delivery",
                                         infra_error="infra")[t["error_type"]]
        assert all(r[s] is r[scores[0]] for s in scores)
        grid[key] = None if r["adjudication"] == "infra" else r[scores[0]]
    assert len(grid) == 24
    for system, target in expected.items():
        values = [v for k, v in grid.items() if k[0] == system and v is not None]
        pairs = [[grid[system, layout, arm] for arm in "UH"] for layout in ("B", "Astar")]
        valid = [all(pair) for pair in pairs if None not in pair]
        assert (sum(values), len(values), sum(valid), len(valid)) == target
    with (live / "main24n_summary.csv").open() as f:
        table = list(csv.DictReader(f))
    assert len(table) == 12 and {(x["system"], x["score"]) for x in table} == {
        (s, m) for s in expected for m in scores}
    for x in table:
        assert tuple(int(x[k]) for k in ("passed_sum", "passed_evaluable", "PSR_sum",
                                         "PSR_evaluable")) == expected[x["system"]]
    for seed in range(20):
        random.Random(seed).shuffle(rows)
        for score in scores:
            assert main24n.summary(roster, rows, score) == stats["results"][score]
    print("C061 pass/evaluable and PSR, 4 scores x 20 shuffles", expected)


# SHA-256 of casefolded owners from the 70-row, 60-family historical inventory.
HISTORY = set("""
05593bbcb736651d603e13357f1b1374aa13d8ef9527f80cef694c8045fa2c6e
0936ce26c89e51b1a5ae783eee956e92f319e5c081fb0a266b753872a09174af
093fd05fa5e489b4df4a1e7442396249489cd5ea30799b728b239e455dcdb6f3
12296f1ffaa6b6f31ec7c2b1d575e2ba17acf17dadf61a9f7972a29b0a69df9d
16b5fceaa895e361ace6afbe6bd035625d87ec7d9017027989fd2fafe105a6dd
190905528385852244781a3726924e248c7f23cb04d0f26a94beddc5514f3a23
205ce3795f28c63d727de4c4b1c183d93209fefad3787c776870a8dcf4e0868d
2cb285e2c20809cb4c8d8117e720ac3ab0788e9b2b276a8ec37ade42fa9b88b8
2f1b1b2ce62cafa59bcc8d421ee75f60424cdbaa3320f7e9318c2862b35f0f9b
2f7f27d3cc83f35a625052485f8acf39db99c1ac0d16b4ef6fbbdd070a24f9e3
3481febea2b2434cc73204c7d6ccccc2ccfd5749fb5a98832de5bd8c2e4fd809
394de7f97a563d481d9b9dd0350adc17540e26b185b159ad5ada6e6cefc58f3a
3e97dc5a7be6e8398f65d588e769931b01a8df3017f24661e93aa4dfcf42448d
3f6cdf2fd6359798e172b3f41352e2b4759016bc2740566e991655c0eddba9f8
418b3a963f55df698814d44e186eee296145163e8850752345cd79836ef4d2b6
41dd8e42cd926ce3435727736d338d16f1a73ebac71d5aae61ae17e2edc0b2f0
422075ad5b0b61e84f89d1d68e00721691e63fcb9c5da9681a11bed501513007
4427d3a7abe4e5b3c1e28afd1d0e42bf0c2d3b914d3a8646376cfbd95890f4b5
491f3ea7b6756772d8ac2d9d36df581c7bf01ad39d3353b9fbab316a74af006e
4f6d07ef0a4cc4a544d2eb30dd16253e66c4592680b8a4584089fe5b682e39e0
500405280fd4ecf3e46bfafc2f8b5fd88baaf5ce6f60e076fb5fbfe8747f3266
5538b7908ffd93fb4457a45c60dfdcb4f91c7432c4ecdb737cfb8d06fde583cd
55b327f40e236886e1478fe75291b7f0fb75f7599812d3ee4b0a0e3c30dc127f
575a9553c62d4a751f2782c62c83f2babbee9d1ce34b262f685670a87f3578cd
58129e91d68b7fdbd079081cd08e451ac76a32b9702421c25b538d93a4d04ade
5b08a29af432c3bb9ab90f1ac6200022f286fb8c7648e8c3f7e6fe856167c714
605d3f992856ef5d2b2ddfc76c0fafc9226ea2993a2a202ab089a3fe58223024
63a6d2522e76a7884271429f4ed9d3e9f463985fb79cf2308cd3a6531751a0de
66d7acdfc71c6770387b1a53036fcf76a9cc643ef53e1f6e60bcdc9745c30e0f
73252137ed89b2b8f2f686a195774039713cb5071834d37d950015170d944cd1
77332e603622a6d955de3cb54794613f22f6a2125556b96824905dc6a4df1d58
77dc1e4dca336f7d087233f1c714c29fac52408fdbb1581e989e28b95d586ce4
79625a65160c53c392a0eb06fe197af09245e7417c90601c3f2c5494d0b2be0c
8274204e61f897b6e8fe14a50cf6b6c6283796c4c7dbef52dddeb63f8ce94990
8632359d5e04f26b09c2741c92bbe069d1a697823c1b1bd8cf319e8651f2589c
8c2751334aa967511f5e0ab2a7ae269aff9faac8c1272abd0b20bc12b0516674
8e3fb9e32fbbcdb2c94f79b76e750a55c58bdd44ea2f5d88571025dc5e921923
8f2ec613c241dbdead7411794ed7164e88f67d594b81693610d0c77bdc664895
9099323d297f54d7d53625e0d4e50d1d7f33c0c1b3a1ee88d260d5f386044867
931e307c60d8c2017461a9ca280dd77b72e861062476c334feb4edc05abda299
95409448e5be36e0338fad4970d659ee5a7d280b133367de2214387945798f95
98ca100d47417a0d8eb25ceadc72ef2927fe44aec0a0882a6e2001a3f58066dc
a0783f30810ee5875462a69ee25dc44732a62b8d5a36f318b827c3744f24986c
a0867d7df033bb2d3db2bc0ffb42b779113a3afe4f5108130fbb108f41bd3e5e
aa9b48a8a65adb741919d7bc9b66b0bc207e4bafedfa0253d2d1bd53b2fcf801
ace18830d474ff18e1f9a917110437b72632b14b87b3a6f3feb4bc6a8ce3f0d2
b36a5f0750b317067bd90143209bb0b2e82fbb4f44edf557a310c12a5bc0d00f
b45751c0b771ea4f7ddf2dca89b6f472266d4766d6be21cccc5ca7a186021efa
bc967778c39431d693cfe02b475943b675e379f6797eb7a00a1d9123741e58d4
be8354b99c99eae4138a9d02b88cb336f58cdff488f02fe82d3f5cb2ef846ac6
bf5160072b51c24192ce218ad948785808719abd22b544740f9abbae4200ee23
cc363a8c786110769d4956c443d84ec879643d83dbf681c26c686033140943d1
ce9c48b4818fcee2c1ea5dd149dad392b12e87421ede7a9309d6923e4f703b0d
cf9911205e6b605e8acfdf46153b344c76ebfc50720a6d051c71aafd4c5149d6
cff4453135958b83ecb00f7f0396fc32878f051f85e0eef3af5540b3c3cf9ec7
d38fec0c61d57766b71bdaae9ef8e8ddbf5fba01a290bccc8f19d63fb6420d40
d4da01828230ffe8400ed747414f9f0be8b624bf5f2f5083006db595bc766676
db55d2670321c34022f772ae5df4c83bc0321ce822c47faf6a9a3b1cfd836639
df7761884fcb2b85d507bf7becb3a279d04775fbf54f1581058c09081e4b5ce7
dfa5ccdad24b4e5f7e88648abe448b732d31d0a402127120533386d3dd22418c
e9459f5ba62914e571c4f1709bbc1fc4b8ab982e428eeadb74f5ff07e7463eba
eb7d21c46227ba8ce12cad962e4978f4729ad48aba56e29294108c9227a5a734
f2cab8eac122c503a710c8793918dcaa4c1e33b4ab22952fe583600a4daa72f4
fb14fd6695cd4ea68e36a7b84d539b7eb47f5645865ff7b8c6781ce04e177423
fc579d1922e63f48acbed7b8ee6dbd4bcbaf136a6df89d0e182197f453ffd427
""".split())


def track2():
    sys.path.insert(0, str(two))
    from classify_assets_v329 import route_candidates
    base = dict(license_spdx="MIT", license_verified=True, third_party_data_risk="none",
                workbook_rights_clear=True, is_duplicate_family=False)
    routed = route_candidates([dict(base, size_bytes=n) for n in (58000, 120000)])
    for group, size in [("compact", 58000), ("large", 120000)]:
        assert routed["eligible_" + group] == [dict(base, size_bytes=size, size_stratum=group)]
    registry = two / "new_candidates_registry.json"
    rows = read(registry)
    owners = {digest(x["repo"].casefold().split("/")[0].encode()) for x in rows}
    assert len(rows) == len(owners) == len({x["git_blob_sha1"] for x in rows}) == 21
    assert HISTORY and not owners.intersection(HISTORY)
    assert len(route_candidates(rows)["needs_rights_review"]) == 21
    frozen = read(two / "new_candidates_frozen_order.json")
    assert frozen["registry_sha256"] == digest(registry.read_bytes())
    assert frozen["policy_sha256"] == digest((two / "policy.txt").read_bytes())
    assert [x["repo"] for x in frozen["order"]] == sorted(
        [x["repo"] for x in rows], key=str.casefold)
    print("58/120 KB both eligible, 21 unique owners and blobs, zero historical owner overlap")


def track3():
    portable = three / "m2plus_portable"
    assert len(list(portable.glob("*"))) == 20
    for path in portable.glob("*.py"):
        assert not re.search(r"sys\.path\.(insert|append)|\.parents\[", path.read_text())
    log = (three / "smoke_results.txt").read_text()
    runs = [json.loads(line) for line in log.splitlines() if line.startswith("{")]
    assert [r["mode"] for r in runs] == ["v326", "v328_prep"]
    assert runs[0]["ids"] == runs[1]["ids"] and len(set(runs[0]["ids"])) == 8
    assert all(r["totals"] == dict(raw_inputs=8, complete_sets=1, valid_slots=8) for r in runs)
    assert log.count("EN01 failed\nEN02 success") == 2
    assert "Exit 0" in log and "10 scenarios with max_error=0, H alarms=0 and U hits=1" in log
    print("Portable CLI, both recorded smoke tests 8/1/8")


if __name__ == "__main__":
    scan()
    track1()
    track2()
    track3()
