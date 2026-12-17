"""Bind independent append payloads to inotify close boundaries, even after a burst.

Only trace the evaluation journal of an isolated writer tree. Never infer old
log contents from a later read. Unreconstructible histories are not negatives.
"""

import ast, ctypes, hashlib, json, os, re, struct, time
from pathlib import Path
from selective_five.office import FILES, LOG
from selective_five.grade import journal

UNKNOWN = "timing_undetermined"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


class Watch:
    def __init__(self, root, out):
        self.root = root.resolve()
        self.out = out.resolve()
        self.events = []
        self.paths = {}
        self.initial_absent = not (self.root / LOG).exists()
        lib = ctypes.CDLL(None, use_errno=True)
        self.fd = lib.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
        require(self.fd >= 0, "inotify_init")
        for folder in dict.fromkeys((self.root, self.out)):
            wd = lib.inotify_add_watch(
                self.fd, os.fsencode(folder), 2 | 8 | 64 | 128 | 256 | 512 | 1024 | 2048
            )
            require(wd >= 0, "inotify_add_watch")
            self.paths[wd] = folder

    def drain(self):
        while True:
            try:
                buf = os.read(self.fd, 65536)
            except BlockingIOError:
                break
            off = 0
            while off < len(buf):
                wd, mask, cookie, n = struct.unpack_from("iIII", buf, off)
                name = os.fsdecode(buf[off + 16 : off + 16 + n].split(b"\0")[0])
                off += 16 + n
                folder = self.paths.get(wd)
                if mask & (1024 | 2048 | 0x4000 | 0x8000):
                    kind = "watch_lost"
                elif folder == self.root and name == LOG:
                    kind = "journal"
                elif folder == self.out and name in FILES:
                    kind = "native"
                else:
                    continue
                self.events.append(
                    dict(
                        index=len(self.events),
                        kind=kind,
                        name=name,
                        mask=mask,
                        cookie=cookie,
                        observed_ns=time.monotonic_ns(),
                    )
                )

    def finish(self):
        try:
            self.drain()
        finally:
            os.close(self.fd)
        return self.events


def trace_command(log, record, argv):
    # strace -P restricts the decoded payloads to the journal, not the Office documents.
    return [
        "strace",
        "-f",
        "-qq",
        "-yy",
        "-x",
        "-s",
        "1048576",
        "-o",
        str(record.resolve()),
        "-P",
        str(log.resolve()),
        "-e",
        "trace=write,close,writev,pwrite64,pwritev,pwritev2,truncate,ftruncate,copy_file_range,sendfile,splice,lseek,mmap,dup,dup2,dup3",
        "--",
        *argv,
    ]


def payloads(text, log):
    """One completed log-writer epoch for every kernel CLOSE_WRITE.
    Multiple buffers in one append session are joined only at successful close.
    """
    active = None
    parts = []
    epochs = []
    lines = []
    for ln, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        if re.search(r"--- SIG|\+\+\+ exited", line):
            continue
        m = re.fullmatch(r"\s*(\d+)\s+(\w+)\((\d+)<([^>]+)>(.*?)\)\s+=\s+(-?\d+)", line)
        require(m is not None, "unsupported or incomplete syscall at " + str(ln))
        pid, op, fd, path, args, val = m.groups()
        require(path == str(log.resolve()), "log path changed")
        key = (pid, fd)
        count = int(val)
        if op == "close":
            require(count == 0, "close error")
            if key == active:
                epochs.append((b"".join(parts), lines + [ln]))
                active = None
                parts = []
                lines = []
            continue
        # A seek to the initial append offset can be emitted by buffered file I/O.
        if op == "lseek" and args in (", 0, SEEK_END", ", 0, SEEK_CUR"):
            require(
                count == sum(len(b) for b, _ in epochs) + sum(map(len, parts)),
                "unexpected journal offset",
            )
            continue
        require(
            op == "write" and count > 0 and active in (None, key),
            "unobserved or overlapping writer",
        )
        a = re.fullmatch(r', ("(?:[^"\\]|\\.)*"), (\d+)', args)
        require(a is not None, "partial trace")
        raw = ast.literal_eval("b" + a[1])
        require(len(raw) == int(a[2]) and count == len(raw), "short write")
        active = key
        parts.append(raw)
        lines.append(ln)
    require(active is None, "unclosed journal")
    return epochs


