"""Run with Python in read-only mode. No external service or calculation engine."""

import sys, os, re, csv, json, io
from pathlib import Path
from collections import Counter

sys.dont_write_bytecode = True
if not __debug__:
    raise RuntimeError("Enable assertions")


def readonly(event, args):
    if event == "open":
        name, mode, flags = args
        if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
            raise PermissionError(event)
        if re.search(r"p217[^/]*(?:/.*)?\.xlsx$", str(name), re.I):
            raise PermissionError(event)
    if event in (
        "os.system",
        "os.remove",
        "os.rename",
        "os.mkdir",
        "os.rmdir",
        "os.chmod",
        "os.exec",
        "os.fork",
        "subprocess.Popen",
        "socket.connect",
        "socket.getaddrinfo",
    ):
        raise PermissionError(event)


sys.addaudithook(readonly)
from inventory_builder import D, build

files = build()
privacy = re.compile(
    r"(?:/(?:home|media|mnt|Users|root|tmp|var|opt)/|[a-z]:[\\/]|file:/{2}|[\w.+-]+@[\w.-]+\.[a-z]+|(?:sk-|gh[p]_|github[_]pat_|Bearer\s+)[\w-]{12,}|(?:api[_-]?key|password|token)\s*[:=]|orca_sess[i]on_id|ct[x]_[0-9a-f]{8})",
    re.I,
)
for k, v in files.items():
    assert (D / k).read_bytes() == v.encode(), k
    assert not privacy.search(v), k
assert {p.name for p in D.iterdir() if p.is_file()} == set(files) | {
    "inventory_builder.py",
    "verify_p232.py",
}
s = json.loads(files["reuse_summary.json"])
r = list(csv.DictReader(io.StringIO(files["workbook_reuse_matrix.csv"])))
assert Counter(x["pool"] for x in r) == dict(
    four=59, history=32, v10=17, csg=5, screen=13
)
assert all(
    re.fullmatch("[a-f0-9]{64}", x[k]) for x in r for k in ("sha256", "signature")
)
for k, d in s["overlap"].items():
    for key, val in d.items():
        assert (
            sorted(
                set.intersection(
                    *[{x[k] for x in r if x["pool"] == g} for g in key.split("+")]
                )
            )
            == val["keys"]
        )
assert (
    s["overlap"]["sha256"]["history+v10+csg"]["n"] == 2 and len(s["fully_paired"]) == 12
)
for m, d in s["legacy"].items():
    for i, a in enumerate("CKUH"):
        z = [x[m][i] for x in r if x["pool"] == "four" and x[m]]
        assert len(z) == d[a]["planned"] == d[a]["valid"] + d[a]["missing"]
        assert z.count("-") == d[a]["missing"] and z.count("1") == d[a]["passed"]
for pool, ms in s["aggregates"].items():
    for d in ms.values():
        assert (
            d["capacity"] == d["planned"] + d["unplanned"]
            and d["submitted"] + d["missing"] == d["planned"]
        )
for k, b in s["budgets"].items():
    assert b["total"] == b["Astra"] + b["Gemini"]
    for m in ["Astra", "Gemini"]:
        if "_" not in k:
            assert b[m] == 4 * int(k[1:])
        else:
            plan, scope = k.rsplit("_", 1)
            n = {"delta3": 9, "books14": 42, "packages17": 51}[scope]
            assert (
                b[m]
                == n
                - (0 if scope == "delta3" else len(s["credit"][m]))
                + {"A": 0, "B_U": 20, "B_CKUH": 80, "A+C5": 20, "A+C14": 56}[plan]
            )
assert s["new_calls"] == s["privacy_hits"] == 0
for p in Path("/proc").glob("[0-9]*"):
    if int(p.name) == os.getpid():
        continue
    try:
        cmd = (p / "cmdline").read_bytes().split(b"\0")
        cwd = (p / "cwd").resolve(strict=True)
        assert not (
            any(a.endswith(b"inventory_builder.py") for a in cmd)
            and (cwd == D or any(bytes(D) in a for a in cmd))
        )
        if cmd and Path(os.fsdecode(cmd[0])).name in (
            "soffice",
            "soffice.bin",
            "libreoffice",
            "agy",
            "gemini",
            "codex",
        ):
            assert cwd != D and not any(bytes(D) in a for a in cmd[1:] if len(a) < 1024)
    except (OSError, PermissionError):
        continue
print("ALL PASS | privacy_hits=0 | residual_processes=0 | new_calls=0")
