"""Read-only Linux review bundle checks. Never import the archived engines."""
import ast
import csv
import hashlib
import json
import os
from pathlib import Path
import re

root = Path(__file__).resolve().parent
def check(ok, detail):
    if not ok:
        raise SystemExit(f"FAIL {detail}")

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read(name):
    return json.loads((root/name).read_text(encoding="utf8"))

def rows(name):
    with (root/name).open(encoding="utf8", newline="") as stream:
        return list(csv.DictReader(stream))

private = re.compile(
    r"(?i)/(?:home|media|mnt|Users)/|file:[/]{3}|[a-z]:[\\/]+Users|"
    r"(?<![\w.+%-])[\w.+%-]{1,128}@[\w.-]+\.[a-z]{2,}|gh[pousr]_|github[_]pat_|"
    r"sk[-][a-z0-9_-]{12,}|AIza[\w-]{30,}|AKIA[A-Z0-9]{16}|"
    r"bearer\s+[\w.-]{10,}|(?:api[_-]?key|pass[w]ord|access_token)\s*[:=]\W{0,7}[\w.-]{8,}|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY|l[z]l")
meta = read("integrity.json")
check(meta["new_calls"] == 0, "calls")
found = {}
size = 0
for path in root.rglob("*"):
    rel = path.relative_to(root).as_posix()
    check(not path.is_symlink() and not private.search(rel), "path")
    if path.is_dir():
        continue
    check(path.is_file() and path.suffix in {".csv",".py",".md",".json"}, rel)
    data = path.read_bytes()
    size += len(data)
    text = data.decode("utf8")
    check("\0" not in text and not private.search(text), rel)
    if path.suffix == ".py":
        ast.parse(text)
    if path.suffix == ".json":
        json.loads(text)
    if rel != "integrity.json":
        found[rel] = digest(path)
check(found == meta["sha256"] and len(found) == 66 and size < 15*1024**2, "inventory")
a = "anatomy_and_corpora/"
r = "reports_and_ledgers/"
for p,n in [(214,33),(217,46)]:
    lock = read(f"{a}p{p}/holdout_lock.json")
    check(len(set(lock["blind"].values())) == n and lock["new_calls"] == 0, p)
check(not lock["development"] and digest(root/a/"p217/holdout_lock.json") in
      (root/r/"p220_report.md").read_text(encoding="utf8"), "wave 2")
check(len(read(a+"p214/dev_slice_20pct.json")) == 8, "dev")
table = rows("master_tables_v26.csv")
one,two,three,four = [[x for x in table if x["table"] == str(i)] for i in range(1,5)]
check(list(map(len,(one,two,three,four))) == [42,18,60,6], "tables")
def compare(master, source):
    check(len(master)==len(source) and all(
        all(x[k]==v for k,v in y.items()) for x,y in zip(master,source)), "source mismatch")
compare(two,[x for x in rows(r+"p218/cross_vendor_table.csv") if "(4)" not in x["scope"]])
compare(four,[x for x in rows(r+"p221/p221_slots.csv") if x["part"]=="A"])
check(sum(int(x["paired"]) for x in two)==17 and all(x["target_4env_pass"]=="1" for x in four), "pairs")
for vendor,source,p,total in [("Astra High","p221/astra_3way_table.csv",219,351),
                              ("Gemini Neon High","p216/comparison_blind_v3_v41.csv",216,259)]:
    subset = [x for x in three if x["vendor"]==vendor]
    compare(subset,rows(r+source))
    gate = rows(r+f"p{p}/p{p}_slots.csv")
    check(len(gate)==10 and sum(int(x["candidate_edits"]) for x in gate)==total and
          all(x["rolled_back"]=="0" for x in gate), "gate")
common = [x for x in three if x["common_both"]=="1"]
check(len(common)==48 and all(x["status"]=="submitted" for x in common), "common")
proc = Path("/proc")
check(proc.is_dir(), "Linux procfs required")
for pid in proc.glob("[0-9]*"):
    if int(pid.name)==os.getpid():
        continue
    try:
        args = (pid/"cmdline").read_bytes().decode(errors="replace").split("\0")
        cwd = (pid/"cwd").resolve(strict=True)
    except (OSError, RuntimeError):
        continue
    if Path(args[0]).name.startswith(("python","soffice","oosplash","agy","gemini","codex","node")):
        check(root not in (cwd,*cwd.parents) and not any(root.name in s for s in args[1:]), "residual worker")
print(f"ALL PASS | files={len(found)+1} bytes={size} workbooks=0 privacy_hits=0 residual_processes=0 new_calls=0")