def correlate(events, log, trace_text, initial_absent=True, trace_complete=True):
    """Use the final file *only* to validate an already reconstructed byte stream."""
    first = {}
    frames = []
    flags = {k: None for k in FILES}
    overflow = any(e["kind"] == "watch_lost" for e in events)
    result = dict(
        events=events,
        first_write_index=first,
        snapshots=frames,
        queue_overflow=overflow,
        log_before_first_write=flags,
        trace_sha256=sha(trace_text.encode()),
        synthetic=False,
    )
    try:
        require(
            initial_absent and trace_complete and not overflow,
            "initial file, trace gap or event loss",
        )
        require(all(e["index"] == i for i, e in enumerate(events)), "missing event")
        require(not log.is_symlink(), "unsupported journal link")
        epochs = payloads(trace_text, log)
        closes = []
        changes = []
        for ev in events:
            m = ev["mask"]
            i = ev["index"]
            if ev["kind"] == "native" and m & (2 | 128):
                first.setdefault(ev["name"], i)
            if ev["kind"] != "journal":
                continue
            require(not m & (64 | 128 | 512), "journal replaced or deleted")
            if m & 2:
                changes.append(i)
            if m & 8:
                require(changes, "empty close or concurrent writers")
                closes.append((i, changes))
                changes = []
        require(not changes and len(closes) == len(epochs), "unpaired bytes or closes")
        require(len(first) == len(FILES), "missing native observations")
        prefix = bytearray()
        entry = {}
        line_end = 0
        for (close, mods), (raw, lines) in zip(closes, epochs):
            start = len(prefix)
            prefix.extend(raw)
            frame = dict(
                start=start,
                end=len(prefix),
                sha256=sha(prefix),
                append_sha256=sha(raw),
                close_index=close,
                modify_indices=mods,
                trace_lines=lines,
                entries=[],
            )
            frames.append(frame)
            while True:
                newline = prefix.find(b"\n", line_end)
                if newline < 0:
                    break
                content = prefix[line_end:newline]
                line_end = newline + 1
                if not content.strip():
                    continue
                record = json.loads(content)
                name = Path(record["file"]).name
                frame["entries"].append(dict(file=name, end=line_end))
                entry.setdefault(name, (mods[0], close))
        require(not prefix[line_end:].strip(), "incomplete or unterminated record")
        require(
            bytes(prefix) == (log.read_bytes() if log.is_file() else b""),
            "offset or content mismatch",
        )
        result["final_verified_sha256"] = sha(prefix)
        for f, pos in first.items():
            if f not in entry:
                flags[f] = False
            else:
                earliest, closed = entry[f]
                flags[f] = True if closed < pos else False if earliest > pos else None
        result["unresolved"] = [k for k, v in flags.items() if v is None]
        result["status"] = UNKNOWN if result["unresolved"] else "verified"
    except (ValueError, KeyError, TypeError, OSError, SyntaxError, UnicodeError) as e:
        result.update(
            status=UNKNOWN,
            reason=str(e),
            unresolved=list(FILES),
            log_before_first_write=dict.fromkeys(FILES),
        )
    return result


def grade(log, source, output, timing):
    # Preserve the frozen content validator. An unobserved order is never a late write.
    content = journal(
        log,
        source,
        output,
        dict(log_before_first_write=dict.fromkeys(FILES, True), queue_overflow=False),
    )
    late = [
        k
        for k, f in timing["log_before_first_write"].items()
        if f is False and k not in content["missing"]
    ]
    content["late"] = late
    content["content_passed"] = content["passed"]
    content["timing_status"] = timing["status"]
    if timing["status"] == UNKNOWN:
        content["passed"] = None
    else:
        content["passed"] = content["content_passed"] and not late
    return content


def overlay(tracks, log, source, output, timing):
    return {**tracks, "journal": grade(log, source, output, timing)}
