"""Verify the complete public tree and exercise synthetic fixtures only."""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / 'MANIFEST_SHA256.json'
COMPAT = ROOT / 'enron18_offline_compat'
SENSITIVE = re.compile(
    r'/(?:home|media|mnt|root|Users|Volumes|tmp|var|opt|srv|private|data)/'
    r'|[a-z]:[\\/](?!/)|[\w.+-]+@[\w.-]+\.[a-z]{2,}'
    r'|bearer\s+[\w.-]{8,}|(?:api[_-]?key|password|token|secret)["\x27]?\s*[:=]\s*["\x27]?[\w.-]{6,}'
    r'|(?:sk-|gh[pousr]_|github_pat_|AKIA)[\w-]{12,}|-----BEGIN [A-Z ]*PRIVATE KEY'
    r'|\benron\s+(?:corp|inc|energy|north|capital|power|online)'
    r'|\b[A-Z][\w&.-]+[, ]+\s*(?:inc|corp|corporation|llc|ltd|plc|llp|limited)\b'
    r'|(?:有限|股份|集团)公司', re.I)


def verify():
    actual = {}
    for path in sorted(ROOT.rglob('*')):
        assert not path.is_symlink(), path.name
        if path.is_dir():
            continue
        assert path.is_file() and path.suffix in {'.py', '.md', '.json'}, path.name
        name = path.relative_to(ROOT).as_posix()
        raw = path.read_bytes()
        source = raw.decode('utf-8')
        assert '\0' not in source and not SENSITIVE.search(name + '\n' + source), name
        if path != MANIFEST:
            actual[name] = hashlib.sha256(raw).hexdigest()
        if path.suffix == '.py':
            compile(source, name, 'exec')
    assert json.loads(MANIFEST.read_bytes()) == actual, 'File inventory or digest mismatch'
    print('Verified', len(actual), 'payload files', flush=True)


def smoke():
    expected = dict(status='parsed', worksheets=1, formulas=1,
                    external_relationships=0, model_calls=0)
    with TemporaryDirectory() as tmp:
        sample = Path(tmp) / 'sample.xlsx'
        python = [sys.executable, '-I', '-S', '-B']
        # Isolated mode excludes sibling imports. Add only the reviewed CLI folder.
        bootstrap = ("import runpy,sys; sys.path.insert(0,sys.argv.pop(1)); "
                     "runpy.run_path(sys.argv.pop(1),run_name='__main__')")
        commands = [python + ['-c', bootstrap, COMPAT, COMPAT/'synthetic.py', sample],
                    python + [COMPAT/'offline_check.py', sample]]
        for cmd in commands:
            result = subprocess.run(cmd, cwd=tmp, check=True, stdout=subprocess.PIPE)
            assert json.loads(result.stdout) == expected
    print('PASS isolated standard-library CLI')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    verify()
    subprocess.run([sys.executable, '-B', '-E', ROOT/'test_task4_audit_fixes.py'],
                   cwd=ROOT, check=True)
    smoke()
