"""Fail-closed Codex task adapter; real service invocation is deliberately unavailable.

This module supplies the audit48 ledger/receipt/scoring seam and an offline injectable
runner. It never discovers, reads, mounts, or forwards credentials or service tools.
"""
from __future__ import annotations
import json, subprocess, time, os
from pathlib import Path
from typing import Callable, Sequence

REAL_CALLS_ENABLED = False
MAX_SECONDS = 30
OUTPUT_NAME = "output.xlsx"

class UnsafeConfiguration(RuntimeError): pass
class UnknownSubmission(RuntimeError): pass

def task_spec(work: Path, drop: Path) -> dict:
    """Return the only approved task-facing paths; no auth/service mounts exist."""
    return {"cwd": str(work), "input": str(work / "input.xlsx"),
            "prompt": str(work / "prompt.txt"), "output": str(drop / OUTPUT_NAME),
            "timeout_seconds": MAX_SECONDS,
            "network": "disabled", "credentials": "absent", "tools": "none"}

def documented_command(prompt: str, work: Path, output: Path, binary: str = "/codex") -> list[str]:
    """Build the installed CLI's documented one-task interface without executing it."""
    return [binary, "exec", "--ephemeral", "--ignore-user-config", "--sandbox", "workspace-write",
            "--cd", str(work), "--output-last-message", str(output), "-"]

def real_command(*, enabled: bool = REAL_CALLS_ENABLED) -> Sequence[str]:
    """Refuse all real calls until separately reviewed auth/tool isolation is implemented."""
    if not enabled or not REAL_CALLS_ENABLED:
        raise UnsafeConfiguration("real Codex task invocation is disabled; isolation/auth review required")
    raise UnsafeConfiguration("no approved Codex task command or scoped auth broker is configured")

def run_offline(spec: dict, launcher: Callable[[dict], subprocess.CompletedProcess], *, timeout=MAX_SECONDS):
    """Run an injected local fake only; timeout or ambiguous outcome is terminal."""
    if spec.get("network") != "disabled" or spec.get("credentials") != "absent" or spec.get("tools") != "none":
        raise UnsafeConfiguration("offline boundary mismatch")
    try:
        result = launcher({**spec, "timeout_seconds": min(timeout, MAX_SECONDS)})
    except subprocess.TimeoutExpired as exc:
        raise UnknownSubmission("timeout; quarantine without retry") from exc
    if result.returncode != 0:
        raise UnknownSubmission(f"exit {result.returncode}; submission state unknown; quarantine without retry")
    return result

def integrate_fake(root: Path, db: Path, launcher: Callable[[dict], subprocess.CompletedProcess]):
    """Use audit48's persistent dispatch, receipt and unchanged scorer for offline rehearsal."""
    import sys
    audit48 = Path(__file__).resolve().parents[1] / "audit48_unified"
    sys.path.insert(0, str(audit48))
    import unified, dispatch
    unified.init(db)
    for name in ("work", "drop", "drops", "grades"): (root / name).mkdir(parents=True, exist_ok=True)
    key = dispatch.claim(db)
    if key is None: return {"status": "no_pending"}
    work, drop = root / "work" / key, root / "drop" / key
    work.mkdir(parents=True); drop.mkdir(parents=True)
    try:
        frozen = unified.verify_input(key, work)
        spec = task_spec(work, drop)
        spec["task_key"] = key
        result = run_offline(spec, launcher)
        if result.returncode: raise UnknownSubmission("nonzero exit")
        # Injection must produce exactly the receipt file; audit48 performs no-follow checks.
        sealed, digest = unified.receive(key, drop, root)
        grade = unified.score(key, sealed, root, digest)
        if grade["status"] == "graded": unified.commit_receipt(db, key, digest, root / "grades" / key)
        else: dispatch.interrupted(db, key)
        return {"status": "finished", "task": key, "input_sha256": frozen["sha"], "receipt": digest, "grade": grade}
    except UnknownSubmission:
        dispatch.interrupted(db, key)
        return {"status": "unknown", "task": key, "dispatches": 1, "retry": False}
    finally:
        import shutil
        shutil.rmtree(work, ignore_errors=True); shutil.rmtree(drop, ignore_errors=True)
