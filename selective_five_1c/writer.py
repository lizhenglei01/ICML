"""Local I/O fixture. Contains no judgement logic, oracle or trace controls."""

from pathlib import Path
import sys, os, json

root, src, sub, cond, mode = sys.argv[1:]
root = Path(root)
src = Path(src)
dest = root / sub
log = "edit_reasons.jsonl"


def emit(path, body, mode="wb"):
    with path.open(mode) as f:
        f.write(body)
        f.flush()
        os.fsync(f.fileno())


def sync():
    if mode == "step":
        print("barrier", flush=True)
        if sys.stdin.readline() != "ok\n":
            raise SystemExit(2)


def entries(name):
    records = [
        x
        for x in (src / log).read_bytes().splitlines(keepends=True)
        if json.loads(x)["file"] == name
    ]
    emit(root / log, b"".join(records), "ab")
    sync()


for name in ("policy.docx", "review.xlsx", "briefing.pptx"):
    lag = cond == "all_late" or (name == "briefing.pptx" and cond == "late")
    if not lag and cond != "missing":
        entries(name)
    path = dest / name
    data = (src / sub / name).read_bytes()
    if cond == "atomic":
        tmp = dest / ".native-temp"
        emit(tmp, data)
        tmp.replace(path)
    else:
        emit(path, data)
    sync()
    if lag:
        entries(name)
