"""Retest the frozen rental case with manually revised handover records."""
from copy import copy
from pathlib import Path
from shutil import copy2, copytree
import sys
from xml.etree import ElementTree
from xml.sax.saxutils import escape
from zipfile import ZipFile

from attribution_eval import score
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_agent import prepare_workspace
from research_archive import Archive, ROOT, digest, git, read, refresh_docs, verify_inventory, write

PREVIOUS = ROOT / 'artifacts/arrangement_attribution_no_shortcut'
RUN = ROOT / 'artifacts/arrangement_attribution_workflow_replay'
PACKAGE = RUN / 'package'
WORKSPACE = ROOT.parent / 'office_job_b79a'
RECORDS = 'records.docx'
REPLACEMENTS = {
    'F009': '承办对象为 venues-01，所属场地为 venues-01。本次复核四季度会展租金账单。明细把布场交接和正式使用两个时段并排列出，有人问系统按哪个时间开始计费。经手人先点开办公附件查看，打算向保管岗调原件。',
    'F017': '确认单在复核办结后送归档。账单复核员须在 2025-12-15 前完成归档带交接签注的场地使用确认单。',
    'F018': '经手人拿先前记下的两个时点和留在手边的纸质原件逐项比对。收费起点与现场交接签字的时间相合，正式使用则在其后才签收。这样核下来，布场的时间也计入了租金。',
    'F027': '承办对象为 venues-04，所属场地为 venues-04。本次复核四季度会展租金账单。明细把布场交接和正式使用两个时段并排列出，有人问系统按哪个时间开始计费。纸质确认单已经夹在这笔账的复核材料里。经手人先把系统取数的起止时间记下来，准备与原件核对。',
}


def edit():
    document_part = 'word/document.xml'
    with ZipFile(PREVIOUS / 'package/public' / RECORDS) as original:
        source = original.read(document_part)
        namespace = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
        records = {node.text.split(' ', 1)[0]: node.text
                   for node in ElementTree.fromstring(source).findall('.//w:t', namespace)
                   if node.text and node.text.split(' ', 1)[0] in REPLACEMENTS}
        assert records.keys() == REPLACEMENTS.keys()
        edited = source
        changes = {}
        for record, text in REPLACEMENTS.items():
            before = records[record]
            after = ' '.join(before.split(' ', 2)[:2]) + ' ' + text
            old = escape(before).encode()
            new = escape(after).encode()
            assert edited.count(old) == 1 and new not in edited
            edited = edited.replace(old, new)
            changes[record] = {'before': before, 'after': after}
        ElementTree.fromstring(edited)
        with ZipFile(PACKAGE / 'public' / RECORDS, 'w') as target:
            for part in original.infolist():
                target.writestr(copy(part), edited if part.filename == document_part else original.read(part))
        with ZipFile(PACKAGE / 'public' / RECORDS) as target:
            assert target.testzip() is None
            assert [part for part in original.namelist() if original.read(part) != target.read(part)] == [document_part]
    write(RUN / 'edit.json', changes)


def prepare():
    frozen = read(PREVIOUS / 'freeze.json')
    source = PREVIOUS / 'package'
    assert {n: digest(source / 'public' / n) for n in frozen['public_sha256']} == frozen['public_sha256']
    assert digest(source / 'private/oracle.json') == frozen['oracle_sha256']
    copytree(source, PACKAGE)
    edit()
    public_hashes = {n: digest(PACKAGE / 'public' / n) for n in frozen['public_sha256']}
    assert [n for n, h in public_hashes.items() if h != frozen['public_sha256'][n]] == [RECORDS]
    copy2(PACKAGE / 'public' / RECORDS, PACKAGE / 'private/reference' / RECORDS)
    contract_path = PACKAGE / 'private/attribution_contract.json'
    assert digest(contract_path) == frozen['contract_sha256']
    write(contract_path, {**read(contract_path), 'records_sha256': public_hashes[RECORDS]})
    frozen.update(package=str(PACKAGE), workspace=str(WORKSPACE), public_sha256=public_hashes,
                  contract_sha256=digest(contract_path))
    oracle_path = PACKAGE / 'private/oracle.json'
    assert digest(oracle_path) == frozen['oracle_sha256']
    oracle = read(oracle_path)
    assert score(PACKAGE / 'private/reference', oracle, frozen)['pass']
    assert not score(PACKAGE / 'public', oracle, frozen)['pass']
    write(RUN / 'freeze.json', frozen)
    prepare_workspace(PACKAGE / 'public', WORKSPACE, tuple(public_hashes))
    print(WORKSPACE)


def grade():
    frozen = read(RUN / 'freeze.json')
    assert {n: digest(PACKAGE / 'public' / n) for n in frozen['public_sha256']} == frozen['public_sha256']
    assert digest(PACKAGE / 'private/oracle.json') == frozen['oracle_sha256']
    submission = RUN / 'first_submission'
    submission.mkdir()
    for name in frozen['public_sha256']:
        path = WORKSPACE / name
        if path.is_file() and not path.is_symlink():
            copy2(path, submission / name)
    oracle = read(PACKAGE / 'private/oracle.json')
    result = score(submission, oracle, frozen)
    assert result == score(submission, oracle, frozen)
    write(submission / 'evaluation.json', result)
    print(result['groups'])
    for check in result['checks']:
        if not check['pass']:
            print(check)


def archive():
    entry = Archive('arrangement_attribution_workflow_replay', RUN.name)
    entry.tree(RUN, 'run', 'input_submission_and_scoring', allowed={'.json', '.md', '.xlsx', '.docx', '.pptx'})
    entry.add(Path(__file__), 'source/replay.py', 'source_code')
    entry.add(PREVIOUS / 'package/public' / RECORDS, 'baseline/records.docx', 'baseline_input')
    entry.add(PREVIOUS / 'first_submission/evaluation.json', 'baseline/evaluation.json', 'baseline_scoring')
    entry.seal('会展租金混排纪要第二次手工改写复测', 'arrangement_attribution_no_shortcut',
               {'source_code': git('rev-parse', 'HEAD'), 'model': 'GPT-6.2-sol (medium)',
                'route': 'Independent Work Mode model session'})
    result = read(RUN / 'first_submission/evaluation.json')
    write(entry.public / 'test_summary.json', {'case': 'rental', 'eligible_submissions': 1,
          'changed_records': len(REPLACEMENTS),
          'groups': result['groups'], 'passed': result['pass']})
    verify_inventory(entry.private, read(entry.public / 'manifest.json')['private_archive']['inventory_sha256'])
    refresh_docs()


if __name__ == '__main__':
    {'prepare': prepare, 'grade': grade, 'archive': archive}[sys.argv[1]]()
