"""Fail-closed Codex task adapter; real service invocation is deliberately unavailable.

This module supplies the audit48 ledger/receipt/scoring seam and an offline injectable
runner. It never discovers, reads, mounts, or forwards credentials or service tools.
"""
from __future__ import annotations
import json, subprocess, time, os, hashlib, uuid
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
            "prompt": str(work / "prompt.txt"), "output": str(work / OUTPUT_NAME), "drop": str(drop / OUTPUT_NAME),
            "timeout_seconds": MAX_SECONDS,
            "network": "disabled", "credentials": "absent", "tools": "none"}

def documented_command(work: Path, last_message: Path, binary: str = "/codex", thread_id: str | None = None) -> list[str]:
    """Build persistent CLI invocation; workbook delivery stays in writable workspace."""
    base = [binary, "exec"]
    if thread_id:
        if not valid_thread_id(thread_id): raise UnsafeConfiguration("invalid persisted thread id")
        return base + ["resume", thread_id, "--output-last-message", str(last_message)]
    return base + ["--ignore-user-config", "--sandbox", "workspace-write", "--cd", str(work),
                   "--output-last-message", str(last_message), "-"]

def valid_thread_id(value: str) -> bool:
    try: uuid.UUID(value); return True
    except (ValueError, TypeError, AttributeError): return False

def bind_session(path: Path, *, task_key: str, task_sha256: str, prompt_sha256: str, thread_id: str, state: str = "running") -> dict:
    """Atomically persist identity and immutable task/prompt binding, never credentials."""
    if not valid_thread_id(thread_id): raise UnsafeConfiguration("missing or invalid thread id")
    row={"task_key":task_key,"task_sha256":task_sha256,"prompt_sha256":prompt_sha256,"thread_id":thread_id,"state":state,"updated_at":time.time()}
    path.parent.mkdir(parents=True,exist_ok=True); tmp=path.with_suffix(path.suffix+".new")
    with tmp.open("w") as f: json.dump(row,f,sort_keys=True); f.flush(); os.fsync(f.fileno())
    os.replace(tmp,path)
    fd=os.open(path.parent,os.O_DIRECTORY); os.fsync(fd); os.close(fd)
    return row

def resume_command(path: Path, *, task_key: str, task_sha256: str, prompt_sha256: str, work: Path, last_message: Path, binary: str = "/codex") -> list[str]:
    """Resume only an interrupted, hash-matching, explicitly identified same thread."""
    try: row=json.loads(path.read_text())
    except Exception as exc: raise UnknownSubmission("session binding unavailable; refuse resend") from exc
    if (row.get("task_key"),row.get("task_sha256"),row.get("prompt_sha256")) != (task_key,task_sha256,prompt_sha256):
        raise UnknownSubmission("task/prompt binding mismatch; refuse resume and resend")
    if row.get("state") not in ("running","interrupted") or not valid_thread_id(row.get("thread_id")):
        raise UnknownSubmission("thread identity/state unproven; refuse resend")
    return documented_command(work,last_message,binary,row["thread_id"])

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
        events=[]
        for line in result.stdout.decode(errors="replace").splitlines():
            try: events.append(json.loads(line))
            except Exception: pass
        tids=[e.get("thread_id") for e in events if e.get("type")=="thread.started" and e.get("thread_id")]
        if len(tids)!=1: raise UnknownSubmission("thread id missing/ambiguous; quarantine without retry")
        attempt=root/"attempt_1"; attempt.mkdir(parents=True,exist_ok=True)
        bind_session(attempt/"session.json",task_key=key,task_sha256=frozen["sha"],prompt_sha256=frozen["prompt_sha"],thread_id=tids[0],state="running")
        if result.returncode: raise UnknownSubmission("nonzero exit")
        # Model-facing output.xlsx is in the writable task workspace; host snapshots it to the closed drop.
        import shutil
        submitted=Path(spec["output"])
        if not submitted.is_file() or submitted.is_symlink(): raise UnknownSubmission("required workbook missing or unsafe")
        shutil.copyfile(submitted, Path(spec["drop"]))
        sealed, digest = unified.receive(key, drop, root)
        grade = unified.score(key, sealed, root, digest)
        if grade["status"] == "graded":
            unified.commit_receipt(db, key, digest, root / "grades" / key)
            bind_session(attempt/"session.json",task_key=key,task_sha256=frozen["sha"],prompt_sha256=frozen["prompt_sha"],thread_id=tids[0],state="completed")
        else: dispatch.interrupted(db, key)
        return {"status": "finished", "task": key, "input_sha256": frozen["sha"], "receipt": digest, "grade": grade}
    except UnknownSubmission:
        dispatch.interrupted(db, key)
        return {"status": "unknown", "task": key, "dispatches": 1, "retry": False}
    finally:
        import shutil
        shutil.rmtree(work, ignore_errors=True); shutil.rmtree(drop, ignore_errors=True)
