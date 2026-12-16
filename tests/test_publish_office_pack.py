"""All tests publish into disposable locations, never into the real desktop."""
import hashlib
import json

import pytest

import publish_office_pack as pub


@pytest.fixture
def release(tmp_path, monkeypatch):
    root = tmp_path / 'artifacts_research_archive'
    run = root / 'trial'
    post = run / 'post'
    post.mkdir(parents=True)
    brief = tmp_path / 'brief'
    brief.mkdir()
    dest = tmp_path / 'desk' / 'latest'
    dest.mkdir(parents=True)
    (dest / 'prior.md').write_text('previous')
    monkeypatch.setattr(pub, 'ROOT', root)
    monkeypatch.setattr(pub, 'ARCHIVE', root / 'desktop_snapshots')
    monkeypatch.setattr(pub, 'DEST', dest)
    names = ['report.json', 'regression.json']
    records = {}
    for name in names:
        data = json.dumps({'name': name, 'text': 'x' * 3500}).encode()
        (post / name).write_bytes(data)
        records['post/' + name] = {'sha256': hashlib.sha256(data).hexdigest()}
    content = json.dumps(records).encode()
    (run / 'inventory.json').write_bytes(content)
    pin = hashlib.sha256(content).hexdigest()
    for n in range(7):
        (brief / f'{n}.md').write_text('报告')
    return brief, dict(run_archive=run, required=names, inventory_sha256=pin)


def test_repeatable_and_verified(release):
    brief, opts = release
    saved = pub.publish(brief, **opts)
    assert saved == pub.publish(brief, **opts)
    assert len(pub.inventory(pub.DEST, new=True)) == 9
    for name in opts['required']:
        assert (pub.DEST / name).read_bytes() == (opts['run_archive'] / 'post' / name).read_bytes()
    assert not (pub.DEST / 'prior.md').exists()
    assert len(list(pub.ARCHIVE.glob('*/files/prior.md'))) == 1


def test_automatic_legacy_and_mandatory_attachments(release):
    brief, opts = release
    (brief / '0.md').write_text(f"{opts['run_archive']}\n{opts['inventory_sha256']}\n"
                                "post/report.json and post/regression.json")
    pub.publish(brief)
    assert len(pub.inventory(pub.DEST, new=True)) == 9
    assert {p.name for p in pub.DEST.glob('*.json')} == set(opts['required'])


@pytest.mark.parametrize('failure', ['missing', 'modified', 'unlisted', 'wrong_pin', 'oversize',
                                    'too_many', 'stale', 'html', 'subdir', 'symlink', 'bad_json'])
def test_refuse_without_touching_previous(release, failure):
    brief, opts = release
    report = opts['run_archive'] / 'post' / 'report.json'
    if failure == 'missing':
        report.unlink()
    elif failure == 'modified':
        report.write_text('{"other":0}')
    elif failure == 'unlisted':
        opts['required'].append('extra.json')
    elif failure == 'wrong_pin':
        opts['inventory_sha256'] = '0' * 64
    elif failure == 'oversize':
        (brief / '0.md').write_text('长' * 2501)
    elif failure == 'too_many':
        for name in ('8.md', '9.md'):
            (brief / name).write_text('extra')
    elif failure == 'stale':
        (brief / 'report.json').write_text('{"older":true}')
    elif failure == 'html':
        (brief / 'old.html').write_text('old')
    elif failure == 'subdir':
        (brief / 'hidden').mkdir()
    elif failure == 'symlink':
        report.unlink()
        report.symlink_to(brief / '0.md')
    elif failure == 'bad_json':
        report.write_text('incomplete {')
    old = pub.inventory(pub.DEST)
    with pytest.raises(ValueError):
        pub.publish(brief, **opts)
    assert old == pub.inventory(pub.DEST)


def test_plain_progress_report_and_ten_file_limit(release):
    brief, opts = release
    pub.publish(brief)
    assert len(pub.inventory(pub.DEST)) == 7
    (brief / '8.md').write_text('x' * 2500)
    pub.publish(brief, **opts)
    assert len(pub.inventory(pub.DEST)) == 10


def test_root_json_and_manifest_verified_in_one_replacement(release):
    brief, opts = release
    pub.publish(brief, **opts, root_json=['inventory.json'])
    assert len(pub.inventory(pub.DEST, new=True)) == 10
    assert (pub.DEST/'inventory.json').read_bytes() == (opts['run_archive']/'inventory.json').read_bytes()
    before = pub.inventory(pub.DEST)
    (brief/'6.md').unlink()
    run = opts['run_archive']
    graph = run/'graph.json'
    graph.write_text('{"id":1}')
    data = json.loads((run/'inventory.json').read_bytes())
    data['graph.json'] = {'sha256': hashlib.sha256(graph.read_bytes()).hexdigest()}
    raw = json.dumps(data).encode()
    (run/'inventory.json').write_bytes(raw)
    opts['inventory_sha256'] = hashlib.sha256(raw).hexdigest()
    graph.write_text('{"id":2}')
    with pytest.raises(ValueError):
        pub.publish(brief, **opts, root_json=['graph.json', 'inventory.json'])
    assert pub.inventory(pub.DEST) == before
    graph.write_text('{"id":1}')
    pub.publish(brief, **opts, root_json=['graph.json','inventory.json'])
    assert (pub.DEST/'graph.json').read_bytes() == graph.read_bytes()
    assert not (pub.DEST/'6.md').exists()
    assert list(pub.DEST.parent.iterdir()) == [pub.DEST]


def test_prevent_duplicate_root_or_excess_files(release):
    brief, opts = release
    for roots in [['report.json'], ['graph.json','inventory.json'], ['../example.json']]:
        with pytest.raises(ValueError):
            pub.publish(brief, **opts, root_json=roots)
        assert pub.inventory(pub.DEST).keys() == {'prior.md'}
