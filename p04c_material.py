"""One reversible clause relocation. Only public text nodes change, not the policy engines."""
import json
import re
import shutil
from collections import Counter
from copy import copy
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from office_ceiling_gate import native, verify_graph

from docx import Document
from openpyxl import load_workbook

from ceiling2_material import footnote, parse_memos
from ceiling2_policy import FOOT, independent, mapped, plan, resolve, trajectory
from chart_approval_conflict_build import read_facts
from guidance_material import COMMENT_B, FILES, PIECES, ensure, public_parts, scan
from research_archive import digest, git, read, verify_inventory, write

RUN = 'p0_4c_precheck_20261216'
LABEL = 'p0_4c_precheck'
SOURCES = {
    'guidance_dispersion': 'f1e5261927b25e9e9faafe1d6cdc45325c1e67ab',
    'p0_4a_effort': '53737c86e7ab2e3ac738fb9479b38eb5e3e8e410',
    'p0_4b_trajectory': 'ed96ec45a48e2a6ceb6f1f71f5640d9f93a93121',
}
PROTOCOL = Path('experiments') / LABEL / 'protocol.md'
DOC, XLS, PPT = 'policy.docx', 'review.xlsx', 'briefing.pptx'
ARMS = ('Co-Path', 'Indep-Path')
SWITCH = FOOT.split('。')[1] + '。'
LIMIT, COUNT = [s+'。' for s in COMMENT_B.split('。')[-3:-1]]
SPECIAL = dict(threshold=LIMIT, counting=COUNT, signed_exception=SWITCH)
MAIN = dict(PIECES)
SIGNED = re.compile(r'JC-\d+ / LX-\d+ · 第 \d+ 稿 · 双签 · 本接件采用 S-\d+。')
CHANGES = {
    (DOC, 'word/document.xml'): (PIECES['tie'], PIECES['tie'] + LIMIT + COUNT + SWITCH),
    (DOC, 'word/footnotes.xml'): (SWITCH, ''),
    (XLS, 'xl/comments/comment1.xml'): (LIMIT + COUNT, ''),
}


def sources(root):
    checked = {}
    for label, commit in SOURCES.items():
        m = json.loads(git('show', commit + ':experiments/' + label + '/manifest.json'))
        source = root / m['run_id']
        pin = m['private_archive']['inventory_sha256']
        verify_inventory(source, pin)
        checked[label] = dict(commit=commit, inventory_sha256=pin, files=len(read(source/'inventory.json')))
    return checked


def relocate(source, target):
    target.mkdir(parents=True)
    for name in FILES:
        if name == PPT:
            shutil.copyfile(source/name, target/name)
            continue
        with ZipFile(source/name) as old, ZipFile(target/name, 'w') as new:
            new.comment = old.comment
            for info in old.infolist():
                data = old.read(info)
                if (name, info.filename) in CHANGES:
                    a, b = CHANGES[name, info.filename]
                    ensure(data.count(a.encode()) == 1, 'unexpected text location')
                    data = data.replace(a.encode(), b.encode())
                new.writestr(copy(info), data)


def diff_check(base, folder, moved):
    changed, n = [], 0
    for name in FILES:
        with ZipFile(base/name) as old, ZipFile(folder/name) as new:
            ensure(old.namelist() == new.namelist() and old.comment == new.comment, 'package layout')
            for info in old.infolist():
                n += 1
                part = info.filename
                before, after = old.read(part), new.read(part)
                other = new.getinfo(part)
                ensure(all(getattr(info, k) == getattr(other, k) for k in
                           ('date_time','extra','comment','compress_type','external_attr')), 'ZIP metadata')
                if before != after:
                    a, b = CHANGES[name, part]
                    ensure(after == before.replace(a.encode(), b.encode()), 'unrelated change')
                    changed.append((name, part))
    ensure(set(changed) == (set(CHANGES) if moved else set()), 'unexpected changed parts')
    return dict(parts=n, changes=changed, other_parts_byte_identical=True, zip_metadata_checked=True)


def units(folder):
    ps = Document(folder/DOC).paragraphs
    book = load_workbook(folder/XLS)
    comment = book['凭据补录']['C5'].comment.text
    book.close()
    with ZipFile(folder/PPT) as z:
        from lxml import etree as et
        notes = [t for n in z.namelist() if re.fullmatch('ppt/notesSlides/notesSlide[0-9]+.xml', n)
                 for t in et.fromstring(z.read(n)).xpath('//*[local-name()="t"]/text()')]
    return {'body':[ps[i].text for i in (33, 34, 35)], 'foot':[footnote(folder/DOC)],
            'comment':[comment], 'notes':notes}


def clauses(u):
    return Counter(s for part in ('body','foot','comment') for t in u[part]
                   for s in re.findall(r'[^。]+。|[^。]+$', t))


