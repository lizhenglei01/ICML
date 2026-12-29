import sys,os,re,json
from pathlib import Path
assert __debug__
sys.dont_write_bytecode=True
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
deny = re.compile(
    "(?i)l[z]l|/(?:home|media|mnt|users|opt|root|usr|var|tmp|private|volumes|data|srv)/|[a-z]:\\\\|https?://|[\\w.+-]+@[\\w.-]+\\.[a-z]{2,}|(?:un)?blind[_-]?key|sk-[\\w-]{15,}|gh[pousr]_[\\w-]{20,}|github_p[a]t_|AIza[\\w-]{30,}|AKIA[A-Z0-9]{16}|api[_-]?key|bearer\\s+\\S+|B[E]GIN .*PRIVATE KEY|os\\.environ|getenv\\(|\\$\\{?[A-Z_]{3,}|\\.x[l]s[xm]?\\b|\\.doc[x]\\b|\\.zi[p]\\b|privat[e]/|/wor[k]/|eyJ[\\w-]{24,}\\.|abs[P]ath|lizhengle[i]|file:/{2}|[a-z]:/[U]sers/|msg_[0-9a-f]{10,}|/sna[p]/|/ru[n]/|/et[c]/|/pro[c]\\b|(?:token|password|secret)[\\x22' ]*[:=]\\s*[\\x22']?[a-z0-9_+./-]{12,}"
)
from build_v15 import D,sha,summary,prefix
root=D.parent
if root.name!=prefix:
 receipt=json.loads((root/'.v15_remote.json').read_text())
 root=(root/receipt['review']).resolve()
 git=root.parent/'.git'
 if git.is_file():git=Path(git.read_text().strip().removeprefix('gitdir: '))
 assert receipt['head']==receipt['remote_head']==(git/'HEAD').read_text().strip()
 assert receipt['checksums']==sha(D/'SHA256SUMS_v15')
def verify():
 m=(D/'v15_stage_manifest.txt').read_text().splitlines()
 assert m==sorted(set(m))
 files=[root.parent/k for k in m]
 assert all(k.startswith(prefix+'/') and '..' not in Path(k).parts for k in m)
 assert {int(f.parent.name[1:4]) for f in files}==set(range(107,126))
 sums=''
 for p in files:
  assert not p.is_symlink() and p.is_file() and p.resolve().is_relative_to(root)
  assert p.suffix in ('.md','.csv','.py','.txt') or p.name=='SHA256SUMS_v15'
  assert not deny.search(p.read_text()),p.name
  if p.parent.name==D.name:assert sha(p)==sha(D/p.name)
  if p.name!='SHA256SUMS_v15':sums+=sha(p)+'  ../'+str(p.relative_to(root))+'\n'
 assert sums==(D/'SHA256SUMS_v15').read_text()
 assert summary(root)==(D/'v15_sprint_delta_summary.md').read_text()
 for p in Path('/'+'proc').glob('[0-9]*'):
  try:
   args=(p/'cmdline').read_bytes().decode(errors='ignore').split('\0')
   if 'python' in args[0] and any(x.endswith(('publish_v15.py','build_v15.py')) for x in args) and (str(D) in ' '.join(args) or (p/'cwd').resolve()==D):raise RuntimeError(p.name)
  except OSError:pass
 print('ALL PASS | privacy_hits=0 | residual_processes=0 | new_calls=0')
if __name__=='__main__':verify()
