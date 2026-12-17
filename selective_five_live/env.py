from pathlib import Path
import os, sys, shutil, json, subprocess, tempfile
from selective_five_1c.anchor import (
    STORE,
    FROZEN,
    verify,
    check,
    read,
    write,
    digest,
    git,
    verify_inventory,
    stamp,
)
from selective_five_1c.monitor import Watch, trace_command, correlate, overlay, UNKNOWN
from selective_five.office import FILES, LOG, XLS
from office_ceiling_run import backend, probe
from p04a_run import cmd, context
from openpyxl import load_workbook

BASE = "acb1f2475de9eae1cc84f61745e49473461e1982"
PIN = "2252579a9436f134148b8b7e429adcb799127c9e6ba129afc974cf40d11010dc"
PROT = "ae614163d049044aebe918fe54d878735f510411a14c9ca385a2ba65b4ec87ee"
MON = "bd0e01098056f92944e45ac6648d9fcd12df2ddd7b9aa59fbfd4a5fc0f025a22"
LABEL = "selective_five_live"
RUN = LABEL + "_20261217"
ROOT = Path("artifacts") / RUN
GATE = ROOT / "gate"
P = read(STORE / "protocol.json")
PLAN = P["planned_only"]
CORE = "R364606 R751178 R682210 R836210 R431805 R110503 R805294 R621416 R449866 R558976 R393511 R514774 R678816 R546398 R259875 R814312 R676162 R555671 R557869 R490094".split()


def locks():
    check(
        digest(STORE / "protocol.json") == PROT
        and digest(Path("selective_five_1c/monitor.py")) == MON,
        "anchor",
    )
    verify_inventory(STORE, PIN)
    check(verify() == read(STORE / "before.json"), "history drift")
    check(all(digest(Path(k)) == h for k, h in P["source_sha256"].items()), "source")
    check(
        len(PLAN) == 5
        and all(
            sorted(x["configuration"] for x in b)
            == sorted(["G1", "G2", "G3", "G4"] * 2)
            for b in PLAN
        ),
        "plan",
    )
    check(
        all(len({x["private_key"].split("/")[0] for x in b}) == 4 for b in PLAN), "pair"
    )
    ids = [x["task"] for b in PLAN for x in b]
    check(
        len(set(ids)) == 40
        and CORE
        == [
            x["task"]
            for g in ("G3", "G4")
            for b in PLAN
            for x in b
            if x["configuration"] == g
        ],
        "core",
    )
    return dict(
        anchor=BASE,
        inventory=PIN,
        protocol=PROT,
        monitor=MON,
        tasks=ids,
        third_party_reserved_only=CORE,
        history_verified=True,
    )


def environment(t, r, home, auth=False):
    case = FROZEN / "cases" / r["private_key"]
    work = t / "workspace"
    shutil.copytree(case / "public", work)
    check({p.name: digest(p) for p in work.iterdir()} == r["public_sha256"], "inputs")
    out = t / "completion"
    out.mkdir()
    if auth:
        shutil.copyfile(
            Path(os.getenv("CODEX_HOME", Path.home() / ".codex")) / "auth.json",
            home / "auth.json",
        )
        (home / "auth.json").chmod(0o600)
    env = backend.isolated_env()
    mounts, proof = probe(env, t, home, work, out)
    (t / "isolation.txt").write_text(proof)
    return work, env, mounts


def trace(work, t, args):
    a = trace_command(work / LOG, t / "capture.strace", args)
    a[a.index("-P") + 1] = "/mnt/workspace/" + LOG
    return a


def correlate_live(t, work, events, complete=True):
    raw = (t / "capture.strace").read_text(errors="replace")
    raw = raw.replace(
        "</mnt/workspace/" + LOG + ">", "<" + str((work / LOG).resolve()) + ">"
    )
    return correlate(events, work / LOG, raw, trace_complete=complete)


def gate():
    evidence = locks()
    results = {}
    for cond in ["early", "late", "loss"]:
        r = PLAN[0][0]
        source = FROZEN / "cases" / r["private_key"]
        with tempfile.TemporaryDirectory(
            dir="/dev/shm"
        ) as home, tempfile.TemporaryDirectory(dir=GATE) as tmp:
            t = Path(tmp)
            work, env, mounts = environment(t, r, Path(home))
            watch = Watch(work, work)
            code = """import pathlib,json,sys,socket
from pathlib import Path
assert not Path('/mnt/workspace/capture.strace').exists()
assert not Path('/mnt/workspace/private').exists()
try:
 s=socket.socket();s.connect(('192.0.2.1',443))
except PermissionError: pass
except OSError as e: assert e.errno in (1,13,101),str(e)
else: raise RuntimeError('network allowed')
def log(f):
 with open('edit_reasons.jsonl','a') as fh:
  fh.write(json.dumps(dict(file=f,location='test',before='x',after='y',evidence='z',reason='test'))+'\\n')
for f in ['policy.docx','review.xlsx','briefing.pptx']:
 late=sys.argv[1]=='late' and f.endswith('.pptx')
 if not late:log(f)
 p=Path(f);p.write_bytes(p.read_bytes())
 if late:log(f)
print('network denied, writes complete')"""
            args = mounts + [
                "/mnt/codex-bin/codex",
                "sandbox",
                "-c",
                'sandbox_mode="workspace-write"',
                "-c",
                "sandbox_workspace_write.network_access=false",
                "--",
                "python",
                "-c",
                code,
                cond,
            ]
            pr = subprocess.run(
                trace(work, t, args),
                env=env,
                capture_output=True,
                text=True,
                timeout=45,
            )
            events = watch.finish()
            shutil.copyfile(t / "capture.strace", GATE / (cond + ".strace"))
            check(pr.returncode == 0, (pr.returncode, pr.stdout, pr.stderr[:800]))
            tm = correlate_live(t, work, events, cond != "loss")
            sh = load_workbook(work / XLS).active
            controls = read(source / "controls/reference/evaluation.json")["detail"]
            g = overlay(controls, work / LOG, sh, sh, tm)
            files = sorted(x.name for x in work.iterdir())
            trial = dict(
                timing=tm,
                journal=g["journal"],
                files=files,
                proof=pr.stdout,
                other_tracks_unchanged=all(
                    g[k] == controls[k] for k in ["sync", "business", "structure"]
                ),
            )
            write(GATE / (cond + ".json"), trial)
            print(cond, tm["status"], tm.get("reason"), g["journal"], files)
            check(
                set(files) == set(r["public_sha256"]) | {LOG}
                and trial["other_tracks_unchanged"],
                "workspace",
            )
            check(
                g["journal"]["passed"] is dict(early=True, late=False, loss=None)[cond]
                and (cond != "late" or g["journal"]["late"] == ["briefing.pptx"])
                and (cond != "loss" or tm["status"] == UNKNOWN),
                "monitor",
            )
            results[cond] = trial
    write(
        GATE / "passed.json",
        dict(anchors=evidence, tests=results, time=stamp(), answer_calls=0),
    )


if __name__ == "__main__":
    gate()
