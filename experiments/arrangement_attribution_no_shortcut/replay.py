"""Evaluate a wording-only edit of the frozen rental mixed arm."""
import json
from pathlib import Path
from shutil import copy2, copytree
import sys
from zipfile import ZipFile

from attribution_eval import score
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_agent import freeze_packages, prepare_workspace
from research_archive import Archive, ROOT, digest, git, read, refresh_docs, verify_inventory, write

RUN = ROOT / 'artifacts/arrangement_attribution_no_shortcut'
PREVIOUS = ROOT / 'artifacts/arrangement_attribution_v1/rental'
PACKAGE = RUN / 'package'
WORKSPACE = ROOT.parent / 'office_job_e517'
RECORDS = 'records.docx'
BEFORE = '纸单在两段分界处折了一角，展开可见布场交接签注，正式使用签收另列在下方。'
AFTER = '核对纸质原件时，不必翻到背面就可以读全这两段时间。'


def edit(source, target):
    with ZipFile(source) as original, ZipFile(target, 'w') as result:
        for part in original.infolist():
            data = original.read(part)
            if part.filename == 'word/document.xml':
                assert data.count(BEFORE.encode()) == 1
                data = data.replace(BEFORE.encode(), AFTER.encode())
            result.writestr(part, data)


def prepare():
    previous = read(PREVIOUS / 'freeze.json')['B']
    original = PREVIOUS / 'case/B'
    assert {n: digest(original / 'public' / n) for n in previous['public_sha256']} == previous['public_sha256']
    assert digest(original / 'private/oracle.json') == previous['oracle_sha256']
    copytree(original / 'public', PACKAGE / 'public', ignore=lambda _, names: {RECORDS}.intersection(names))
    for filename in ('oracle.json', 'native_manifest.json'):
        (PACKAGE / 'private').mkdir(exist_ok=True)
        copy2(original / 'private' / filename, PACKAGE / 'private' / filename)
    copytree(original / 'private/reference', PACKAGE / 'private/reference', ignore=lambda _, names: {RECORDS}.intersection(names))
    path = PACKAGE / 'public' / RECORDS
    edit(original / 'public' / RECORDS, path)
    copy2(path, PACKAGE / 'private/reference' / RECORDS)
    with ZipFile(original / 'public' / RECORDS) as base, ZipFile(path) as variant:
        assert base.namelist() == variant.namelist() and variant.testzip() is None
        assert [n for n in base.namelist() if base.read(n) != variant.read(n)] == ['word/document.xml']
        assert variant.read('word/document.xml').replace(AFTER.encode(), BEFORE.encode()) == base.read('word/document.xml')
    original_contract = read(original / 'private/attribution_contract.json')
    contract_path = PACKAGE / 'private/attribution_contract.json'
    write(contract_path, {**original_contract, 'records_sha256': digest(path)})
    frozen = freeze_packages({'B_reworded': PACKAGE}, original_oracle=True, supplementary=(RECORDS,))['B_reworded']
    assert set(previous['public_sha256']) == set(frozen['public_sha256'])
    assert [n for n, h in previous['public_sha256'].items() if frozen['public_sha256'][n] != h] == [RECORDS]
    assert frozen['oracle_sha256'] == previous['oracle_sha256']
    assert frozen['reference_sha256'] == previous['reference_sha256']
    frozen.update(contract_sha256=digest(contract_path), workspace=str(WORKSPACE))
    oracle = read(PACKAGE / 'private/oracle.json')
    assert score(PACKAGE / 'private/reference', oracle, frozen)['pass']
    assert not score(PACKAGE / 'public', oracle, frozen)['pass']
    write(RUN / 'freeze.json', frozen)
    write(RUN / 'edit.json', {'record': 'F027', 'before': BEFORE, 'after': AFTER,
        'justification': 'F018 reads both fields without turning over the sheet. F027 retains this fact, while F009 explicitly puts the two fields on opposite faces.'})
    prepare_workspace(PACKAGE / 'public', WORKSPACE, tuple(frozen['public_sha256']))
    print(WORKSPACE)


def grade():
    frozen = read(RUN / 'freeze.json')
    assert {n: digest(PACKAGE / 'public' / n) for n in frozen['public_sha256']} == frozen['public_sha256']
    assert digest(PACKAGE / 'private/oracle.json') == frozen['oracle_sha256']
    submission = RUN / 'first_submission'
    submission.mkdir(exist_ok=False)
    for name in frozen['public_sha256']:
        source = WORKSPACE / name
        if source.is_file() and not source.is_symlink():
            copy2(source, submission / name)
    oracle = read(PACKAGE / 'private/oracle.json')
    result = score(submission, oracle, frozen)
    assert result == score(submission, oracle, frozen)
    write(submission / 'evaluation.json', result)
    print(json.dumps({'groups': result['groups'], 'failed': [c for c in result['checks'] if not c['pass']]}, ensure_ascii=False))


def archive():
    archive = Archive('arrangement_attribution_no_shortcut', RUN.name)
    archive.tree(RUN, 'run', 'input_submission_and_scoring', allowed={'.json', '.md', '.py', '.xlsx', '.docx', '.pptx'})
    archive.add(PREVIOUS / 'case/B/public/records.docx', 'baseline/records.docx', 'baseline_input')
    archive.add(PREVIOUS / 'first_submissions/B/evaluation.json', 'baseline/evaluation.json', 'baseline_scoring')
    archive.seal('会展租金混排纪要去除重复线索复测', 'arrangement_attribution_no_shortcut',
                 {'source_code': git('rev-parse', 'HEAD'), 'model': 'GPT-6.2-sol (medium)',
                  'route': 'Independent Work Mode model session'})
    result = read(RUN / 'first_submission/evaluation.json')
    write(archive.public / 'test_summary.json', {'case': 'rental', 'eligible_submissions': 1,
          'groups': result['groups'], 'passed': result['pass']})
    verify_inventory(archive.private, read(archive.public / 'manifest.json')['private_archive']['inventory_sha256'])
    refresh_docs()


if __name__ == '__main__':
    {'prepare': prepare, 'grade': grade, 'archive': archive}[sys.argv[1]]()
