import os, sys, csv, zipfile, subprocess, tempfile
from pathlib import Path

if not __debug__:
    raise RuntimeError("assertions required")
if not os.environ.get("V326_OFFLINE"):
    os.execvp(
        "bash",
        [
            "bash",
            str(Path(__file__).resolve().with_name("offline.sh")),
            Path(__file__).name,
        ],
    )
from run_m2plus_v326 import *
from synthetic import generate
from check_route import check


def contract():
    j = judge
    pre = load(ROOT / "pre_fix_repro.json")
    assert "7.3.7.2" in pre["office"]
    case = pre["runs"]["disappears"]
    assert (
        case["original_joint"]
        and not case["strict_joint"]
        and case["background_before"] == "#DIV/0!"
        and case["background_after"] == 1
    )
    base = {"Fin!J1": "#DIV/0!"}
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)
        generate(p, "disappears")
        assert "baseline contamination" in j.score(p, base)["error"]
        generate(p, "constant")
        files, k, drivers, _, _ = j.prepare(p)
        d, s, e, ee = j.calculate(files)
        assert e["H0"] == base and ee["C"] == base
        with replace_attr.object(j, "calculate", return_value=(d, s, e, ee)):
            result = j.score(p, base)
            assert result["joint"], result
        w = j.load(files["U"])
        w["Fin"]["J2"] = "=C2+1"
        w["Fin"]["J3"] = "=J2+J4"
        import io

        buf = io.BytesIO()
        w.save(buf)
        assert {"Fin!J2", "Fin!J3", "Fin!J4"} <= j.protection(
            dict(files, U=buf.getvalue()), k, drivers
        )
        w["Fin"]["J2"] = '=INDIRECT("C2")'
        try:
            j.links(w, protection_graph=True)
        except ValueError:
            pass
        else:
            raise AssertionError("unresolved reference")

        results = {}
        for name, expected, current, tag, ok in [
            ("static", base, base, "H0", True),
            ("gone", base, {}, "U0", False),
            ("partial", {**base, "Fin!J2": "#N/A"}, base, "H2", False),
            ("code", base, {"Fin!J1": "#VALUE!"}, "U1", False),
            ("moved", base, {"Fin!J2": "#DIV/0!"}, "H3", False),
            ("missing", base, None, "H0", False),
            ("astar", base, base, "AC", False),
            ("added", {}, base, "U3", False),
        ]:
            first = {t: ({} if t.startswith("A") else expected) for t in d}
            second = dict.fromkeys(s, expected)
            if current is None:
                del first[tag]
            else:
                first[tag] = current
            with replace_attr.object(
                j, "calculate", return_value=(d, s, first, second)
            ):
                assert j.score(p, expected)["joint"] == ok, name
            blob = files[tag]
            key = sc.digest(blob)
            with replace_attr.object(
                j,
                "batch",
                return_value=(
                    {key: {}},
                    dict(exit=0, errors={} if current is None else {key: current}),
                ),
            ):
                try:
                    Engine(expected, {k}, is_astar=tag.startswith("A")).run([blob])
                except (KeyError, ValueError):
                    assert not ok
                else:
                    assert ok
            results[name] = "PASS" if ok else "REJECT"
        for batch in [
            (dict(list(d.items())[1:]), s, e, ee),
            (d, s, e, dict(ee, H={})),
            (d, s, e, {}),
        ]:
            with replace_attr.object(j, "calculate", return_value=batch):
                assert not j.score(p, base)["joint"]
        return results


def verify(out, fid):
    r = load(out / (fid + ".json"))
    assert (
        r["status"] == "success" and r["score"]["joint"] and len(r["items"]) == 8
    ), fid
    assert r["config_sha256"] == sha(out / "_config.json")
    config = load(out / "_config.json")
    assert config["model_calls"] == 0
    assert config["input_pins"][fid] == [r["raw_sha256"], r["canonical_sha256"]]
    assert config["versions"] == versions()
    assert config["parameters"] == dict(PARAM, step=2)
    for name, expected_sha in config["dependencies"].items():
        if name.endswith(".py") or name.endswith(".sh"):
            loc = ROOT / name if (ROOT / name).exists() else sc.LIB / name
        else:
            loc = Path(sys.modules[name].__file__)
        assert sha(loc) == expected_sha, name
    for n in ["run_m2plus_v326.py", "judge_v326", "terminal_graph.py", "offline.sh"]:
        assert config["dependencies"][n] == sha(ROOT / (n if "." in n else n + ".py"))
    for layout in ("B", "Astar"):
        msg = {}
        blobs = {}
        for z in r["items"]:
            if z["layout"] != layout:
                continue
            d = out / "anonymous_inputs" / z["id"]
            assert (
                sha(d / "input.xlsx") == z["input_sha256"]
                and sha(d / "prompt.txt") == z["prompt_sha256"]
            )
            msg[z["state"]] = (d / "prompt.txt").read_text()
            blobs[z["state"]] = (d / "input.xlsx").read_bytes()
        k = judge.structural(blobs, "")["target"]
        assert (
            msg == prompts(k)
            and msg["K"] == msg["U"] + "\nInspect this location: " + k + "."
            and msg["U"] == msg["H"]
            and "Audit" not in msg["C"]
            and blobs["K"] == blobs["U"]
        )
    return r


