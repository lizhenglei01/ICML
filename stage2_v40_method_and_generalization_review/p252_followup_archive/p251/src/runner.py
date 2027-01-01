"""One fresh bwrap namespace per attempt. Only the explicit live action can spend slots."""

import argparse, fcntl, json, os, shutil, signal, subprocess as sp, sys, tempfile, time
from pathlib import Path
from contextlib import contextmanager
HOST_HOME = Path.home().resolve()  # foundation rewrites HOME on import.
U=Path(__file__).resolve().parent
B=next(U.parent.glob("p242_*/unified_v4"))
sys.path.insert(0,str(B))
from unified_pipeline import Recalc, judge, load, source, H, v, save

MODELS = {"codex": "gpt-6.3-astra", "agy": "gemini-4-neon-high"}
PROMPT = (
    "Work only in /tmp/work. Read TASK.md and perform the assignment on input.xlsx. "
    "Use local spreadsheet tools only. Do not delegate or use external services. "
    "Keep both files intact. Save your answer as output.xlsx here."
)
FILES = ["input.xlsx", "TASK.md"]


def args_for(b):
    if b == "codex":
        return [
            "exec",
            "--ephemeral",
            "--skip-git-repo-check",
            "--ignore-user-config",
            "--json",
            "-s",
            "workspace-write",
            "-m",
            MODELS[b],
            "-c",
            'model_reasoning_effort="high"',
            "-c",
            "features.multi_agent=false",
            PROMPT,
        ]
    return [
        "--no-server",
        "--disable-slash-commands",
        "--model",
        MODELS[b],
        "--effort",
        "high",
        "--dangerously-skip-permissions",
        "--log-file",
        "/tmp/session.log",
        "-p",
        PROMPT,
    ]


FAKE = """#!/usr/bin/python3 -I
import os,sys
from pathlib import Path
assert set(os.listdir())=={'TASK.md','input.xlsx'}
assert not any(Path(p).exists() for p in ['/media','/mnt','/tmp/private','/tmp/manifest.json','/tmp/isolated','/REDACTED_HOST_HOME'])
assert Path('TASK.md').read_text() and Path('input.xlsx').read_bytes()[:2]==b'PK'
print('two files only; project hidden;',sys.argv[1:-1])
print('mock stderr',file=sys.stderr)
data=sys.stdin.buffer.read()
if data==b'link':Path('output.xlsx').symlink_to('input.xlsx')
elif data==b'error':sys.exit(17)
elif data==b'timeout':__import__('time').sleep(10)
elif data:Path('output.xlsx').write_bytes(data)
"""


@contextmanager
def box(tmp, b, mode):
    raise RuntimeError("Local sandbox and authentication setup omitted")

def reserve(b, key, base=U / "live_slots"):
    folder = base / b
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if sum(x.is_dir() for x in folder.iterdir()) >= 9:
            raise RuntimeError("slot limit")
        d = folder / key
        d.mkdir()
        return d


def run(root, a, b, *, fake, dest=None, j=None, timeout=900):
    m = load(root / "manifest.json")
    assert a in m["sha"]
    src = source(root, m, a)
    tag = load(root / "private/engine.json")["source"]
    assert len(tag) == 64 and all(c in "0123456789abcdef" for c in tag)
    live = fake is None
    if live:

        verify()
        if root not in [PACK / t for t in IDS] or a not in ARMS or b not in MODELS:
            raise ValueError("outside frozen schedule")
        dest = reserve(b, tag + "_" + a)
    else:
        dest.mkdir(parents=True)
    row = dict(
        case=tag[:5],
        arm=a,
        backend=b,
        model=MODELS[b],
        live=live,
        argv=args_for(b),
        input_sha=m["sha"][a][0],
        task_sha=m["sha"][a][1],
        exit_code=None,
        output_sha=None,
        dynamic="ungraded",
        reason="startup",
        started=time.time(),
    )

    def record():
        p = dest / "record.tmp"
        p.write_text(json.dumps(row, indent=2, ensure_ascii=False))
        p.replace(dest / "record.json")

    record()
    try:
        with tempfile.TemporaryDirectory(dir="/tmp") as td:
            tmp = Path(td)
            w = tmp / "work"
            w.mkdir()
            for n in FILES:
                shutil.copyfile(root / "isolated" / a / n, w / n)
            assert [H(w / n) for n in FILES] == m["sha"][a]
            with box(tmp, b, "live" if live else "fake") as (cmd, env), (
                dest / "stdout"
            ).open("wb") as out, (dest / "stderr").open("wb") as err:
                start = time.monotonic()
                p = sp.Popen(
                    cmd + row["argv"],
                    env=env,
                    cwd=w,
                    start_new_session=True,
                    stdin=sp.DEVNULL if live else sp.PIPE,
                    stdout=out,
                    stderr=err,
                )
                try:
                    p.communicate(fake, timeout=timeout)
                except sp.TimeoutExpired:
                    os.killpg(p.pid, signal.SIGKILL)
                    p.communicate()
                    row["reason"] = "timeout"
                row.update(exit_code=p.returncode, elapsed=time.monotonic() - start)
            ans = w / "output.xlsx"
            if (
                ans.is_file()
                and not ans.is_symlink()
                and ans.stat().st_nlink == 1
                and 0 < ans.stat().st_size <= 128 * 1024**2
            ):
                shutil.copyfile(ans, dest / "output.xlsx")
                row["output_sha"] = H(dest / "output.xlsx")
            if row["reason"] == "timeout":
                return row
            if [H(w / n) for n in FILES] != m["sha"][a]:
                row["reason"] = "tamper"
                return row
            if not row["output_sha"]:
                row["reason"] = "cli_error" if p.returncode else "missing_or_unsafe"
                return row
        row["reason"] = "grading"
        record()
        raw = (dest / "output.xlsx").read_bytes()
        if j is None:
            with Recalc() as lo:
                row.update(judge(root, lo).assess(src, raw, a))
        else:
            row.update(j.assess(src, raw, a))
    except Exception as exc:
        row.update(reason="harness_error", error=repr(exc))
    finally:
        record()
    return row


IDS=['9b908','5abb3','28df3']
ARMS=['U0','U1','U2']
PACK=U/'pack'
def verify():
    sp.run(['sha256sum','--quiet','-c','SHA256SUMS'],cwd=U,check=True)
def dry():
    with Recalc() as lo:
        for t in IDS:
            root=PACK/t
            j=judge(root,lo)
            assert len(j.valid)==4 and j.moving==len(j.ts),(j.valid,j.moving)
            for a in ARMS:
                for b in MODELS:
                    data=(root/('private/'+a+'.xlsx') if b=='codex' else root/'isolated'/a/'input.xlsx').read_bytes()
                    r=run(root,a,b,fake=data,dest=U/'mock'/b/(t+a),j=j,timeout=25)
                    print(t,a,b,r['reason'],r.get('error',''),flush=True)
                    assert r['exit_code']==0 and r['reason']==('equivalent' if b=='codex' else 'private' if a=='U0' else 'current')
if __name__=='__main__' and sys.argv[1]=='dry':dry()
