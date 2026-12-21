"""Offline-safe common launcher for the v34 cross-model benchmark.

The caller supplies the outer bwrap argv. The adapter never constructs or
weakens the sandbox, and runs each backend beneath that same prefix.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence


@dataclass(frozen=True)
class Backend:
    model_id: str
    kind: str
    model: str
    effort: str = "high"


BACKENDS = {
    "gpt-6-luna": Backend("gpt-6-luna", "codex", "gpt-6-luna"),
    "gpt-6.3-astra": Backend("gpt-6.3-astra", "codex", "gpt-6.3-astra"),
    "gemini-4": Backend("gemini-4", "agy", "gemini-4"),
}


def command_for(backend: Backend, prompt: str = "", codex_bin: str = "codex", agy_bin: str = "agy") -> list[str]:
    if backend.kind == "codex":
        return [codex_bin, "exec", "--model", backend.model, "-c",
                f"model_reasoning_effort={backend.effort}", "--json", "-"]
    if backend.kind == "agy":
        return [agy_bin, "--print", "--model", backend.model, "--effort",
                backend.effort, "--output-format", "json"]
    raise ValueError(f"unsupported backend kind: {backend.kind}")


def run(model_id: str, prompt: str, *, sandbox_argv: Sequence[str],
        log_dir: str | Path, timeout: float = 600,
        ledger_path: str | Path | None = None, codex_bin: str = "codex",
        agy_bin: str = "agy") -> dict:
    """Run once; duplicate (model_id, prompt) keys are refused, never resent."""
    if model_id not in BACKENDS:
        raise ValueError(f"unknown model_id: {model_id}")
    if not sandbox_argv:
        raise ValueError("sandbox_argv must be the shared outer bwrap command")
    backend = BACKENDS[model_id]
    key = hashlib.sha256((model_id + "\0" + prompt).encode()).hexdigest()
    log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    ledger = Path(ledger_path) if ledger_path else log_dir / "dispatch_ledger.jsonl"
    # O_APPEND + flock serializes ledger check/claim across concurrent launchers.
    import fcntl
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with ledger.open("a+", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        entries = [json.loads(line) for line in f if line.strip()]
        if any(e.get("key") == key for e in entries):
            raise RuntimeError(f"duplicate dispatch refused for {model_id} key={key}")
        f.seek(0, os.SEEK_END)
        f.write(json.dumps({"key": key, "model_id": model_id, "state": "claimed"}) + "\n")
        f.flush()
        os.fsync(f.fileno())
    stamp = f"{time.time_ns()}-{key[:12]}"
    session_path = log_dir / f"{model_id}-{stamp}.session.jsonl"
    rollout_path = log_dir / f"{model_id}-{stamp}.rollout.txt"
    started = time.time()
    cmd = [*sandbox_argv, *command_for(backend, prompt, codex_bin, agy_bin)]
    status = "ok"
    try:
        proc = subprocess.run(cmd, input=prompt, text=True, capture_output=True,
                              timeout=timeout, check=False)
        code = proc.returncode
        stdout, stderr = proc.stdout, proc.stderr
        if code != 0:
            status = "nonzero_exit"
    except subprocess.TimeoutExpired as e:
        code, stdout, stderr, status = 124, e.stdout or "", e.stderr or "", "timeout"
        if isinstance(stdout, bytes): stdout = stdout.decode(errors="replace")
        if isinstance(stderr, bytes): stderr = stderr.decode(errors="replace")
    rollout_path.write_text(stdout, encoding="utf-8")
    record = {"model_id": model_id, "status": status, "exit_code": code,
              "duration_seconds": round(time.time()-started, 3), "key": key,
              "rollout_path": str(rollout_path), "session_path": str(session_path),
              "stderr": stderr}
    session_path.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
    return record
