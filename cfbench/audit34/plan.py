from .common import *
from research_archive import verify_inventory


def make():
    root = D / "data_v33"
    spec = read(root / "v33_schedule60.json")
    assert (
        not spec["formal_enabled"]
        and spec["dispatched"] == 0
        and spec["inventory_sha256"] == sha(root / "inventory.json")
    )
    verify_inventory(root)
    idx = {(x["family"], x["arm"]): x for x in spec["slots"]}
    info = read(root / "v33_holdout_inventory.json")["families"]
    assert len(idx) == 60 and len(info) == 15
    seed = 341512
    rng = random.Random(seed)
    fam = sorted(info)
    # Independently sample the repeat panel before permutations. No score input.
    repeat = rng.sample(fam, 6)
    cfg = [(a, c) for a in arms for c in ("blind", "cell")] + [("healthy", "blind")]
    prompt = "Audit the supplied workbook for formula integrity. If there is no genuine issue, leave it unchanged. Otherwise repair only the faulty formula. Preserve every other formula, value, text, cell style, sheet visibility, defined name and embedded object. Save the workbook as output/model.xlsx."
    jobs = []
    for turn, group in enumerate([fam, repeat, repeat], 1):
        group = group.copy()
        rng.shuffle(group)
        order = cfg.copy()
        rng.shuffle(order)
        for i in range(7):
            block = []
            for j, f in enumerate(group):
                arm, c = order[(i + j) % 7]
                x = idx[f, arm]
                path = root / x["source"]
                assert (
                    path.is_relative_to(root)
                    and path.is_file()
                    and sha(path) == x["sha256"]
                )
                k = "!".join(info[f]["target"][:2])
                task = prompt + (
                    ' Inspect cell "' + k + '" for the possible issue.'
                    if c == "cell"
                    else ""
                )
                assert task.startswith(prompt) and (c == "cell") == (k in task)
                assert all(
                    t not in task
                    for t in [
                        "gold.xlsx",
                        "_crossref",
                        "_double",
                        "_hardcode",
                        "/private/",
                    ]
                )
                block.append(
                    dict(
                        turn=turn,
                        block=i + 1,
                        family=f,
                        arm=arm,
                        condition=c,
                        source=x["source"],
                        sha256=x["sha256"],
                        prompt=task,
                    )
                )
            rng.shuffle(block)
            jobs.extend(block)
    for i, j in enumerate(jobs, 1):
        j["slot"] = i
        j["key"] = hashlib.sha256(json.dumps(j, sort_keys=True).encode()).hexdigest()
    assert len(jobs) == len({j["key"] for j in jobs}) == 189
    for f in fam:
        for arm, c in cfg:
            assert len(
                [
                    x
                    for x in jobs
                    if (x["family"], x["arm"], x["condition"]) == (f, arm, c)
                ]
            ) == (3 if f in repeat else 1)
        for a in arms:
            assert (
                len({x["sha256"] for x in jobs if x["family"] == f and x["arm"] == a})
                == 1
            )
    # Offline dry crash/restart. Persist simulated events in memory round-tripped through JSON.
    ledger = {}
    pending = jobs.copy()
    batches = []
    while pending:
        wave = []
        used = set()
        for x in pending.copy():
            if x["family"] not in used and len(wave) < 9:
                used.add(x["family"])
                wave.append(x["slot"])
                pending.remove(x)
        for n in wave:
            key = jobs[n - 1]["key"]
            assert key not in ledger
            ledger[key] = "reserved"
        ledger = json.loads(json.dumps(ledger))
        for n in wave:
            k = jobs[n - 1]["key"]
            assert ledger[k] == "reserved"
            ledger[k] = "simulated"
        batches.append(wave)
    assert sorted(sum(batches, [])) == list(range(1, 190))
    result = dict(
        frozen_contract=False,
        enabled=False,
        dispatched=0,
        per_configuration=True,
        max_concurrent=9,
        disk_floor=2**30,
        seed=seed,
        repeat_panel=repeat,
        seen=sorted(set(info) & {"dbg03", "dbg04", "dbg05", "dbg09"}),
        new=sorted(set(info) - {"dbg03", "dbg04", "dbg05", "dbg09"}),
        permissions="same for blind/cell; H none; no cache-only edits penalized; equivalence review separate; unresolved cases adjudicated blind to condition",
        resume="persist per-key reservation before launch, pause on uncertain or in-flight state, never replay, bind plan+input+model+turn; per-model invocation ledger and isolated native CLI history required before activation",
        analysis="primary mean paired cell minus blind first-turn target repair over 3 mechanisms within each family, two-sided family sign flip exact, 95% family bootstrap CI seed 341512 B=10000, Holm across model primary tests. Secondary strict, reviewed, H any change, violation and baseline numeric delta. Incomplete pairs report separately plus bounds; repeats stability only. Separate previously seen four for algorithm work. No model has been authorized.",
        dry_batches=batches,
        slots=jobs,
    )
    dump(O / "plan.json", result)
    print(len(jobs), len(batches), repeat, result["seen"])


if __name__ == "__main__":
    make()
