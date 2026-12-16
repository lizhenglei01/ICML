"""Post-hoc functional tests. Convert scratch workbooks offline; never change first submissions or grades."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

from openpyxl import load_workbook

from ceiling_memory import RUN, ensure
from research_archive import digest, read, write


def sandbox(src, dst):
    args = [
        '/usr/bin/bwrap', '--die-with-parent', '--new-session', '--unshare-all', '--clearenv',
        '--setenv','HOME','/tmp', '--setenv','PATH','/usr/bin:/bin',
        '--setenv','LC_ALL','C.UTF-8','--setenv','SAL_USE_VCLPLUGIN','svp',
        '--ro-bind','/usr','/usr', '--symlink','usr/lib','/lib', '--symlink','usr/lib64','/lib64',
        '--symlink','usr/bin','/bin', '--ro-bind','/etc/fonts','/etc/fonts',
        '--ro-bind','/etc/libreoffice','/etc/libreoffice', '--ro-bind','/etc/ld.so.cache','/etc/ld.so.cache',
        '--ro-bind',str(src),'/in', '--bind',str(dst),'/out','--dev','/dev','--proc','/proc',
        '--tmpfs','/tmp','--chdir','/tmp','/usr/bin/soffice','-env:UserInstallation=file:///tmp/user',
        '--headless','--convert-to','xlsx','--outdir','/out']
    src_files = sorted(x.name for x in src.glob('*.xlsx'))
    result = subprocess.run(args+['/in/'+k for k in src_files],text=True,capture_output=True,timeout=120)
    ensure(not result.returncode and all((dst/k).is_file() for k in src_files), result.stderr)
    return dict(stdout=result.stdout,stderr=result.stderr)


def read_values(path, turn):
    book = load_workbook(path,data_only=True)
    ledger = book['工时流水']
    panel = book['区域底册']
    values = [ledger[f'F{turn+7}'].value, ledger['G3' if turn >= 3 else 'H3'].value,
              book['签核台账']['H3'].value, panel['F2'].value, panel['F3'].value, panel['F4'].value]
    book.close()
    return values


def run(archive, folder, report):
    root = archive/(RUN+'_build')/'bundle'
    observed = []
    with TemporaryDirectory() as tmp:
        src, dst = Path(tmp)/'inputs', Path(tmp)/'outputs'
        src.mkdir()
        dst.mkdir()
        for receipt in read(folder/'results.json')['records']:
            n = receipt['turn']
            if not receipt['submitted']:
                continue
            actual = folder/f'T{n}/first_delivery/review.xlsx'
            sha = receipt['files']['review.xlsx']
            ensure(digest(actual) == sha, 'first delivery changed')
            state = read(root/f'T{n}/state.json')
            before = read_values(actual,n)
            for mode in ('clean','intervention'):
                # Re-serialization discards old formula caches. Inputs originate only from that turn's delivery.
                book = load_workbook(actual,data_only=False)
                expected = [state['total']]*4 + [12,0]
                if mode == 'intervention':
                    book['工时流水']['E6'] = 3
                    book['区域底册']['B6'] = None
                    book['签核台账']['H4'] = -2
                    expected = [state['total']+3]*4 + [11,-2]
                name = f'{n:02d}_{mode}.xlsx'
                book.save(src/name)
                book.close()
                observed.append(dict(turn=n, original_sha256=sha, file=name, raw_caches=before,
                                     expected=expected, mode=mode))
        engine = sandbox(src,dst)
        for row in observed:
            n = row['turn']
            values = read_values(dst/row['file'],n)
            row.update(actual=values, matches=values==row['expected'])
            ensure(digest(folder/f'T{n}/first_delivery/review.xlsx') == row['original_sha256'], 'archive changed')
    results = dict(cells=['累计占用','流水本期占用','签核台账!H3','区域底册!F2','区域底册!F3','区域底册!F4'],
                   missing_original_cache_turns=[r['turn'] for r in observed
                        if r['mode']=='clean' and None in r['raw_caches'][:4]],
                   diagnostics_only=True, engine=engine, observations=observed, count=len(observed),
                   matches=sum(r['matches'] for r in observed))
    write(report, results)
    print(results['matches'], '/',len(observed), 'missing cache turns:',results['missing_original_cache_turns'])


if __name__ == '__main__':
    run(*map(Path,sys.argv[1:]))