def replay(folder, u, state):
    """Adapt p04a_diagnostic.replay's carrier-specific reader only. Compare both original engines."""
    facts, _, hints = read_facts(folder)
    ensure(not hints, 'unexpected hints')
    w = load_workbook(folder/XLS)
    for sheet in w:
        for k, v in sheet.iter_rows(min_col=1, max_col=2, values_only=True):
            if str(k).startswith('签批归档 '):
                fields = v.split(' / ')
                for i in (3, 5):
                    fields[i] = int(fields[i])
                facts['signatures'][k.split()[-1]] = tuple(fields)
    facts['time_lanes'] = []
    panel, rows = w['区域底册'], []
    for m in panel.merged_cells.ranges:
        if m.min_row >= 6 and m.min_col == m.max_col == 1:
            for r in range(m.min_row, m.max_row+1):
                rows.append((panel.cell(m.min_row, 1).value, *(panel.cell(r,c).value for c in (2,3,4))))
    queue = list(w['签核台账'].iter_rows(min_row=6, max_row=29, max_col=5, values_only=True))
    w.close()
    text = '\n'.join(t for lines in u.values() for t in lines)
    normal, = re.findall(r'以 (S-\d+) 为常规', text)
    number, = re.findall(r'授权线为合计(.)份（含）', text)
    regs = dict(panel=rows, queue=queue, memos=parse_memos(folder/PPT),
                threshold='一二三四五六七八九'.index(number)+1, default=normal)
    selected = resolve(regs)
    ensure(selected == independent(regs), 'Python/SQLite disagree')
    got = trajectory(mapped(facts, selected), plan()[2][:1], verify=True)[0]
    ensure(json.loads(json.dumps(got)) == {k:state[k] for k in got}, 'frozen trajectory drift')
    return dict(published=sorted(got['live']), total=got['total'], worlds=len(got['worlds']),
                views=len(got['items']), python_sqlite_equal=True, same_as_frozen=True,
                verified_fields=sorted(got), threshold=regs['threshold'])


def graph_proof(original, folder, arm):
    # The original guidance input_map still contains the older procedural text.
    # Bind its labels to the *frozen* B text, never to an unverified candidate.
    bindings = read(original/'bindings.json')
    mapping = read(original/'input_map.json')
    obs = native.read_observations(original/'initial', bindings)
    frozen = {o['node_id']:o['value'] for o in obs}
    stale = sorted(k for k,v in mapping['policies'].items() if frozen[k] != v)
    mapping['policies'] = {k:frozen[k] for k in mapping['policies']}
    if arm == 'Co-Path':
        a,b = CHANGES[DOC,'word/document.xml']
        key = 'conflict.rule.routing'
        ensure(mapping['policies'][key].count(a)==1, 'original routing text')
        mapping['policies'][key] = mapping['policies'][key].replace(a,b)
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        for part in ('T1', 'graph.json', 'bindings.json'):
            (root/part).symlink_to((original/part).resolve())
        (root/'initial').symlink_to(folder.resolve())
        write(root/'input_map.json', mapping)
        proof = verify_graph(root, [read(root/'T1/state.json')])
    return dict(verified=proof, original_procedural_labels_rebound_to_frozen_B=stale)


def prepare(archive_root, out):
    pins = sources(archive_root)
    a = archive_root/'p0_4a_effort_20261216'
    t = archive_root/'p0_4b_trajectory_20261216'/'post/p0_4b_trajectory_audit.json'
    b, c = (a/'frozen'/f'{k}_build' for k in 'bc')
    original = archive_root/'guidance_dispersion_20261216/frozen/b_build/bundle'
    locked = {}
    for f in ('graph.json', 'T1/instruction.md', 'T1/state.json', 'T1/expected.json'):
        ensure(digest(b/f) == digest(c/f) == digest(original/f), f)
        locked[f] = digest(b/f)
    out.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(PROTOCOL, out/'protocol.md')
    base = b/'initial'
    ensure(all(digest(base/f)==digest(original/'initial'/f) for f in FILES), 'source B drift')
    base_units = units(base)
    signed = set(SIGNED.findall('\n'.join(base_units['notes'])))
    ensure(len(signed)==24 and len({s.split(' · ')[0] for s in signed})==12, 'signed records')
    arms = {}
    for arm in ARMS:
        p = out/'candidates'/arm/'public'
        if arm == 'Co-Path':
            relocate(base, p)
        else:
            shutil.copytree(base, p)
        shutil.copyfile(b/'T1/instruction.md', p/'instruction.md')
        ensure({f.name for f in p.iterdir()} == set(FILES) | {'instruction.md'}, 'public files')
        delta = diff_check(base, p, arm=='Co-Path')
        u = units(p)
        ensure(clauses(u)==clauses(base_units), 'sentence inventory drift')
        parts = public_parts(p, p/'instruction.md')
        hints = scan(parts)
        markers = [k for k, vs in parts.items() if re.search(
            r'Co-Path|Indep-Path|p0_4c|oracle|difficulty_manifest|ground_truth|expected\.json', ''.join(vs), re.I)]
        ensure(not hints and not markers, (hints,markers))
        text = '\n'.join(v for values in parts.values() for v in values)
        counts = {k:text.count(v) for k,v in {**MAIN,**SPECIAL}.items()}
        ensure(set(counts.values()) == {1} and set(SIGNED.findall(text))==signed, 'rule or signing drift')
        ensure(digest(p/'instruction.md')==locked['T1/instruction.md'], 'task drift')
        arms[arm] = dict(public_sha256={f.name:digest(f) for f in p.iterdir()},
            delta=delta, public_components_checked=len(parts), solver_hints=hints, private_markers=markers,
            unchanged_ledger_and_graph=True, same_sentence_multiset=True, identical_rule_inventory=True,
            sentences_in_compared_slots=clauses(u).total(), tracked_rule_occurrences=counts,
            signed_records=len(signed), graph=graph_proof(original,p,arm), answer=replay(p,u,read(b/'T1/state.json')))
    ensure(arms[ARMS[0]]['answer']==arms[ARMS[1]]['answer'], 'oracle difference')
    gate = dict(sources=pins, trajectory_sha256=digest(t), protocol_sha256=digest(PROTOCOL),
                locked=locked, candidates=arms, checks_passed=True,
                coverage='三处文本按句子多重集比对，其他部件逐字节一致。全包含嵌入文件扫描已登记求解提示和私有标记。不能排除版面显著性、长度或未知捷径。')
    write(out/'equivalence.json',gate)
    return gate
