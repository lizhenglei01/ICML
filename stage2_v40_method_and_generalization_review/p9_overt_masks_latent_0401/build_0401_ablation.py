from grader_0401 import *
import openpyxl


def source():
    z = zipfile.ZipFile(
        "SOURCE_ARCHIVE"
    )
    root = "spreadsheetbench-v2-verified/Debugging/"
    item = next(
        i for i in json.loads(z.read(root + "dataset.json")) if i["id"] == "04_01"
    )
    a, b = [
        z.read(root + item[k]) for k in ["spreadsheet_path", "golden_response_path"]
    ]
    assert [sha(x) for x in [a, b]] == [
        "d162abf982f3411ebd5b4b69c9cbcc676c40236c59fb673e82b471e67c8d49ed",
        "471e2082748712a331b0ecc6c12c3989cd86c5bb7124e22dccc80daa25f5886c",
    ]
    return a, b, item["instruction"]


if __name__ == "__main__":
    assert not (R / "run_manifest.json").exists()
    P.mkdir(exist_ok=True)
    a, b, prompt = source()
    x, y = cells(a), cells(b)
    d = sorted(k for k in x.keys() | y.keys() if x.get(k) != y.get(k))
    audit = dict(
        input_sha256=sha(a),
        gold_sha256=sha(b),
        instruction=prompt,
        diffs=[[addr(k), x.get(k), y.get(k)] for k in d],
        cells=[len(x), len(y)],
        extra=[],
        dataTable=["DCF!L17:P21", "DCF!L25:P29"],
        outputs=50,
        excluded_footprint=["DCF!K16:P21", "DCF!K24:P29"],
        excluded_count=len(DT),
        lo=subprocess.check_output(["libreoffice", "--version"], text=True).strip(),
        OOXMLRecalcMode=0,
    )
    save("preflight_audit.json", audit)
    assert (
        set(d) == T
        and all(form(x[k]) and form(y[k]) for k in d)
        and "7.3.7.2" in audit["lo"]
    )
    g = patch(offline(b))
    A = patch(offline(a))
    H = patch(A, {k: y[k] for k in T - set(groups[0])})
    assert cells(A) == x and cells(H) == {**y, **{k: x[k] for k in groups[0]}}
    cases = dict(gold=g, arm_all_defects=A, arm_latent_only=H)
    audit["hashes"] = {}
    for name, v in cases.items():
        (P / (name + ".workbook")).write_bytes(v)
        audit["hashes"][name] = sha(v)
        z = zipfile.ZipFile(io.BytesIO(v))
        assert not any(
            re.search(
                rb"/[U]sers/|abs[P]ath|file:|/[h]ome/|all_defects|latent_only", z.read(n)
            )
            for n in z.namelist()
            if n.endswith("xml")
        )
        assert all(
            c.find(N + "v") is None
            for n, _ in sheets(z)
            for c in E.fromstring(z.read(n)).iter(N + "c")
            if c.find(N + "f") is not None
        )
    v = calc([g])[0]
    cases.update(
        hardcode=patch(g, {k: num(v, k) for k in groups[0]}),
        equiv=patch(g, {(L, c + "48"): f"=SUM({c}29,{c}34)-{c}38+0" for c in "EFGHI"}),
    )
    for name, t in [("text", str), ("constant", (int, float))]:
        k = next(
            k
            for k, u in y.items()
            if isinstance(u, t)
            and not form(u)
            and k not in DT
            and k[0] != "Control"
            and type(u) != bool
        )
        cases[name] = patch(g, {k: "changed" if name == "text" else y[k] + 1})
    files = sum(map(batch, cases.values()), [])
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(4) as pool:

        def recalc():
            return sum(
                pool.map(calc, [files[i : i + 4] for i in range(0, len(files), 4)]), []
            )

        u = recalc()
        w = recalc()
    audit["double_equal"] = [i == j for i, j in zip(u, w)]
    audit["double_equal_excl"] = [
        {k: v for k, v in i.items() if k not in DT}
        == {k: v for k, v in j.items() if k not in DT}
        for i, j in zip(u, w)
    ]
    save("preflight_audit.json", audit)
    tests = {
        n: grade(b, g, u[2 * i : 2 * i + 2], u[:2])
        for i, (n, b) in enumerate(cases.items())
    }
    save("grader_selftest.json", tests)
    for n, t in tests.items():
        print(n, {k: v for k, v in t.items() if k not in ["regressions", "edits"]})
    assert u == w and tests["gold"]["strict_incl"] and tests["equiv"]["strict_incl"]
    a, h = tests["arm_all_defects"], tests["arm_latent_only"]
    assert (
        not a["balance"]
        and not a["cashflow"]
        and not a["net_dynamic"]
        and all(i != "Yes" for i in a["checks"])
    )
    assert (
        h["cashflow"]
        and h["balance"]
        and not h["net_dynamic"]
        and h["checks"] == ["Yes"] * 5
        and h["net_delta"] == [0, 0, 29.377, 183.759, 349.584]
    )
    assert tests["hardcode"]["static"][0] and not tests["hardcode"]["cash_probe"]
    assert all(
        not tests[n]["text_and_inputs_preserved"] and not tests[n]["strict_excl"]
        for n in ["text", "constant"]
    )
    save(
        "preflight_audit.json",
        dict(
            audit,
            passed=True,
            selftest_sha256=sha((R / "grader_selftest.json").read_bytes()),
        ),
    )
