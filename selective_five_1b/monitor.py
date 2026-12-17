"""Real filesystem probes. Capture which file's entry has actually been closed before the native write."""

from pathlib import Path
import ctypes, json, os, struct, time
from .config import check
from selective_five.office import FILES, LOG
from research_archive import digest


class Trace:
    # One inotify queue for both an optional subfolder and the working root.
    # The harness drains after each I/O barrier; no polling timestamps are compared.
    def __init__(self, root, out):
        self.root = root
        self.events = []
        self.entries = {}
        self.first = {}
        self.overflow = False
        lib = ctypes.CDLL(None, use_errno=True)
        self.fd = lib.inotify_init1(os.O_CLOEXEC | os.O_NONBLOCK)
        check(self.fd >= 0, "inotify unavailable")
        self.dirs = {}
        for d in dict.fromkeys([root, out]):
            wd = lib.inotify_add_watch(self.fd, os.fsencode(d), 2 | 8 | 128)
            check(wd >= 0, "watch unavailable")
            self.dirs[wd] = d
        self.out = out

    def drain(self):
        while True:
            try:
                packet = os.read(self.fd, 65536)
            except BlockingIOError:
                break
            p = 0
            while p < len(packet):
                wd, mask, cookie, n = struct.unpack_from("iIII", packet, p)
                name = os.fsdecode(packet[p + 16 : p + 16 + n].split(b"\x00")[0])
                p += 16 + n
                if mask & 0x4000:
                    self.overflow = True
                    continue
                if name not in (*FILES, LOG):
                    continue
                path = self.dirs[wd] / name
                index = len(self.events)
                e = dict(
                    order=index,
                    path=str(path.relative_to(self.root)),
                    mask=mask,
                    observed_ns=time.monotonic_ns(),
                )
                if path == self.root / LOG and mask & (8 | 128):
                    e["sha256"] = digest(path)
                    e["declared_files"] = []
                    for line in path.read_text().splitlines():
                        item = json.loads(line)
                        target = Path(item["file"]).name
                        self.entries.setdefault(target, index)
                        e["declared_files"].append(target)
                if name in FILES and self.dirs[wd] == self.out and mask & (2 | 128):
                    self.first.setdefault(name, index)
                self.events.append(e)

    def finish(self):
        try:
            self.drain()
        finally:
            os.close(self.fd)
        check(not self.overflow and self.first.keys() == set(FILES), "incomplete trace")
        return dict(
            source="Linux inotify, ordered CLOSE_WRITE of per-file log entry vs first MODIFY or MOVED_TO",
            synthetic=False,
            queue_overflow=self.overflow,
            first_write_index=self.first,
            first_log_close_by_file=self.entries,
            log_before_first_write={
                f: f in self.entries and self.entries[f] < i
                for f, i in self.first.items()
            },
            events=self.events,
        )


def commit(path, raw, mode="wb"):
    with path.open(mode) as fp:
        fp.write(raw)
        fp.flush()
        os.fsync(fp.fileno())


def replay(staged, root, out, condition):
    log = staged / LOG
    records = [json.loads(line) for line in log.read_text().splitlines()]
    folder = staged / "交件" if (staged / "交件").is_dir() else staged
    trace = Trace(root, out)

    def log_file(name):
        commit(
            root / LOG,
            "".join(
                json.dumps(x, ensure_ascii=False) + "\n"
                for x in records
                if x["file"] == name
            ).encode(),
            "ab",
        )
        trace.drain()

    late = condition in ["late", "all_late"]
    for name in FILES:
        lag = late and (name == FILES[-1] or condition == "all_late")
        if not lag and condition != "missing":
            log_file(name)
        if condition == "atomic":
            tmp = out / ".work"
            commit(tmp, (folder / name).read_bytes())
            tmp.replace(out / name)
        else:
            commit(out / name, (folder / name).read_bytes())
        trace.drain()
        check(digest(folder / name) == digest(out / name), "copy")
        if lag:
            log_file(name)
    t = trace.finish()
    check(
        t["log_before_first_write"]
        == {
            f: condition not in ["all_late", "missing"]
            and (condition != "late" or f != FILES[-1])
            for f in FILES
        },
        condition,
    )
    return t