def regression():
    out = P / "dev_step2"
    manifest = dict(inputs={}, items=[])
    ref = D / "v32_3_mainline_e2e/p0_1_dev03_e2e_closure"
    expected = {
        (z["source"], z["arm"]): z["prompt_sha"] for z in load(ref / "roster.json")
    }
    for (layout, arm), pin in expected.items():
        folder = sc.digest(("dev03" + layout + arm).encode())[:20]
        assert sha(ref / "public" / folder / "prompt.txt") == pin
    old = load(A / "selection_trace.json")["families"]
    for fid in load(DEV):
        r = verify(out, fid)
        assert all(r[k] == old[fid][k] for k in ("selected", "B_U", "canonical_sha256"))
        manifest["inputs"][fid] = {k: r[k] for k in ("raw_sha256", "canonical_sha256")}
        manifest["items"].extend(r["items"])
        if fid == "dev_03":
            got = {(z["layout"], z["state"]): z["prompt_sha256"] for z in r["items"]}
            assert got == expected and len(got) == 8
            dump(
                ROOT / "prompt_parity.json",
                [
                    dict(layout=l, state=t, expected=expected[l, t], actual=v)
                    for (l, t), v in got.items()
                ],
            )
    dump(out / "frozen_manifest.json", manifest)
    route = check(A / "review", manifest)
    assert route == load(A / "route.json") and route["output_parity"]
    dump(ROOT / "route.json", route)
    fixture = P / "fixtures/approved.json"
    external = P / ("external_" + sha(fixture))
    assert list(load(fixture)) == ["first", "second"]
    assert load(fixture)["second"]["path"] == "fixture.xlsx"
    assert load(fixture)["first"] == dict(load(fixture)["second"], raw_sha256="0" * 64)
    proc = subprocess.run(
        [sys.executable, "-B", "run_m2plus_v326.py", "--manifest", str(fixture)],
        capture_output=True,
        check=True,
        text=True,
    )
    assert proc.stdout.splitlines() == ["first failed", "second success"]
    first = load(external / "first.json")
    assert (
        first["status"] == "failed"
        and first["failure"] == "AssertionError"
        and not first["items"]
    )
    assert verify(external, "second")["items"]


def scan():
    bad = rb'(?i)/(home|media|mnt|Users|root|Volumes)/|file://[a-z/]|sk-[a-z0-9_-]{20,}|gh[pousr]_[a-z0-9]{20,}|AKIA[A-Z0-9]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|(?:api[_-]?key|password|authorization|access_token)\s*[:=]\s*["\x27]?[a-z0-9_-]{8,}'
    names = list(san.names)
    for x in inputs().values():
        names.extend(x.get("redactions", {}))
    for p in ROOT.rglob("*"):
        if p.parent == ROOT and p.suffix in (".md", ".json"):
            assert not any(
                re.search(r"(?<!\w)" + re.escape(n) + r"(?!\w)", p.read_text(), re.I)
                for n in names
            ), p.name
        if p.suffix in (".json", ".md", ".txt"):
            assert not re.search(bad, p.read_bytes()), p.name
        if p.suffix == ".xlsx":
            with zipfile.ZipFile(p) as z:
                assert not any(re.search(bad, z.read(n)) for n in z.namelist()), p.name


if __name__ == "__main__":
    assert not (Path("/sys/class/net") / "eth0").exists()
    assert set(load(DEV)) == {f"dev_0{i}" for i in range(1, 5)}
    assert {p.name for p in (P / "dev_step2").glob("dev_*.json")} == {
        k + ".json" for k in load(DEV)
    }
    cases = contract()
    regression()
    result = dict(
        contract=cases,
        dev03_prompts=8,
        dev4=4,
        external=["failed", "success"],
        model_calls=0,
        new_unseals=0,
        leak_hits=0,
    )
    scan()
    dump(ROOT / "selftest.json", result)
    print(result)
