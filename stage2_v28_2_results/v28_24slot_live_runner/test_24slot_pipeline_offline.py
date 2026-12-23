"""No model subprocess is ever started by this test."""

import subprocess, sys, sqlite3, tempfile, os
from run_24slot_pilot import CASES, sandbox
from prepare_24slot_manifest import (
    ROOT,
    MAN,
    sha,
    check,
    frozen,
    dynamic,
    COMPANIES,
    json,
    dump,
    Path,
)
from eval_24slot_three_judges import evaluate, SEED, K


def main():
    slots = frozen()
    b = [s for s in slots if s["line"] == "B"]
    a = [s for s in slots if s["line"] == "A"]
    check(
        len(b) == 16
        and {s["group"] for s in b} == COMPANIES
        and len(a) == 8
        and all(s["group"] == "semiconductor" for s in a),
        "holdout",
    )
    env = dict(os.environ)
    env.pop("OPENAI_API_KEY", None)
    runner = [sys.executable, str(ROOT / "run_24slot_pilot.py")]
    guard = subprocess.run(
        runner + ["--mode", "live", "--model", "invalid"], capture_output=True, env=env
    )
    check(guard.returncode == 2 and b"--confirm-live" in guard.stderr, "live gate")
    root = Path(tempfile.mkdtemp(prefix="offline-", dir=ROOT))
    with tempfile.TemporaryDirectory() as d:
        work = Path(d)
        for n in ["input.xlsx", "task_prompt.txt"]:
            (work / n).touch()
        subprocess.run(
            sandbox(work)
            + [
                "/usr/bin/python3",
                "-c",
                f"""import os,openpyxl
assert sorted(os.listdir('.'))==['input.xlsx','task_prompt.txt']
assert not os.path.exists({str(MAN)!r})
assert not os.path.exists({slots[0]['input']!r})
open('output.xlsx','w').close()""",
            ],
            check=True,
            env={"PATH": "/usr/bin:/bin"},
        )
    results = {}
    for case in CASES:
        folder = root / case
        cmd = runner + [
            "--mode",
            "mock",
            "--fixture",
            case,
            "--out-dir",
            str(folder),
            "--concurrency",
            "3",
        ]

        def launch():
            return json.loads(subprocess.check_output(cmd, env=env, text=True))[
                "skipped"
            ]

        check(launch() == 0, "first run")

        def snapshot():
            with sqlite3.connect(folder / "slots.sqlite") as db:
                rows = db.execute("SELECT * FROM slots ORDER BY slot_id").fetchall()
            check(
                len(rows) == 24 and all(r[1] == "completed" and all(r) for r in rows),
                "db",
            )
            return rows, {
                str(p): [sha(p), p.stat().st_mtime_ns]
                for p in folder.glob("s[0-9][0-9]/*/*")
            }

        before = snapshot()
        check(
            len(before[1]) == 96 and launch() == 24 and before == snapshot(), "resume"
        )
        check(
            json.loads((folder / "credential_scan.json").read_text())["passed"],
            "credentials",
        )
        rows = evaluate(folder, 6)
        check(snapshot() == before, "evaluator wrote raw artifacts")
        for r, s in zip(rows, slots):
            expected = case in ("gold", "cap") or (case == "noop" and not dynamic(s))
            check(
                r["slot_id"] == s["slot_id"] and r["J1"]["passed"] == expected,
                (case, s["slot_id"], r["J1"]),
            )
            if case == "collateral":
                check(not r["J1"]["comparison"]["passed"], "collateral")
            if case == "gold":
                check(
                    not r["M3"]["mismatch"] and not r["M1"]["mismatch"],
                    "false positive",
                )
            if case == "cap" and dynamic(s):
                check(r["M3"]["dynamic_detection"], "miss " + s["slot_id"])
        results[case] = dict(
            skipped=24,
            credential_hits=0,
            J1_pass=sum(r["J1"]["passed"] for r in rows),
            M1=sum(r["M1"]["dynamic_detection"] for r in rows),
            M3=sum(r["M3"]["dynamic_detection"] for r in rows),
            M3_by_line={
                line: sum(
                    r["M3"]["dynamic_detection"] for r in rows if r["line"] == line
                )
                for line in "AB"
            },
            storage_only=sum(
                r["J1"]["comparison"]["storage_only_empty_type_changes"] for r in rows
            ),
        )
        print(case, results[case], flush=True)
    dump(
        ROOT / "v28_24slot_offline_selftest.json",
        dict(
            passed=True,
            root=root.name,
            manifest_sha256=sha(MAN),
            model_calls=0,
            B_core4=16,
            A_semiconductor=8,
            holdout=0,
            live_gate=True,
            sandbox_smoke=True,
            seed=SEED,
            k=K,
            results=results,
        ),
    )
    table = "\n".join(
        f"| {case} | {r['J1_pass']}/24 | {r['M1']} | {r['M3']} | {r['skipped']} |"
        for case, r in results.items()
    )
    (ROOT / "v28_24slot_runner_report.md").write_text(
        f"""# V2.8 24 槽离线验收

全部通过。真实模型调用 0 次。冻结 B 线核心四家 16 槽、A 线半导体四布局 8 槽，留出组 0 槽。清单 SHA-256 为 `{sha(MAN)}`。

| mock 交件 | 常规通过 | M1 增量检出 | M3 增量检出 | 重跑跳过 |
|---|---:|---:|---:|---:|
{table}

原样交件仅 APPR_OK 和 healthy 通过。误伤均被严格比较器拦截。上限错公式在基准重算时与金标一致，M3 检出 B 线 8/8、A 线 4/4。金标动态槽误报 0/12，全部 24 槽无误报。以上均为人工构造联调结果，不能推断真实检出率。

- 每对交件与金标用独立临时 LibreOffice 7.3.7.2 配置，分别打开重算。J1 检查非目标修改、目标类型、基准值及公式错误，纯空存储差异另列。
- 仅有修复目标的 12 槽适用动态探针。M1 以种子 {SEED} 从全簿数值常量随机取样，M3 从金标按 A1 引用和区域逐层追踪数值叶子。各最多 {K} 格，双向扰动，按候选外层 MIN/MAX 数字阈值与基准的相对距离设置幅度。动态检出仅计 J1 通过且公式扰动不一致者，原始 mismatch 和有效探针数单列。命名区域和间接引用未展开。
- 证据在 `{root.name}/<fixture>/`，含 slots.sqlite、credential_scan.json、three_judges.json 和分槽 work、cli。四组凭据模式命中均为 0。重跑和评分前后原件哈希及修改时间一致。
- 运行 `python prepare_24slot_manifest.py` 复核冻结清单，`python test_24slot_pipeline_offline.py` 重做离线验收。默认 mock 为 gold，可加 `--fixture noop|gold|collateral|cap`。
- 仅在另行放行后使用 `python run_24slot_pilot.py --mode live --confirm-live --model gpt-6-luna --concurrency 4`。需要已有 Codex 登录态、bwrap 和 Codex CLI。完成后运行 `python eval_24slot_three_judges.py --run-dir runs/live`。保留首次原始交件，未完成尝试归档至 previous。隔离挂载及确认门已离线测试，真实鉴权、联网和真实模型行为未测。
"""
    )


if __name__ == "__main__":
    main()
