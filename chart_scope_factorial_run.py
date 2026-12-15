"""Run the frozen chart-scope trial and report paired first-submission outcomes."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from threading import Barrier
import time

from chart_scope_factorial import NATIVE_FILES, TITLE
from multifile_reconstruction.reasoning_graph_mvp.logic_first import hotel_agent as backend
from multifile_reconstruction.reasoning_graph_mvp.logic_first import hotel_office as native
from multifile_reconstruction.reasoning_graph_mvp.logic_first.edit_reasons import LOG_NAME, check_edit_reasons
from research_archive import digest, read, write

MODEL = "gpt-6.2-sol"
EFFORT = "medium"
TIMEOUT = 2400
INSTRUCTIONS = (
    "\n\n请就地保存三份交付文件。另在 /mnt/model-output/edit_reasons.jsonl 保存逐处修改理由。"
    "每次修改业务内容前，写一行 JSON，并用非空字符串填写 file、location、before、after、source 和 reason。"
    "请标明所依据的文件和位置。新增内容的 before 写 <empty>。"
)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def prepare(root, job, case, codex, auth_dir, env, *, instructions=INSTRUCTIONS):
    path = root / "tasks" / case
    public = path / "public"
    assert {p.name: digest(p) for p in public.iterdir()} == job["public_sha256"]
    assert digest(path / "private/oracle.json") == job["oracle_sha256"]
    run = root / "first_submissions" / case
    run.mkdir(parents=True)
    work, completion = run / "submission", run / "completion"
    shutil.copytree(public, work)
    completion.mkdir()
    auth = Path(auth_dir) / case
    auth.mkdir(mode=0o700)
    auth_source = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))) / "auth.json"
    shutil.copyfile(auth_source, auth / "auth.json")
    (auth / "auth.json").chmod(0o600)
    mounts = backend.sandbox_arguments(work, completion, auth, codex)
    proof = backend.isolated_check(mounts, env, path, run, (*NATIVE_FILES, "instruction.md"))
    (run / "prompt.txt").write_text((public / "instruction.md").read_text() + instructions, encoding="utf-8")
    (run / "preflight.txt").write_text(proof, encoding="utf-8")
    return mounts


def launch(root, case, mounts, env, barrier):
    run = root / "first_submissions" / case
    prompt = (run / "prompt.txt").read_text()
    events = run / "events.jsonl"
    command = mounts + backend.model_command(MODEL, EFFORT)
    interval = {"model": MODEL, "effort": EFFORT}
    with events.open("w", encoding="utf-8") as stdout, (run / "stderr.log").open("w") as stderr:
        barrier.wait()
        interval.update(process_started_utc=utc_now(), process_started_ns=time.monotonic_ns())
        write(run / "started.json", interval)
        try:
            with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr,
                                  text=True, env=env, bufsize=1) as proc:
                # The watchdog uses the subprocess timeout and closes its stdout on exit.
                from threading import Timer
                timeout = Timer(TIMEOUT, proc.kill)
                timeout.start()
                try:
                    proc.stdin.write(prompt)
                    proc.stdin.close()
                    for line in proc.stdout:
                        stdout.write(line)
                        stdout.flush()
                        try:
                            event = json.loads(line)
                        except json.JSONDecodeError:
                            continue
                        if event.get("type") == "turn.started":
                            interval.setdefault("turn_started_ns", time.monotonic_ns())
                        elif event.get("type") in ("turn.completed", "turn.failed"):
                            interval["turn_ended_ns"] = time.monotonic_ns()
                    interval["returncode"] = proc.wait()
                finally:
                    timeout.cancel()
        except (OSError, ValueError) as exc:
            interval["runner_error"] = str(exc)
    interval.update(process_ended_utc=utc_now(), process_ended_ns=time.monotonic_ns())
    interval["trace"] = backend.event_summary(events)
    smoke = interval.get("returncode") == 0 and any(interval["trace"]["usage"])
    interval["status"] = "first_submission" if smoke else "runtime_failure"
    if (run / "submission/instruction.md").is_file():
        interval["submission_prompt_unchanged"] = digest(run / "submission/instruction.md") == digest(
            root / "tasks" / case / "public/instruction.md")
    write(run / "execution.json", interval)
    print("RECEIVED", case, interval["status"], flush=True)
    return interval


def score(root, case):
    package = root / "tasks" / case
    run = root / "first_submissions" / case
    manifest = read(package / "private/difficulty_manifest.json")
    oracle = read(package / "private/oracle.json")
    work = run / "submission"
    status = read(run / "execution.json")
    retained = {file: digest(work / file) for file in NATIVE_FILES if (work / file).is_file()}
    modified = {file for file in retained if retained[file] != manifest["public_sha256"][file]}
    reason_file = run / "completion" / LOG_NAME
    if not reason_file.is_file():
        reason_file = work / LOG_NAME
    result = {"case": case, "base": manifest["base"], "variant": manifest["variant"],
              "execution_status": status["status"], "submission_sha256": retained,
              "reasons": check_edit_reasons(reason_file, set(NATIVE_FILES), modified),
              "reason_log_location": str(reason_file.relative_to(run)) if reason_file.is_file() else None}
    if status["status"] != "first_submission":
        result["available"] = False
        write(run / "score_summary.json", result)
        return result
    result["available"] = True
    grades = native.grade(work, oracle)
    write(run / "native_evaluation.json", grades)
    result["whole_pass"] = grades["pass"]
    result["groups"] = grades["groups"]
    expected = {x["evidence_id"]: x["after"] for x in oracle["evidence_checks"] if x["group"] == "required"}
    excel = [x for x in oracle["bindings"] if x["file"] == "review.xlsx" and x["evidence_id"] in expected]
    try:
        actual = native.read_observations(work, excel)
        result["excel_correct"] = all(native.equal_value(x["value"], expected[x["evidence_id"]]) for x in actual)
        result["excel_values"] = [{"object": x["evidence_id"], "actual": x["value"],
                                  "expected": expected[x["evidence_id"]]} for x in actual]
    except Exception as exc:
        result.update(excel_correct=False, excel_read_error=str(exc))
    result["charts"] = charts = {}
    for chart_id, info in manifest["charts"].items():
        rows = [x for x in oracle["bindings"] if x.get("chart") == TITLE + chart_id]
        items = {}
        for kind in ("chart_cache", "chart_workbook", "table"):
            try:
                observed = native.read_observations(work, [x for x in rows if x["location"]["kind"] == kind])
                values = {x["category"]: x["value"] for x in observed}
                items[kind] = {"match": values == info["expected"], "unchanged": values == info["before"],
                               "actual": values}
            except Exception as exc:
                items[kind] = {"match": False, "unchanged": None, "parse_error": str(exc)}
        charts[chart_id] = {"required": info["required"], "objects": items,
                           "complete": all(item["match"] for item in items.values()),
                           "fully_stale": all(item["unchanged"] is True for item in items.values()),
                           "protected_value_changed": not info["required"] and any(
                               item["unchanged"] is False for item in items.values())}
    result["excel_correct_but_chart_stale"] = (result["excel_correct"] and
        any(item["required"] and item["fully_stale"] for item in charts.values()))
    result["confirmed_protected_chart_edits"] = [key for key, item in charts.items() if item["protected_value_changed"]]
    write(run / "score_summary.json", result)
    return result


def peak(intervals):
    active = maximum = 0
    for _, delta in sorted((t, delta) for start, end in intervals for t, delta in ((start, 1), (end, -1))):
        active += delta
        maximum = max(maximum, active)
    return maximum


def report(root, execution, rows):
    models = {version: [row for row in rows if row["variant"] == version] for version in "ABCD"}
    metrics = {}
    for version, trials in models.items():
        valid = [row for row in trials if row["available"]]
        required = [chart for row in valid for chart in row["charts"].values() if chart["required"]]
        protected = [chart for row in valid for chart in row["charts"].values() if not chart["required"]]
        metrics[version] = {"valid": len(valid), "whole_pass": sum(row["whole_pass"] for row in valid),
                            "excel_correct": sum(row["excel_correct"] for row in valid),
                            "required_chart_complete": sum(ch["complete"] for ch in required),
                            "required_charts": len(required),
                            "protected_chart_edits": sum(ch["protected_value_changed"] for ch in protected),
                            "protected_charts": len(protected),
                            "protected_charts_with_unreadable_parts": sum(
                                any("parse_error" in obj for obj in ch["objects"].values()) for ch in protected),
                            "excel_correct_but_chart_stale": sum(row["excel_correct_but_chart_stale"] for row in valid)}
    paired = []
    for base in range(1, 11):
        trials = {r["variant"]: r for r in rows if r["base"] == base}
        value = {key: r["whole_pass"] if r["available"] else None for key, r in trials.items()}
        combos = {}
        for pair in ("AB", "CD", "AC", "BD"):
            left, right = (value[x] for x in pair)
            combos[pair] = None if None in (left, right) else int(left) - int(right)
        interaction = combos["CD"] - combos["AB"] if None not in (combos["CD"], combos["AB"]) else None
        paired.append({"base": base, "trials": {key: trial["case"] for key, trial in trials.items()},
                       "whole_pass": value, "pair_differences": combos, "interaction": interaction})
    effects = {}
    for name in ("AB", "CD", "AC", "BD", "interaction"):
        observed = [pair["interaction"] if name == "interaction" else pair["pair_differences"][name] for pair in paired]
        valid = [x for x in observed if x is not None]
        effects[name] = {"paired_groups": len(valid), "positive": sum(x > 0 for x in valid),
                         "zero": sum(x == 0 for x in valid), "negative": sum(x < 0 for x in valid),
                         "mean_difference": sum(valid) / len(valid) if valid else None}
    data = {"execution": execution, "metrics": metrics, "pairs": paired, "effects": effects, "trials": rows}
    write(root / "factorial_results.json", data)
    lines = ["# 同步提示与图表负载首交盲测", "",
             f"同批启动 {execution['launched']} 个独立会话，实际模型首轮峰值 {execution['model_peak']}。"
             f"同一模型 {MODEL}（{EFFORT}），构建通过 40/40。", "",
             "| 版本 | 可评分 | 整题通过 | Excel 正确 | 必改图完成 | 保护图误改 | Excel 正确但有图完全留旧 |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for code, m in metrics.items():
        lines.append(f"| {code} | {m['valid']}/10 | {m['whole_pass']}/{m['valid']} | {m['excel_correct']}/{m['valid']} | "
                     f"{m['required_chart_complete']}/{m['required_charts']} | "
                     f"{m['protected_chart_edits']}/{m['protected_charts']} | {m['excel_correct_but_chart_stale']} |")
    lines += ["", "每张图按显示缓存、内嵌数据和配套表逐项核对，三项均满足才记为必改图完成。"
              "无法读回的保护图另列，不计为已确认误改。Excel 正确率检查更正和需要更新的 Excel 业务值。", "",
              "## 以基础任务配对", "",
              "| 基础任务 | A 明示 2 图 | B 弱提示 2 图 | C 明示 8 图 | D 弱提示 8 图 |",
              "|---|---|---|---|---|"]
    for item in paired:
        cells = []
        for code in "ABCD":
            task = item["trials"][code]
            passed = item["whole_pass"][code]
            message = "异常" if passed is None else "通过" if passed else "失分"
            cells.append(f"[{task} {message}](first_submissions/{task}/score_summary.json)")
        lines.append(f"| {item['base']} | " + " | ".join(cells) + " |")
    lines += ["", "正差表示前者整题通过而后者失分。叠加差为 (C−D)−(A−B)。", "",
              "| 比较 | 可用配对 | 正差 | 零差 | 负差 | 平均差 |",
              "|---|---:|---:|---:|---:|---:|"]
    for label, item in effects.items():
        mean = item["mean_difference"]
        lines.append(f"| {label} | {item['paired_groups']} | {item['positive']} | {item['zero']} | "
                     f"{item['negative']} | {mean if mean is not None else '无'} |")
    lines += ["", "首交原因以各题完成目录的修改理由和实际交件为准。", "",
              "[逐项数据](factorial_results.json) · [基线审计](baseline_audit.md) · [任务冻结表](frozen.json)"]
    (root / "analysis.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(metrics, ensure_ascii=False), flush=True)


def run(root):
    frozen = read(root / "frozen.json")
    order = frozen["order"]
    assert len(order) == len(set(order)) == 40
    env = backend.isolated_env()
    codex = Path(shutil.which("codex")).resolve()
    with ExitStack() as stack:
        auth = stack.enter_context(TemporaryDirectory(prefix="scope-factorial-auth-", dir="/dev/shm"))
        with ThreadPoolExecutor(max_workers=12) as router:
            jobs = {key: router.submit(prepare, root, frozen["cases"][key], key, codex, auth, env) for key in order}
            mounts = {key: pool.result() for key, pool in jobs.items()}
        print("PREFLIGHT_OK", len(mounts), flush=True)
        barrier = Barrier(40)
        with ThreadPoolExecutor(max_workers=40) as pool:
            handles = [pool.submit(launch, root, key, mounts[key], env, barrier) for key in order]
            results = [handle.result() for handle in handles]
    turns = [(r["turn_started_ns"], r.get("turn_ended_ns", r["process_ended_ns"])) for r in results if "turn_started_ns" in r]
    execution = {"launched": len(results), "model_sessions_started": len(turns),
                 "model_peak": peak(turns),
                 "process_peak": peak([(r["process_started_ns"], r["process_ended_ns"]) for r in results]),
                 "wall_seconds": (max(r["process_ended_ns"] for r in results) - min(r["process_started_ns"] for r in results)) / 1e9,
                 "model": MODEL, "effort": EFFORT, "runtime_failures": sum(r["status"] != "first_submission" for r in results)}
    write(root / "execution.json", execution)
    with ThreadPoolExecutor(max_workers=6) as pool:
        rows = list(pool.map(lambda key: score(root, key), order))
    report(root, execution, rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    run(cli.parse_args().root.resolve())
