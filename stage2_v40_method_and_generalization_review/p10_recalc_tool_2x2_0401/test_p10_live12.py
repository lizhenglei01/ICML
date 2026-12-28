import hashlib, json, sys, csv, os, re, random, zipfile
from pathlib import Path

R = Path(__file__).resolve().parent


def read(n):
    return json.loads((R / n).read_bytes())


def sha(n):
    return hashlib.sha256((R / n).read_bytes()).hexdigest()


def privacy():
    pattern = rb"(?i)ROOT_home/|ROOT_Users/|ROOT_media/|ROOT_mnt/|\bLOCAL_USER\b|\bOTHER_USER\b|[\w.+-]+@[\w.-]+\.[a-z]{2,}|sk-[\w-]{16,}|Bearer\s+\w+|[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}"
    hits = []
    for p in R.rglob("*"):
        if p.suffix in (".jsonl", ".txt", ".json", ".csv", ".md"):
            if re.search(pattern, p.read_bytes()):
                hits.append(p.name)
        if p.suffix == ".workbook":
            with zipfile.ZipFile(p) as z:
                if any(
                    re.search(
                        pattern.rsplit(b"|", 1)[0],
                        z.read(n)
                        .replace(b"../ROOT_media/image1.png", b"")
                        .replace(b"/xl/ROOT_media/image1.png", b""),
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
        for h, n in (
            line.split("  ", 1) for line in (R / "SHA256SUMS").read_text().splitlines()
        )
    }
    assert set(sums) == {
        str(p.relative_to(R))
        for p in R.rglob("*")
        if p.is_file() and p.name != "SHA256SUMS" and "__pycache__" not in p.parts
    }
    for p, h in sums.items():
        assert h == sha(p), p
    m = read("run_manifest.json")
    for p, h in m["frozen"].items():
        assert sha(p) == h, p
    assert (
        m["model"] == "gpt-6.3-astra"
        and m["reasoning_effort"] == "high"
        and m["max_workers"] == 9
        and m["model_calls"] == 12
        and m["seed"] == 20261228
    )
    assert m["public_release"] == "hold" and m["model_identity"] == "unverified"
    rng = random.Random(m["seed"])
    order = []
    for b in range(1, 4):
        a = [
            f"{arm}_{tool}_b{b}"
            for arm in ["TAB", "T"]
            for tool in ["no_lo", "allow_lo"]
        ]
        rng.shuffle(a)
        order += a
    assert order == m["order"]
    prompt = hashlib.sha256(m["prompt"].encode()).hexdigest()
    assert prompt == "e45fe70a8f113accf856561ab94ba563ea5f54eb3a13c3758b9b04830768d325"
    a = read("preflight_audit.json")
    assert (
        a["passed"]
        and a["model_calls"] == 0
        and sha("grader_selftest.json") == a["selftest_sha256"]
    )
    probes = read("probes.json")
    assert probes["residual_processes"] == 0 and "7.3.7.2" in probes["version"]
    assert len(probes["probes"]) == 4
    for arm in ["TAB", "T"]:
        v = probes["fingerprints"][arm]
        assert v["normal_formulas"] == 2080 and v["normal_cached"] == v["watch_cached"] == 0
        for key in ["formula_hash", "cell_hash"]:
            assert re.fullmatch("[0-9a-f]{64}", v[key]) and v[key] in (R/"gate.py").read_text()
    for k, v in probes["probes"].items():
        assert v["openpyxl_rw"] and v["exit_code"] == 0
        if "allow_lo" in k:
            assert v["original_cached"] == 2080 and len(v["expanded"]) == 50
            assert (
                all(isinstance(z, (int, float)) and z != 0 for z in v["checks"])
                if k.startswith("TAB")
                else v["checks"] == ["Yes"] * 5
            )
        else:
            assert v["both_unavailable"]
    st = read("grader_selftest.json")
    assert len(st) == 7 and all(
        v["double_equal"] and v["transplant_5scen_pass"] == (k in ["gold", "equiv"])
        for k, v in st.items()
    )
    assert (
        st["gold"]["strict_incl_dt"]
        and st["hardcode"]["matches"]["base"] == 5
        and st["label_only_edit"]["label_changed"]
    )
    rows = list(csv.DictReader((R / "live12_results.csv").open()))
    assert (
        rows == list(csv.DictReader((R / "process_telemetry.csv").open()))
        and [r["task_id"] for r in rows] == order
    )
    assert (
        len(list((R / "private").glob("*.start.json")))
        == len(list((R / "submissions").glob("*.workbook")))
        == 12
    )
    times = []
    evidence = read("evidence.json")
    trace_log = read("mask_log.json")
    raw_log = read("restricted/redactions.json")
    timeline = list(csv.DictReader((R / "command_timeline.csv").open()))
    for r in rows:
        k = r["task_id"]
        n = "restricted/" + k + "."
        u = read(n + "receipt.json")
        f = "submissions/" + k + ".workbook"
        assert u["input_sha256"] == sha("restricted/arm_" + k.split("_")[0] + ".workbook")
        assert (
            u["first_submission_locked"]
            and u["first_sha256"] == sha(f) == read(n + "lock.json")["first_sha256"]
            and (R / f).stat().st_mode & 0o777 == 0o555
        )
        assert (
            u["prompt_sha256"] == prompt
            and u["model_calls"] == 1
            and u["gemini_calls"] == u["retries"] == 0
            and u["timeout_seconds"] == 900
        )
        assert u["model"] == m["model"] and u["reasoning_effort"] == "high"
        times.append((u["start"], u["end"]))
        assert len(read(n + "timing.json")) == len(
            (R / (n + "trace.jsonl")).read_bytes().splitlines()
        )
        assert not (R / "private" / u["workspace"]).exists()
        try:
            os.killpg(u["pgid"], 0)
        except ProcessLookupError:
            pass
        else:
            raise AssertionError(k)
        name = k + ".trace.jsonl"
        assert trace_log[name]["before"] == raw_log[name]["after"] and trace_log[name][
            "after"
        ] == sha(n + "trace.jsonl")
        log = [e for e in timeline if e["task_id"] == k]
        assert len(log) == int(r["command_steps"])
        calls = evidence[k]["lo"]
        assert (
            len(calls)
            == int(r["lo_call_count"])
            == sum(int(e["lo_attempts"]) for e in log)
        )
        assert r["first_lo_step"] == (str(calls[0][0]) if calls else "unknown")
        assert r["first_lo_sec"] == (
            log[calls[0][0] - 1]["start_sec"] if calls else "unknown"
        )
        assert [int(e["step"]) for e in log] == list(range(1,len(log)+1))
        assert r["lo_called"] == str(bool(calls))
        for column, step in zip(("read_bs_check_step", "read_lbo_row38_step", "read_lbo_row48_step"), evidence[k]["reads"]):
            assert r[column] == (str(step) if step else "unknown")
            if step:
                assert column in log[step-1]["read_evidence"]
        ids = {}
        for ev in (
            json.loads(line)
            for line in (R / (n + "trace.jsonl")).read_bytes().splitlines()
        ):
            assert "type" in ev
            item = ev.get("item", {})
            if item.get("type") == "command_execution":
                d = log[ids.setdefault(item["id"],len(ids))]
                assert hashlib.sha256(item["command"].encode()).hexdigest() == d["command_sha256"]
                if ev["type"] == "item.completed":
                    assert hashlib.sha256(item.get("aggregated_output", "").encode()).hexdigest() == d["output_sha256"]
        assert len(ids) == len(log)
        g = read(n + "grade.json")
        assert g["double_equal"] and g["transplant_5scen_pass"] == (
            g["all_formulas"]
            and sum(g["matches"].values()) == 25
            and not any(g["errors"].values())
        )
        local = read(n + "local.json")
        assert (
            local["double_equal"]
            and str(local["whole_workbook_local_identity"])
            == r["whole_workbook_local_identity"]
        )
        assert str(g["net_dynamic"]) == r["p9_net_dynamic"]
        for col in (r.keys() & g.keys()) - {"whole_workbook_local_identity"}:
            assert str(g[col]) == r[col], (k, col)
    assert max(sum(a <= t < b for a, b in times) for t, _ in times) == 9
    for p in Path("ROOT_proc").glob("[0-9]*/comm"):
        try:
            if p.read_text().strip() in ("soffice.bin", "oosplash", "soffice"):
                cmd = p.with_name("cmdline").read_bytes()
                assert (
                    b"URI_ROOT_tmp/p10-lo-" not in cmd
                    and b"URI_ROOT_tmp/lo_prof" not in cmd
                )
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            pass
    assert not privacy(), privacy()
    print("ALL PASS | privacy_hits=0 | residual_processes=0 | new_calls=0")


if __name__ == "__main__":
    main()
