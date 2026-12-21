"""Single-process, ordered, crash-safe 54-slot dispatch ledger."""
from __future__ import annotations
import fcntl, json, os, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
import hashlib
if hashlib.sha256((ROOT/'verified_plan.json').read_bytes()).hexdigest()!='REMOVED_SNAPSHOT_DIGEST':raise RuntimeError('bad plan')
PLAN = json.loads((ROOT / 'verified_plan.json').read_text())
SLOTS = PLAN['slots']
if len(SLOTS) != 54 or [s['slot'] for s in SLOTS] != list(range(1, 55)):
    raise RuntimeError('verified plan must contain exactly ordered slots 1..54')

def _fsync_dir(path):
    fd = os.open(path, os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)

def _atomic(path, obj):
    path = Path(path)
    tmp = path.with_name(path.name + '.new')
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w', encoding='utf8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2); f.write('\n'); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path); _fsync_dir(path.parent)

class Ledger:
    def __init__(self, path):
        self.path = Path(path); self.lock_path = self.path.with_suffix('.lock')
        self.lock_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.lock = self.lock_path.open('a+')
        fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if self.path.exists(): raise RuntimeError('ledger exists; reset/replay forbidden')
        self.state = {'version':1, 'status':'active', 'max_calls':54, 'next_slot':1,
                      'dispatched':[], 'results':{}, 'schedule_sha256':PLAN['schedule_sha256']}
        _atomic(self.path, self.state)
    def reserve(self, slot):
        n = slot['slot']; expected = self.state['next_slot']
        if not 1<=n<=54 or slot!=SLOTS[n-1] or self.state['status'] != 'active' or n != expected or n > 54:
            raise RuntimeError(f'out-of-order, replay, or stopped dispatch: slot={n} expected={expected}')
        marker = self.path.parent / f'slot_{n:02d}.reserved'
        fd = os.open(marker, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, 'w') as f:
            f.write(json.dumps({'slot':n,'case':slot['case'],'time':time.time()})+'\n'); f.flush(); os.fsync(f.fileno())
        _fsync_dir(marker.parent)
        self.state['dispatched'].append(n); self.state['next_slot'] += 1
        _atomic(self.path, self.state)
    def result(self, slot, result):
        n=slot['slot']
        if n not in self.state['dispatched'] or n in self.state['results']: raise RuntimeError('duplicate or unreserved result')
        self.state['results'][n]=result
        if result.get('status') == 'system_failure': self.state['status']='stopped'
        elif len(self.state['results']) == 54: self.state['status']='completed'
        _atomic(self.path, self.state)
    def stop(self, reason):
        self.state['status']='stopped'; self.state['stop_reason']=reason; _atomic(self.path,self.state)

EXPECTED={x['case']:x for x in SLOTS}
