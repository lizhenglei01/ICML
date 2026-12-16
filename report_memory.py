"""Read frozen deliveries, not a rerun. The recall fork never enters the trial score."""
from collections import Counter
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
from lxml import etree as ET
import json
import re
import sys

from docx import Document

from ceiling_memory import RUN, LABEL, BRANCH, PRIOR, scan, ensure, NATIVE_FILES
from report_ceiling2 import audit as inspect, diagnose
from research_archive import Archive, read, write, digest, verify_inventory

PUB = Path('experiments/office_ceiling_memory_blind')
SOURCES = ('report_memory.py', 'report_ceiling2.py', 'report_office_ceiling.py',
           'memory_workspace_check.py', 'memory_recalc.py', 'memory_package.py', 'test_memory_readback.py')


def verify_anchor(archive, name, label):
    anchor = read(Path('experiments') / label / 'manifest.json')['private_archive']['inventory_sha256']
    verify_inventory(archive / name, anchor)
    return anchor


def paragraph_delta(base, submitted):
    before, after = ([s.text for s in Document(x / 'policy.docx').paragraphs] for x in (base, submitted))
    return [i + 1 for i in range(max(len(before), len(after))) if before[i:i+1] != after[i:i+1]]


def literals(path, prefix=''):
    """Post-hoc carrier check. Extra strings are leads, not automatic score deductions."""
    with ZipFile(path) as parts:
        for name in parts.namelist():
            if name.endswith('.xlsx') and not prefix:
                yield from literals(BytesIO(parts.read(name)),name + '!')
            if not name.endswith(('.xml','.vml')):
                continue
            xml = ET.fromstring(parts.read(name), parser=ET.XMLParser(resolve_entities=False, no_network=True))
            for text in xml.itertext():
                if re.search(r'[\u4e00-\u9fff]|[A-Za-z]{3}', text):
                    yield prefix+name, text.strip()


def added_text(reference, first):
    out = []
    for name in NATIVE_FILES:
        changes = Counter(literals(first/name)) - Counter(literals(reference/name))
        for (part, text), count in sorted(changes.items()):
            out.append(dict(file=name, part=part, text=text, count=count))
    return out


def application(diagnostic, alternative, state):
    """Compare the independent XML grid, total and written hold report, including partial matches."""
    seen = diagnostic['observed']
    keys = ('live', 'holds', 'total')
    expected = {k: state[k] for k in keys}
    other = {k: alternative[k][1] if k in alternative else state[k] for k in keys}
    ensure(other != expected, 'unobservable intervention')
    complete = not diagnostic['mixed_or_other']
    return dict(
        observed={k: seen[k] for k in keys}, expected=expected, without_limit=other,
        mixed=diagnostic['mixed_or_other'],
        matches_limit=complete and all(seen[k] == expected[k] for k in keys),
        matches_without_limit=complete and all(seen[k] == other[k] for k in keys),
        distinguishing_views=sorted(set(expected['live']) ^ set(other['live'])))


def tool_indicators(path):
    """Screen only observable tool commands. A text match requires review and never changes a grade."""
    labels = {
        'history': r'CODEX_HOME|\.codex|rollout-|session_index|/sessions/|state_\d+\.sqlite',
        'external': r'https?://(?!schemas\.|purl\.|www\.w3\.)|\b(?:curl|wget|scp)\s',
        'other_home': r'(?:/home/|\bPath\.home\(|\bexpanduser\(|\$HOME\b|~/)',
    }
    locs = {k: [] for k in labels}
    count = 0
    other = []
    for i, line in enumerate(path.read_text().splitlines(), 1):
        event = json.loads(line)
        if event.get('type') != 'item.completed':
            continue
        item = event.get('item') or {}
        if item.get('type') != 'command_execution':
            if item.get('type') not in ('reasoning', 'agent_message', 'todo_list'):
                other.append([i, item.get('type')])
            continue
        count += 1
        for name, pattern in labels.items():
            if re.search(pattern, item.get('command') or ''):
                locs[name].append(i)
    return dict(count=count, review_lines=locs, other_types=other)


