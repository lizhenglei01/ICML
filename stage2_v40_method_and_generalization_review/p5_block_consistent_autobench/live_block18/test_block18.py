import sys

sys.dont_write_bytecode = True
from grade_block18 import *


def verify():
    plan = read(freeze)
    assert all(plan[k] == v for k, v in design().items())
    assert len(plan["preflight"]) == 18
    slots = {s["slot_id"]: s for s in plan["slots"]}
    for s, p in zip(plan["slots"], plan["preflight"], strict=True):
        assert (
            p["slot_id"] == s["slot_id"]
            and p["gold"]["passed"]
            and not p["broken"]["passed"]
        )
        assert all(not any(x.values()) for x in p["gold"]["scenarios"])
        assert any(x["targets"] for x in p["broken"]["scenarios"])
    print("PASS freeze, inputs and preflight")
    ms = [json.loads(x) for x in ledger.read_text().splitlines()]
    r = read(D / "block18_results.json")
    assert len(ms) == r["model_calls"] == sum(m["model_calls"] for m in ms) == 18
    assert peak(ms) == r["peak_concurrency"] == 6
    assert r["OOXMLRecalcMode"] == 0 and "7.3.7.2" in r["libreoffice"]
    assert (
        {m["slot_id"] for m in ms}
        == set(slots)
        == {p.stem for p in (D / "submissions").iterdir()}
    )
    for m in ms + [r]:
        for k in [
            "model",
            "reasoning_effort",
            "Gemini",
            "retries",
            "model_identity",
            "public_release",
        ]:
            assert m[k] == plan[k]
    for m in ms:
        assert all(m[k] == v for k, v in slots[m["slot_id"]].items())
        assert (
            m["model_calls"] == 1
            and freeze.stat().st_mtime <= m["start"] <= m["locked_at"] <= m["end"]
        )
        assert (
            sha((D / "submissions" / (m["slot_id"] + ".workbook")).read_bytes())
            == m["first_sha256"]
        )
        try:
            os.killpg(m["pgid"], 0)
        except ProcessLookupError:
            pass
        else:
            raise AssertionError(m["pgid"])
    print("PASS budget, peak and first locks")
    for proc in Path("/proc").glob("[0-9]*/cmdline"):
        try:
            cmd = proc.read_bytes().split(bytes(1))
        except OSError:
            continue
        assert not (cmd[0].endswith(b"/codex") and prompt in cmd)
        assert not (b"soffice" in cmd[0] and any(b"dial-lo-" in x for x in cmd))
    print("PASS process cleanup")
    scores = r["scores"]
    edits = read(D / "nontarget_diffs.json")
    assert len(scores) == 18 and {s["slot_id"] for s in scores} == set(slots) == set(
        edits
    )
    for s in scores:
        i = s["slot_id"]
        m = next(m for m in ms if m["slot_id"] == i)
        assert all(s[k] == m[k] for k in ["first_sha256", "family", "arm"])
        bs, e, y, _ = inspect_books(
            s["family"], s["arm"], D / "submissions" / (i + ".workbook")
        )
        assert e == edits[i] and len(e) == s["non_target_edited_cells"]
        assert len(bs) == s["total_blocks"] == 1 + int(s["arm"] == arms[2])
        assert sum(len(b["targets"]) for b in bs) == s["k"]
        for j, (b, d) in enumerate(zip(bs, s["blocks"], strict=True), 1):
            assert all(d[k] == v for k, v in b.items())
            assert (
                set(d["repaired_cells"])
                == set(d["clean"]) & set(d["perturbed"])
                <= set(b["targets"])
            )
            assert (
                d["repaired"]
                == s[f"block_{j}_repaired"]
                == (len(d["repaired_cells"]) == len(b["targets"]))
            )
        assert s["blocks_repaired_count"] == sum(b["repaired"] for b in s["blocks"])
        assert s["cells_repaired_count"] == sum(
            len(b["repaired_cells"]) for b in s["blocks"]
        )
        assert s["all_blocks_repaired"] == (s["cells_repaired_count"] == s["k"])
        c, p = s["strict"]["scenarios"]
        assert (
            s["strict_full_pass"]
            == s["strict"]["passed"]
            == (not any(c.values()) and not any(p.values()))
        )
        assert s["static_target_pass"] == (c["targets"] == 0)
        assert s["blind_spot"] == (
            s["static_target_pass"] and not s["strict_full_pass"]
        )
        assert (
            s["clean_drift"] == c["collateral"]
            and s["perturbed_drift"] == p["collateral"]
        )
    assert r["summary"] == aggregate(scores) and r["pairs"] == pairs(scores)
    assert list(csv.DictReader((D / "block18_summary.csv").open())) == list(
        map(flat, scores)
    )
    assert (D / "block18_report.md").read_text() == report(r)
    print("PASS scores, paired tests and cell forensics")
    hashes = {
        line[66:]: line[:64] for line in (D / "SHA256SUMS").read_text().splitlines()
    }
    assert hashes == files()
    pattern = re.compile(
        r"/(?:home|media|mnt|tmp|Users|root)/|file:/{2}|[a-z]:\\|[\w.+-]+@[\w.-]+\.[a-z]{2,}|https?://",
        re.I,
    )
    for n in hashes:
        if not n.endswith(".workbook"):
            assert not pattern.search((D / n).read_text()), n
    print("PASS SHA256SUMS and privacy")
    print("ALL PASS")


if __name__ == "__main__":
    verify()
