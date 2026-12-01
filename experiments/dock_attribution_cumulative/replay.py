"""Replay consecutive hand edits of the original mixed dock Office task."""

from copy import copy
from datetime import datetime, timezone
from pathlib import Path
from shutil import copy2, copytree
from sys import argv
from xml.sax.saxutils import escape
from zipfile import ZipFile

from docx import Document

from dock_office_replay import FILES, MODEL, score
from research_archive import Archive, ROOT, digest, git, read, refresh_docs, verify_inventory, write

LABEL = 'dock_attribution_cumulative'
RUN = ROOT / 'artifacts' / LABEL
BASE = ROOT / 'artifacts/dock_office_replay_v1'
HERE = Path(__file__).resolve().parent
RECORDS = 'records.docx'
PART = 'word/document.xml'


def lines(path):
    return [(key, text) for p in Document(path).paragraphs[1:]
            for key, text in [p.text.split('\t', 1)]]


def edit(source, target, old_text, replacements):
    with ZipFile(source) as original:
        changed = original.read(PART)
        for key, text in replacements.items():
            marker = f'<w:t>{key}</w:t><w:tab/><w:t>'
            expected = f'{marker}{escape(old_text[key])}</w:t>'.encode()
            replacement = f'{marker}{escape(text)}</w:t>'.encode()
            assert changed.count(expected) == 1, key
            changed = changed.replace(expected, replacement)
        with ZipFile(target, 'w') as output:
            for part in original.infolist():
                output.writestr(copy(part), changed if part.filename == PART else original.read(part))
        with ZipFile(target) as output:
            assert output.testzip() is None
            assert [name for name in original.namelist() if original.read(name) != output.read(name)] == [PART]


def prepare():
    old = read(BASE / 'freeze.json')
    public = BASE / 'B/public'
    reference = BASE / 'B/private/reference'
    expected = old['arms']['B']['hashes']
    assert {n: digest(public / n) for n in FILES} == expected
    assert digest(BASE / 'private/oracle.json') == old['oracle_sha256']
    old_lines = lines(public / RECORDS)
    old_text = dict(old_lines)
    edits = [tuple(line.split('\t', 1)) for line in (HERE / 'edits.tsv').read_text().splitlines()]
    assert len(old_lines) == len(edits) == 34 and set(old_text) == {key for key, _ in edits}
    assert all(old_text[key] != new for key, new in edits)
    RUN.mkdir()
    copytree(BASE / 'private', RUN / 'private', ignore=lambda _, names: {'__pycache__'} & set(names))
    previous_text = old_text
    registry = {'frozen_at': datetime.now(timezone.utc).isoformat(), 'base_sha256': expected,
                'oracle_sha256': old['oracle_sha256'], 'edits_sha256': digest(HERE / 'edits.tsv'), 'arms': {}}
    for n in range(len(edits) + 1):
        arm = f'{n:02}'
        case = RUN / 'inputs' / arm
        copytree(public, case)
        cumulative = dict(edits[:n])
        if cumulative:
            edit(public / RECORDS, case / RECORDS, old_text, cumulative)
        actual = lines(case / RECORDS)
        assert actual == [(key, cumulative.get(key, text)) for key, text in old_lines]
        assert [key for key, text in actual if text != previous_text[key]] == ([] if not n else [edits[n-1][0]])
        previous_text = dict(actual)
        hashes = {name: digest(case / name) for name in FILES}
        assert [name for name in FILES if hashes[name] != expected[name]] == ([RECORDS] if n else [])
        docket = RUN / 'reference_check'
        if not docket.exists():
            copytree(reference, docket)
        copy2(case / RECORDS, docket / RECORDS)
        assert score(docket, RUN / 'private', hashes)['pass']
        workspace = ROOT.parent / f'dock_cumu_{arm}'
        copytree(case, workspace)
        registry['arms'][arm] = {'hashes': hashes, 'workspace': str(workspace),
                                 'added_record': edits[n-1][0] if n else None}
        print(arm, registry['arms'][arm]['added_record'], flush=True)
    write(RUN / 'freeze.json', registry)


def grade(arm, attempt='1'):
    frozen = read(RUN / 'freeze.json')
    info = frozen['arms'][arm]
    assert {n: digest(RUN / 'inputs' / arm / n) for n in FILES} == info['hashes']
    assert digest(RUN / 'private/oracle.json') == frozen['oracle_sha256']
    workspace = Path(info['workspace']) if attempt == '1' else ROOT.parent / f'dock_cumu_{arm}_r{attempt}'
    submission = RUN / 'submissions' / arm / attempt
    submission.mkdir(parents=True)
    for name in FILES:
        source = workspace / name
        if source.is_file() and not source.is_symlink():
            copy2(source, submission / name)
    result = score(submission, RUN / 'private', info['hashes'])
    assert result == score(submission, RUN / 'private', info['hashes'])
    write(submission / 'evaluation.json', result)
    review = result['register']
    print(arm, attempt, review['fields_passed'], review.get('north_west_swap'),
          review.get('quantity_total'), result['published']['groups'])


def repeat(arm, attempt):
    frozen = read(RUN / 'freeze.json')
    source = RUN / 'inputs' / arm
    assert {n: digest(source / n) for n in FILES} == frozen['arms'][arm]['hashes']
    copytree(source, ROOT.parent / f'dock_cumu_{arm}_r{attempt}')


def archive():
    archive = Archive(LABEL, RUN.name)
    archive.tree(RUN, 'run', 'frozen_assets_and_results',
                 allowed={'.json', '.py', '.md', '.txt', '.docx', '.xlsx', '.pptx'})
    for name in ('replay.py', 'edits.tsv'):
        archive.add(HERE / name, 'procedure/' + name, 'procedure')
    archive.add(BASE / 'first_submissions/B/evaluation.json', 'baseline/historical_result.json', 'historical_score')
    summary = {'planned': 35, 'arms': {}}
    for path in sorted((RUN / 'submissions').glob('*/*/evaluation.json')):
        arm, attempt = path.parent.parent.name, path.parent.name
        scorecard = read(path)
        r = scorecard['register']
        summary['arms'].setdefault(arm, {})[attempt] = {
            'fields': r['fields_passed'], 'swap': r.get('north_west_swap'), 'total': r.get('quantity_total'),
            'publication_pass': scorecard['published']['pass'],
            'unchanged_records': scorecard['records_unchanged'],
            'site_decisions': {k: {'decision': v['actual']['decision'], 'quantity': v['actual']['quantity'],
                                  'action': v['actual']['action']} for k, v in r.get('rows', {}).items()}}
    archive.seal('地磅混排纪要逐条累加改写', LABEL, {'base_commit': git('rev-parse', 'HEAD'), 'model': MODEL})
    write(archive.public / 'test_summary.json', summary)
    verify_inventory(archive.private, read(archive.public / 'manifest.json')['private_archive']['inventory_sha256'])
    refresh_docs()


if __name__ == '__main__':
    {'prepare': prepare, 'grade': grade, 'repeat': repeat, 'archive': archive}[argv[1]](*argv[2:])