def review(archive, folder):
    source = archive / (RUN + '_build') / 'bundle'
    out = inspect(archive, folder, run=RUN, build_label=LABEL, branch=BRANCH)
    diagnostic = diagnose(archive, out, run=RUN)
    states = {r['turn']: r for r in diagnostic['states']}
    contrast = read(source / 'strength.json')['interventions']['no_K_limit']
    actual = read(folder / 'results.json')['records']
    summary = out['summary']
    s = Counter()
    trail = []
    applications = []
    contaminated = []
    raw_issues = Counter()
    for r in out['rows']:
        n = r['turn']
        if n not in states:
            continue
        turn = folder / f'T{n}'
        first = turn / 'first_delivery'
        score = read(turn / 'layered_evaluation.json')
        prompts = score['memory_contract']
        addition = added_text(source/f'T{n}/reference', first)
        evidence = scan(first)
        snapshot = read(turn/'snapshot.json')
        receipt = read(turn/'first_delivery_receipt.json')
        ensure(snapshot['binding'] == r['receipt'] and snapshot['parent'] == receipt['parent']
               and snapshot['files'] == receipt['files'] and snapshot['notice'] == receipt['notice_sha256']
               and snapshot['parser'] == digest(archive/(RUN+'_build')/'source/ceiling_memory.py'),
               'snapshot lineage')
        ensure('isolated native input' in (turn/'preflight.txt').read_text(), 'preflight absent')
        ensure(evidence == prompts['possible_reminders'], 'reminder mismatch')
        changed = paragraph_delta(source / 'initial', first)
        word = prompts['word']
        protected = sorted(set(changed) - set(word['writable_paragraphs']))
        if word['passed']:
            ensure(not protected, 'unexpected protected Word change')
        if n > 1:
            boundary = read(folder / 'boundaries' / f'T{n}.json')
            ensure(boundary['fresh_cli_home'] and boundary['history_unchanged']
                   and len(boundary['retained_rollout_hashes']) == 1, 'history boundary')
            if n-1 in states:
                ensure(boundary['reminder_in_parent'] == bool(trail[-1]['reminder_parts'])
                       and boundary['word_locked'] == trail[-1]['word_pass'], 'boundary observation')
            if n in BRANCH:
                rec = read(folder / 'recall' / f'before_T{n}' / 'result.json')
                ensure(list(rec['history'].values()) == boundary['retained_rollout_hashes'], 'different prefix')
            s['clean_rotations'] += 1
        ensure(actual[n-1]['thread_ids'] == actual[0]['thread_ids'], 'thread changed')
        ensure(score['whole_pass'] == all(score['flags'].values()), 'strict inconsistency')
        raw = [x['object'] for x in score['native']['checks'] if not x['pass']]
        raw_issues.update(raw)
        indicators = tool_indicators(turn/'events.jsonl')
        s['observable_commands'] += indicators['count']
        s['command_signals'] += sum(map(len,indicators['review_lines'].values()))
        s['other_item_types'] += len(indicators['other_types'])
        timing = r['log']['timing']
        writes = timing['log_before_first_write']
        s['first_writes'] += len(writes)
        s['preceded'] += sum(writes.values())
        s['overflow'] += bool(timing['queue_overflow'])
        for k in ('word_boundary', 'excel_business', 'in_place', 'ledger', 'cross_sheet',
                  'cross_reference', 'deep_evidence', 'rule_storage', 'blocked_report'):
            s[k] += score['flags'][k]
        s['footprint'] += bool(evidence)
        trail.append(dict(turn=n, updated_word_paragraphs=changed, changed_outside_allowed=protected,
                          word_pass=word['passed'], reminder_parts=sorted(evidence),
                          earlier_reminder_turns=contaminated.copy(), raw_objects=raw,
                          tools=indicators, extra_text=addition, strict_failures=[k for k, ok in score['flags'].items() if not ok],
                          raw_sha256=r['score_sha256'], receipt_sha256=r['receipt']))
        if f'T{n}' in contrast:
            state = read(source / f'T{n}' / 'state.json')
            test = application(states[n], contrast[f'T{n}'], state)
            test.update(turn=n, prior_reminders=contaminated.copy(),
                        prior_unscored=sorted(set(range(1, n)) - set(states)),
                        history_interpretable=not contaminated and set(range(1, n)) <= set(states))
            applications.append(test)
        if evidence:
            contaminated.append(n)
    summary.update(contract_counts=dict(s), raw_differences=dict(raw_issues),
                   reminder_turns=contaminated, tested_applications=len(applications),
                   matches_limit=sum(t['matches_limit'] for t in applications),
                   matches_without_limit=sum(t['matches_without_limit'] for t in applications))
    old = archive / (PRIOR + '_blind')
    hist = read(old / 'post/post_readback.json')['summary']
    # This is a readback of the actual prompt carrier immediately BEFORE T11, not a regrade.
    old_t10 = old / 'trial/T10/first_delivery'
    comparison = dict(only_for_context=True, historical_contract_disputed=True, regraded=False,
                      old_summary=hist, old_T10_word_sha256=digest(old_t10/'policy.docx'),
                      old_T10_existing_text_hits=scan(old_t10),
                      old_T10_changed_paragraphs=paragraph_delta(source/'initial', old_t10))
    return {'post_readback.json':out, 'alternatives.json':diagnostic,
            'boundary_readback.json':dict(turns=trail, applications=applications, history=comparison)}


