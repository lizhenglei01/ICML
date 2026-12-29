"""Read-only release preflight. Validate both archive and standalone projections."""

import sys, os, re, json, hashlib, ast
from pathlib import Path

assert __debug__
sys.dont_write_bytecode = True
D = Path(__file__).resolve().parent


def protect(event, args):
    if event.startswith(
        (
            "socket.",
            "subprocess.",
            "os.exec",
            "os.spawn",
            "os.system",
            "os.fork",
            "os.posix_spawn",
            "os.remove",
            "os.rename",
            "os.mkdir",
            "os.chmod",
            "os.rmdir",
            "os.link",
            "os.symlink",
            "os.truncate",
        )
    ):
        raise RuntimeError(event)
    if event == "open" and args[2] & (
        os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
    ):
        raise RuntimeError(event)


sys.addaudithook(protect)
import build_v14_summary as b

assert b.D == D
deny = re.compile(
    "(?i)l[z]l|/(?:home|media|mnt|users|opt|root|usr|var|tmp|private|volumes|data|srv)/|[a-z]:\\\\|https?://|[\\w.+-]+@[\\w.-]+\\.[a-z]{2,}|(?:un)?blind[_-]?key|sk-[\\w-]{15,}|gh[pousr]_[\\w-]{20,}|github_p[a]t_|AIza[\\w-]{30,}|AKIA[A-Z0-9]{16}|api[_-]?key|bearer\\s+\\S+|B[E]GIN .*PRIVATE KEY|os\\.environ|getenv\\(|\\$\\{?[A-Z_]{3,}|\\.x[l]s[xm]?\\b|\\.doc[x]\\b|\\.zi[p]\\b|privat[e]/|/wor[k]/|eyJ[\\w-]{24,}\\.|abs[P]ath|lizhengle[i]|file:/{2}|[a-z]:/[U]sers/|msg_[0-9a-f]{10,}|/sna[p]/|/ru[n]/|/et[c]/|/pro[c]\\b|(?:token|password|secret)[\\x22' ]*[:=]\\s*[\\x22']?[a-z0-9_+./-]{12,}"
)
manifest = (D / "v14_stage_manifest.txt").read_text().splitlines()
assert len(set(manifest)) == len(manifest)
archive = D.parent.name != b.PREFIX.rstrip("/")
record = D.parent / ".v14_remote.json"
if archive:
    review = (D.parent / json.loads(record.read_text())["review"]).resolve()
else:
    review = D.parent
git = review.parent / ".git"
if git.is_file():
    git = Path(git.read_text().strip().removeprefix("gitdir: "))
if not archive:
    record = git / "v14_remote.json"
if archive or record.is_file():
    receipt = json.loads(record.read_text())
    assert receipt["ref"] == "refs/heads/stage2-v26-review"
    assert re.fullmatch("[a-f0-9]{40}", receipt["head"])
    assert receipt["head"] == receipt["remote_head"] == (git / "HEAD").read_text().strip()
    assert receipt["manifest"] == b.sha(D / "v14_stage_manifest.txt")
    assert receipt["checksums"] == b.sha(D / "SHA256SUMS_v14")
    print("Verified recorded remote HEAD", receipt["head"])
files = {v.removeprefix(b.PREFIX) for v in manifest}
assert manifest == [b.PREFIX + v for v in sorted(files)]
assert files == set(b.EXTRA) | {D.name + "/" + p.name for p in D.iterdir() if p.is_file()}
hits = []
for name in sorted(files):
    p = review / name
    assert p.resolve() == p and p.is_file() and p.parent.parent == review
    if p.parent.name == D.name:
        assert p.read_bytes() == (D / p.name).read_bytes()
    text = p.read_text(encoding="utf8")
    if p.suffix == ".py":
        ast.parse(text)
    if p.suffix == ".json":
        json.loads(text)
    for i, line in enumerate([name] + text.splitlines()):
        if deny.search(line):
            hits.append((p.name, i))
assert not hits, hits[:20]
for line in (D / "SHA256SUMS_v14").read_text().splitlines():
    h, k = line.split("  ")
    assert k.startswith("../") and k[3:] in files and b.sha(review / k[3:]) == h
d = b.load()
assert d == json.loads(b.E.read_text())
for k, v in b.outputs(d).items():
    assert (D / k).read_bytes() == v.encode(), k
s = json.loads((D / "v14_summary_tables.json").read_text())
assert s["new_calls"] == 0 and sum(s["excluded"]) + s["funnel"][-1] == len(d["76"])
assert len(d["89"]) == 2 * len(b.books(d["89"], "book"))
assert len(d["104"]) == len(d["98b"]) + len(d["98g"])
for family in ("A", "B", "union"):
    x, y, z = s["gate"][family]
    assert x >= y >= z
residual = []
for p in Path("/" + "proc").glob("[0-9]*"):
    if int(p.name) == os.getpid():
        continue
    try:
        cmd = (p / "cmdline").read_bytes().split(b"\0")
        if (p / "cwd").resolve() == D or any(str(D).encode() in arg for arg in cmd):
            if any(
                re.search(
                    rb"^(?:codex|gemini|soffice(?:\.bin)?|libreoffice|runner\d+\.py|build_v14_summary\.py)$",
                    arg.split(b"/")[-1],
                )
                for arg in cmd
                if b" " not in arg
            ):
                residual.append(p.name)
    except OSError:
        continue
assert not residual, residual
print("ALL PASS | privacy_hits=0 | residual_processes=0 | new_calls=0")
