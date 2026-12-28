import hashlib, json, sys, csv, os, re, random, zipfile
from pathlib import Path

R = Path(__file__).resolve().parent


def read(n):
    return json.loads((R / n).read_bytes())


def sha(n):
    return hashlib.sha256((R / n).read_bytes()).hexdigest()


def privacy():
    pattern = rb"(?i)/[h]ome/|/[U]sers/|/[m]edia/|/[m]nt/|\bl[z]l\b|\barm[i]n\b|[\w.+-]+@[\w.-]+\.[a-z]{2,}|sk-[\w-]{16,}|Bearer\s+\w+|[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}"
    hits = []
    for p in R.rglob("*"):
        if p.suffix in (".jsonl", ".txt", ".json", ".csv", ".md"):
            if re.search(pattern, p.read_bytes()):
                hits.append(p.name)
        if p.suffix == ".workbook":
            with zipfile.ZipFile(p) as z:
                if any(
                    re.search(
                        pattern.rsplit(b"|", 1)[0], z.read(n).replace(b"..\x2fmedia/image1.png",b"").replace(b"/xl\x2fmedia/image1.png",b"")
                    )
                    for n in z.namelist()
                    if n.endswith((".xml", ".rels"))
                ):
                    hits.append(p.name)
    return hits


def main():
    assert __debug__
    sums = {
        n: h
        for h, n in [
            s.split("  ", 1) for s in (R / "SHA256SUMS").read_text().splitlines()
        ]
    }
    assert set(sums) == {
        str(p.relative_to(R))
        for p in R.rglob("*")
        if p.is_file() and p.name != "SHA256SUMS"
    }
    assert all(sha(n) == h for n, h in sums.items())
    a = read("preflight_audit.json")
    t = read("grader_selftest.json")
    m = read("run_manifest.json")
    r = read("live6_results.json")
    assert (
        a["passed"]
        and len(a["diffs"]) == 15
        and all(a["double_equal"])
        and a["OOXMLRecalcMode"] == 0
        and "7.3.7.2" in a["lo"]
    )
    assert (
        t["gold"]["strict_incl"]
        and t["equiv"]["net_dynamic"]
        and not t["hardcode"]["cash_probe"]
    )
    assert not any(
        t["arm_all_defects"][k] for k in ["net_dynamic", "cashflow", "balance"]
    ) and t["arm_latent_only"]["net_delta"] == [0, 0, 29.377, 183.759, 349.584]
    assert all(not t[k]["text_and_inputs_preserved"] for k in ("text", "constant"))
    assert (
        m["model"] == "gpt-6.3-astra"
        and m["reasoning_effort"] == "high"
        and m["max_workers"] == m["model_calls"] == 6
        and m["retries"] == m["gemini_calls"] == 0
    )
    assert m["model_identity"] == "unverified" and m["public_release"] == "hold"
    assert all(sha(n) == h for n, h in m["frozen"].items())
    order = [f"{g}_r{i}" for g in ("all_defects", "latent_only") for i in range(1, 4)]
    random.Random(m["seed"]).shuffle(order)
    assert (
        m["order"] == order
        and len(list((R / "restricted").glob("*.start.json")))
        == len(list((R / "submissions").glob("*.workbook")))
        == 6
    )
    start = []
    end = []
    work = set()
    assert a["input_sha256"]=="d162abf982f3411ebd5b4b69c9cbcc676c40236c59fb673e82b471e67c8d49ed"
    assert a["gold_sha256"]=="471e2082748712a331b0ecc6c12c3989cd86c5bb7124e22dccc80daa25f5886c"
    assert a["excluded_count"]==72 and all(a["double_equal_excl"]) and len(a["double_equal"])==14
    assert {x[0] for x in a["diffs"]}=={sh+"!"+c+row for sh,cs,row in [("LBO Analysis","EFGHI","48"),("Cash Flow Statement","DEFGH","39"),("Balance Sheet","JKLMN","46")] for c in cs}
    assert t["arm_latent_only"]["checks"]==["Yes"]*5 and all(t["arm_latent_only"][j] for j in ["cashflow","balance"])
    assert all(x!="Yes" for x in t["arm_all_defects"]["checks"])
    assert t["hardcode"]["static"][0] and t["equiv"]["strict_excl"]
    assert m["first_submission_locked"] and m["timeout_seconds"]==900
    with (R/"live6_results.csv").open() as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==6 and {v["slot"]:v for v in rows}=={k:{j:str(x) for j,x in v.items()} for k,v in r["slots"].items()}
    for arm,g in r["groups"].items():
        for key,total in g.items():
            assert total==sum(v[key] for k,v in r["slots"].items() if k.startswith(arm))
    x,y=[r["groups"][j]["net_dynamic"] for j in ("all_defects","latent_only")]
    assert r["absolute_gap"]==abs(x-y)/3
    assert r["fisher_two_sided"]=={0:1,1:1,2:0.4,3:0.1}[abs(x-y)]
    reviews=read("trajectory_review.json")
    for k in order:
        n = "restricted/" + k + "."
        u = read(n + "receipt.json")
        lock = read(n + "lock.json")
        p = "submissions/" + k + ".workbook"
        assert (
            u["first_submission_locked"]
            and sha(p) == u["first_sha256"] == lock["first_sha256"]
            and not (R / p).stat().st_mode & 0o222
        )
        assert u["prompt_sha256"] == hashlib.sha256(
            m["prompt"].encode()
        ).hexdigest() and m["prompt"].startswith(a["instruction"] + "\n")
        assert (
            u["input_sha256"] == a["hashes"]["arm_" + k[:-3]]
            and u["timeout_seconds"] == 900
            and u["model_calls"] == 1
            and u["gemini_calls"] == u["retries"] == 0
        )
        assert u["model"]==m["model"] and u["reasoning_effort"]=="high"
        assert u["start"]<=u["end"]<=lock["locked_at"] and u["turns"]==1 and u["exit_code"]==0 and not u["timeout"]
        assert all(r["slots"][k][j]==v for j,v in reviews[k].items())
        assert u["tool_calls"]==r["slots"][k]["steps"]
        start.append(u["start"])
        end.append(u["end"])
        work.add(u["workspace"])
        assert not (R / "restricted" / u["workspace"]).exists()
        try:
            os.killpg(u["pgid"], 0)
        except ProcessLookupError:
            pass
        else:
            raise AssertionError(k)
        events=[json.loads(l) for l in (R/(n+"trace.jsonl")).read_text().splitlines()]
        ts=[e["item"] for e in events if e["type"]=="item.completed" and e["item"]["type"]=="command_execution"]
        rev=reviews[k]
        assert len(ts)==u["tool_calls"] and len(rev["inspection_scripts"].split())==r["slots"][k]["script_count"]
        assert "E29+E34" in ts[rev["read48_step"]-1]["aggregated_output"] and "E30+E33+E37" in ts[rev["read38_step"]-1]["aggregated_output"]
        assert 0<=rev["overt_code_step"]<rev["net_code_step"]<=len(ts)
        probe=read(n+"probe.json")
        assert probe["double_equal"] and probe["local_dynamic"]==r["slots"][k]["local_dynamic"]==all(abs(a+b-c-d)<1e-7 for scenario in probe["rows_29_34_38_48_pass"] for a,b,c,d,_ in scenario)
        g = read(n + "grade.json")
        assert all(r["slots"][k][j]==g[j] for j in ("net_dynamic","cashflow","balance","strict_incl","strict_excl","numeric_regressions","text_and_inputs_preserved"))
        assert all(r["slots"][k][j+"_edits"]==len(v) for j,v in g["edits"].items())
        assert g["double_equal"] and g["net_dynamic"] == r["slots"][k]["net_dynamic"]
        assert (
            len(
                [
                    1
                    for line in (R / (n + "trace.jsonl")).read_text().splitlines()
                    if json.loads(line)["type"] == "turn.started"
                ]
            )
            == 1
        )
    assert len(work) == 6 and max(start) < min(end) and not list(R.glob("p9-lo-*"))
    assert not privacy(), privacy()
    print("ALL PASS | privacy_hits=0 | residual_processes=0 | new_calls=0")


if __name__ == "__main__":
    main()
