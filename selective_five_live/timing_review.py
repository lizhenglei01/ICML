"""Supplementary I/O evidence only. Never update the 1c monitor or its verdicts."""

import re, json, ast
from pathlib import Path
from selective_five_1c.monitor import sha, require, UNKNOWN
from .env import LOG, FILES, read, write, digest, ROOT, PLAN


def align(raw, ev, log):
    # Strict bijection: an event per write, successful full writes only, one writer
    # at a time. No assumptions about line buffering or close as durability.
    require(not any(e["kind"] == "watch_lost" for e in ev), "event loss")
    require(all(i == e["index"] for i, e in enumerate(ev)), "gap")
    journal = [e for e in ev if e["kind"] == "journal"]
    require(all(e["mask"] in [256, 2, 8] for e in journal), "journal replaced")
    require(sum(e["mask"] == 256 for e in journal) == 1, "creation boundary")
    ops = []
    writer = None
    killed = []
    terminal = []
    skips = []
    for n, line in enumerate(raw.splitlines(), 1):
        if not line.strip() or " --- SIGCHLD " in line:
            continue
        if re.fullmatch(r"\d+\s+\+\+\+ killed by SIGKILL \+\+\+", line):
            killed.append(line.split()[0])
            skips.append(n)
            continue
        if re.fullmatch(r"\d+\s+\?{4}\( <unfinished \.\.\.>", line):
            terminal.append((n, line.split()[0]))
            continue
        m = re.fullmatch(
            r"(\d+)\s+(\w+)\((\d+)</mnt/workspace/edit_reasons.jsonl>(.*?)\)\s+=\s+(\d+)",
            line,
        )
        require(m is not None, "unclassified syscall " + str(n))
        pid, name, fd, args, size = m.groups()
        key = (pid, fd)
        if name == "lseek" and args in (", 0, SEEK_CUR", ", 0, SEEK_END"):
            skips.append(n)
            continue
        if name == "close" and size == "0":
            if key == writer:
                ops.append((8, n, b""))
                writer = None
            else:
                skips.append(n)
            continue
        require(
            name == "write" and writer in (None, key),
            "unsupported mutation or concurrent writers",
        )
        a = re.fullmatch(r', ("(?:[^"\\]|\\.)*"), (\d+)', args)
        require(a is not None, "truncated trace")
        payload = ast.literal_eval("b" + a[1])
        require(len(payload) == int(a[2]) == int(size) > 0, "short write")
        writer = key
        ops.append((2, n, payload))
    require(ops and writer is None, "incomplete writer")
    require(
        all(i > ops[-1][1] and pid in killed for i, pid in terminal),
        "unresolved process event",
    )
    actions = [e for e in journal if e["mask"] != 256]
    require(
        [e["mask"] for e in actions] == [x[0] for x in ops],
        "no unique write-to-event mapping",
    )
    buf = bytearray()
    entries = {}
    offset = 0
    bounds = []
    for (mask, line, b), e in zip(ops, actions):
        if mask != 2:
            continue
        start = len(buf)
        buf.extend(b)
        while (nl := buf.find(b"\n", offset)) >= 0:
            s = buf[offset:nl]
            offset = nl + 1
            if s.strip():
                entries.setdefault(Path(json.loads(s)["file"]).name, e["index"])
        bounds.append(
            dict(
                syscall_line=line,
                event_index=e["index"],
                start=start,
                end=len(buf),
                prefix_sha256=sha(buf),
            )
        )
    require(
        not buf[offset:].strip()
        and not log.is_symlink()
        and log.read_bytes() == bytes(buf),
        "incomplete or different stream",
    )
    first = {}
    for e in ev:
        if e["kind"] == "native" and e["mask"] & (2 | 128):
            first.setdefault(e["name"], e["index"])
    require(set(first) == set(FILES), "missing first writes")
    flags = {k: k in entries and entries[k] < first[k] for k in FILES}
    return dict(
        status="matched_byte_events",
        flags=flags,
        first_native=first,
        first_complete_line=entries,
        bounds=bounds,
        excluded_nonwrite_lines=skips,
        terminal_process_markers=terminal,
    )


def audit(t):
    ev = read(t / "evaluation.json")
    if (t / "timing_review.json").exists():
        return
    raw = (t / "capture.strace").read_text()
    original = ev["reviewed"]["tracks"]["journal"]
    out = dict(
        separate_post_hoc=True,
        source_sha256=digest(t / "capture.strace"),
        original=original,
    )
    try:
        require(
            ev["selection"]["selected"] == "." and ev["reviewed"]["status"] == "graded",
            "not root",
        )
        extra = align(raw, read(t / "observed.json"), t / "first_delivery" / LOG)
        corrected = ev["reviewed"]["detail"]["journal"]["content_passed"] and all(
            extra["flags"].values()
        )
        out.update(evidence=extra, diagnostic=corrected)
    except Exception as e:
        out.update(diagnostic=None, status=UNKNOWN, reason=str(e))
    write(t / "timing_review.json", out)


if __name__ == "__main__":
    for f in (ROOT / "trials").glob("*/evaluation.json"):
        audit(f.parent)
