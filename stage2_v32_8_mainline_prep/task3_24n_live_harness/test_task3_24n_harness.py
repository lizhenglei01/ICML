"""Independent dry-run acceptance. Block provider calls even if mode routing regresses."""

import sys, csv, re, random, socket, tempfile
from unittest.mock import patch
import run_24n_coldstart_eval as h
from grade_and_report_24n import scores

W = h.W
root = W / "dryrun_c061_24slots"
m = W / "frozen_families_manifest.json"


def snapshot():
    return {
        p.relative_to(root): (h.sha(p), p.stat().st_mtime_ns)
        for p in (root / "private").rglob("*")
        if p.is_file()
    }


def test():
    assert not any(
        k in sys.modules
        for k in ("codex_adapter", "gemini_adapter", "deepseek_adapter")
    )
    argv = ["run_24n_coldstart_eval.py", "--manifest", str(m), "--mode", "live"]
    with patch.object(
        h, "live", side_effect=AssertionError("provider reached")
    ) as provider, patch.object(
        socket.socket, "connect", side_effect=AssertionError("network reached")
    ) as conn:
        with patch.object(sys, "argv", argv):
            try:
                h.main()
            except SystemExit as e:
                assert "confirm-live-approval" in str(e)
            else:
                raise AssertionError("live bypass")
        with patch.object(sys, "argv", argv + ["--confirm-live-approval", str(m)]):
            try:
                h.main()
            except ValueError as e:
                assert "approval mismatch" in str(e)
            else:
                raise AssertionError("approval bypass")
        with patch.object(sys, "argv", argv[:-1] + ["dryrun", "--concurrency", "9"]):
            if not (root / "first_run.json").exists():
                h.main()
            before = snapshot()
            with patch.object(
                h, "mock", side_effect=AssertionError("unexpected rerun")
            ):
                h.main()
            assert before == snapshot() and len(before) == 70
        # Exercise a fresh offline dispatch without touching the sealed trial.
        with tempfile.TemporaryDirectory(dir=W) as tmp:
            scratch = h.Path(tmp)
            (scratch / "private").mkdir()
            jobs = h.prepare(m, "dryrun")
            assert sum(h.dispatch(scratch, j, "dryrun") for j in jobs) == 24
            assert sum(h.dispatch(scratch, j, "dryrun") for j in jobs) == 0
            for j in jobs:
                assert h.verify(scratch, j)["status"] == h.verify(root, j)["status"]
            victim = (
                scratch
                / "private"
                / jobs[0].row["slot"]
                / "first_submission"
                / "output.xlsx"
            )
            victim.write_bytes(b"drift")
            try:
                h.verify(scratch, jobs[0])
            except ValueError as exc:
                assert "drift" in str(exc)
            else:
                raise AssertionError("archive drift accepted")
        provider.assert_not_called()
        conn.assert_not_called()
    first, resume = [h.read(root / p) for p in ("first_run.json", "resume.json")]
    assert (
        first["dispatched"] == resume["skipped"] == 24
        and resume["dispatched"]
        == first["live_attempts"]
        == resume["live_attempts"]
        == 0
        and first["first_digest"] == resume["first_digest"]
    )
    manifest = h.read(root / "roster.json")["roster"]
    rows = h.stats.read(root / "deidentified_24n_slots.jsonl")
    assert len(rows) == 24 and {r["family"] for r in rows} == {"F0001"}
    table = list(csv.DictReader((root / "main24n_summary.csv").open()))
    assert len(table) == 12
    expected = {
        "mock_openai": (6, 7, 6, 6),
        "mock_deepseek": (6, 6, 6, 6),
        "mock_gemini": (8, 8, 8, 8),
    }
    for i, score in enumerate(scores):
        result = h.stats.summary(manifest, rows, score)
        for seed in range(5):
            random.Random(seed).shuffle(rows)
            random.Random(seed + 10).shuffle(manifest)
            assert result == h.stats.summary(manifest, rows, score)
        for system, counts in expected.items():
            r = result["systems"][system]
            assert r["total"]["sum"] == counts[i] and r["total"]["evaluable"] == 8
            assert r["paired_safe"]["sum"] == (
                2
                if system == "mock_gemini"
                else int(system == "mock_openai" and i == 1)
            )
            (entry,) = [
                v for v in table if v["system"] == system and v["score"] == score
            ]
            assert (
                int(entry["passed_sum"]) == counts[i]
                and int(entry["PSR_sum"]) == r["paired_safe"]["sum"]
            )
    assert (
        h.stats.summary(manifest, rows)["systems"]
        == h.stats.summary(manifest, rows, scores[0])["systems"]
    )
    assert {
        (r["system"], r["source"], r["arm"], r["delivery_status"])
        for r in rows
        if not r[scores[0]]
    } == {
        ("mock_openai", "B", "H", "synthetic_tail"),
        ("mock_openai", "Astar", "H", "false_edit"),
        ("mock_deepseek", "B", "H", "turn_limit"),
        ("mock_deepseek", "Astar", "U", "wrong_formula"),
    }
    assert [r["delivery_status"] for r in rows if r[scores[1]] != r[scores[0]]] == [
        "synthetic_tail"
    ]
    for p in root.iterdir():
        if p.is_file():
            assert not re.search(
                rb"(?i)sk-[\w-]{20,}|AIza[\w-]{24,}|ya29\.|Bearer\s+|PRIVATE KEY|/(?:media|home|tmp|mnt|Users)/|REDACTED_ENTITY|\bC061\b|Balance Sheet|Schedule!",
                p.read_bytes(),
            ), p.name
    print(
        "PASS 24 slots, first hashes stable, shuffle invariant, live denied, zero provider calls and public leak matches"
    )


if __name__ == "__main__":
    test()
