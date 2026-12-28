from publish import *


def smoke():
    fs = {}
    v = {}
    for j, c in enumerate("DEFG"):
        fs["X", c + "1"] = f"=SUM({c}2:{c}3)-'Other Sheet'!{B.col(j+3)}4"
        v["X", c + "2"] = 8
        v["X", c + "3"] = 2
        v["Other Sheet", B.col(j + 3) + "4"] = q = max(j - 1, 0)
        v["X", c + "1"] = 10 - q
    b = list(B.candidates(fs, v))
    assert len(b) == 1 and b[0]["lag"] == 2 and b[0]["delta"] == [0, 0, 1, 2]
    assert not list(A.candidates(fs, v))
    v["Other Sheet", "F4"] = 0
    v["X", "G1"] = 10
    assert not list(B.candidates(fs, v))


def verify_pair(z):
    i = z["family"]
    b = z["block"]
    t = keys(b)
    k = tuple(z["red"])
    w = tuple(z["witness"])
    f, l, _ = maps((P / (i + ".gold.input")).read_bytes())
    ch = checks(f, l)
    assert len(ch) == z["check_cells"] and w in ch and k not in ch
    assert k[0] != b["sheet"] or abs(B.rc(k[1])[0] - b["row"]) >= 10
    assert len(t) >= 4 and z["native"] and k not in t
    shots = [snapshot((P / (i + f".{j}.arm")).read_bytes()) for j in range(8)]
    assert shots[:4] == shots[4:]
    g, d, r, u = shots[:4]
    assert g == snapshot((P / (i + ".workbook")).read_bytes())
    assert not any(a == "e" for m in shots for a, v in m.values())
    dt, dr = diff(g, d), diff(g, r)
    assert (
        not dt & (dr | ch)
        and not dr & t.keys()
        and diff(d, u) == dr
        and diff(r, u) == dt
    )
    assert len(dt) == z["T_changes"] and len(dr) == z["red_changes"]
    assert k in dr and w in dr and A.equal(num(g)[w], 0) and not A.equal(num(u)[w], 0)
    assert [num(g)[w], num(u)[w]] == z["witness_values"]
    assert [num(d)[a] - num(g)[a] for a in t] == z["observed"]
    assert 0 < b["lag"] < len(t)
    for j, val in enumerate(z["observed"]):
        assert (val == 0) == (j < b["lag"]) and A.equal(val, b["delta"][j])
    for suffix, ed, snap in [
        ("T", t, d),
        ("red", {k: z["after"]}, r),
        ("TAB", {**t, k: z["after"]}, u),
    ]:
        fs, _, _ = maps((P / (i + "." + suffix + ".input")).read_bytes())
        assert fs == {**f, **ed}
        if suffix != "red":
            h = audit(
                fs, num(snap), [a for a, (ty, val) in snap.items() if ty == "e"], t
            )
            assert not (h["H1_hits"] or h["H2_hits"] or h["H3_tp"])
    assert b in list(B.candidates(f, num(g)))


def main():
    smoke()
    with zipfile.ZipFile(R.parents[4] / "净债务漏修分析与自动出题原型.archive") as z:
        assert z.read("residual_blocks.py") == (R / "residual_blocks.py").read_bytes()
    assert "7.3.7.2" in subprocess.check_output(["libreoffice", "--version"], text=True)
    for line in (R / "SHA256SUMS").read_text().splitlines():
        h, n = line.split("  ", 1)
        assert sha((R / n).read_bytes()) == h, n
    pool = rows(R / "workbook_pool.csv")
    comp = rows(R / "scan_comparison.csv")
    src = inventory() + list(extra())
    assert len(pool) == len(src) == len({x["sha256"] for x in pool}) == 401
    assert {x["sha256"] for x in pool if x["P7"] == "1"} == {
        x["sha256"] for x in rows(next(V.glob("p7_real*/mega*csv")))
    }
    for x in src:
        assert sha(source(x).read_bytes()) == x["file_sha256"]
    clean = {x["family"]: x for x in pool if x["status"] == "clean"}
    assert len(clean) == len(comp) == 208 and set(clean) == {x["family"] for x in comp}
    assert all(
        x["links"] == x["source_errors"] == x["lo_errors"] == "0"
        for x in clean.values()
    )
    assert [
        sum(int(x[k]) > 0 for x in comp)
        for k in [
            "A_candidates",
            "A_preferred",
            "B_structural",
            "T_pass",
            "T_pass_with_checks",
            "pair_pass",
        ]
    ] == [26, 2, 45, 28, 14, 8]
    for x in comp:
        i = x["family"]
        s = json.load((P / (i + ".scan")).open())
        assert [
            int(x[k])
            for k in ["A_candidates", "A_preferred", "B_structural", "check_cells"]
        ] == [s[k] for k in ["A", "preferred", "B", "checks"]]
        if s["B"]:
            q = json.load((P / (i + ".qual")).open())
            assert bool(int(x["T_pass"])) == any(z["status"] == "silent" for z in q)
    top = json.load((R / "top_candidates.json").open())
    assert [z["family"] for z in top] == [x["family"] for x, y in pick()]
    assert len({clean[z["family"]]["repo"].split("/")[0] for z in top}) == 8
    for z in top:
        x = clean[z["family"]]
        assert x["history"] == "new" and x["sha256"] == z["source_sha256"]
        verify_pair(z)
    privacy_hits = sum(
        len(
            re.findall(
                r"/(?:home|mnt|media|tmp)/|[\w.+-]+@[\w.-]+\.\w+|\bsk-[A-Za-z0-9_-]{20,}|Bearer\s+\S+",
                p.read_text(),
            )
        )
        for p in R.iterdir()
        if p.suffix in (".csv", ".md", ".json")
    )
    residual_processes = 0
    for p in Path("PROC_ROOT").glob("[0-9]*/cmdline"):
        try:
            residual_processes += (
                str(P).encode() in p.read_bytes() and b"soffice" in p.read_bytes()
            )
        except OSError:
            pass
    model_calls = sum(
        bool(
            re.search(
                r"^\s*(?:from|import)\s+(?:openai|anthropic|google\.genai|requests|httpx)\b",
                p.read_text(),
                re.M,
            )
        )
        for p in R.glob("*.py")
    )
    assert not (
        model_calls or residual_processes or privacy_hits or list(P.glob("lo-*"))
    )
    print(
        "ALL PASS pool=401 clean=208 pairs=8 model_calls=0 residual_processes=0 privacy_hits=0"
    )


if __name__ == "__main__":
    main()