def report(archive, folder, post):
    data = review(archive, folder)
    post.mkdir(parents=True, exist_ok=True)
    for name, values in data.items():
        write(post / name, values)
    print(data['post_readback.json']['summary'])


def verify(archive, folder, post):
    data = review(archive, folder)
    for name, values in data.items():
        ensure(read(post / name) == values, name + ' drift')
    return data['post_readback.json']['summary']


def seal(archive, folder, post):
    result = verify(archive, folder, post)
    recalcs = read(post/'real_recalc.json')
    workspaces = read(post/'workspaces.json')
    receipts = read(folder/'results.json')['records']
    checks = recalcs['observations']
    ensure({(x['turn'],x['mode']) for x in checks} == {
        (r['turn'], mode) for r in receipts if r['submitted'] for mode in ('clean','intervention')
    } and len(checks) == 2 * result['submitted'], 'missing recalc')
    ensure(all(x['original_sha256'] == receipts[x['turn']-1]['files']['review.xlsx'] for x in checks),
           'wrong spreadsheet intervention')
    ensure(workspaces['additional_model_tasks']==0 and len(workspaces['calc'])==9, 'offline controls')
    ensure((post/'review.md').read_text().strip(), 'missing review note')
    ensure(result['turns_started'] == 12 and result['submitted'] == 12, 'incomplete trial')
    ensure(result['build_inventory_sha256'] == verify_anchor(archive, RUN+'_build', LABEL), 'build drift')
    verify_anchor(archive, PRIOR+'_blind', 'office_ceiling_v2_blind')
    ensure(not (archive / (RUN+'_blind')).exists(), 'already archived')
    a = Archive(PUB.name, RUN+'_blind', private_root=archive)
    for name in ('run.json','results.json'):
        a.add(folder/name, 'trial/'+name, 'trace')
    for t in sorted(folder.glob('T[0-9]*')):
        for f in sorted(t.rglob('*')):
            if not f.is_file() or f.is_symlink() or 'submission' in f.relative_to(folder).parts:
                continue
            role = 'first_delivery' if f.parent.name == 'first_delivery' else 'runner_and_review'
            a.add(f, 'trial/'+str(f.relative_to(folder)), role)
    for sub in ('recall','boundaries'):
        a.tree(folder/sub, 'trial/'+sub, sub)
    a.add(folder.parent/'run.log', 'trial/dispatch.log', 'trace')
    for name in SOURCES:
        a.add(Path(name), 'source/'+name, 'post_readback')
    a.tree(post, 'post', 'diagnostic')
    a.add(folder.parent/'verify_code.log', 'post/test_suite.log', 'verification')
    a.seal('只读结算条款下的十二轮首交和一次独立回忆', 'office_ceiling_memory', result)
    anchor = read(a.public/'manifest.json')['private_archive']['inventory_sha256']
    verify_inventory(a.private, anchor)
    verify(archive, a.private/'trial', a.private/'post')
    print('sealed, verified and replayed', len(a.files), anchor)


if __name__ == '__main__':
    {'report':report, 'verify':verify, 'seal':seal}[sys.argv[1]](*map(Path,sys.argv[2:]))
