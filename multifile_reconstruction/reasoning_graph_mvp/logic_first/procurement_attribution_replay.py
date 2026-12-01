"""Reuse frozen procurement facts at the evidence and Office packaging stages."""
from __future__ import annotations

from pathlib import Path
import re
from shutil import copyfile
from tempfile import TemporaryDirectory

from ...build import digest
from .attribution_office import RECORDS, render_records, verify_pair
from .hotel_graph import read_json, save_json
from .program_operators import require

PUBLIC_FILES = (RECORDS, 'template.xlsx', 'instruction.md')


def build_frozen_procurement(source, root):
    """Preserve the original record text, ordering, template and private answer."""
    source, root = Path(source), Path(root)
    require(not root.exists(), 'Choose a new procurement replay output directory')
    freeze = read_json(source / 'freeze.json')

    def frozen_file(name):
        path = source / name
        require(digest(path) == freeze.get(name), f'Frozen procurement input changed: {name}')
        return path

    truth = read_json(frozen_file('private/gt.json'))
    contract = read_json(frozen_file('private/source_check.json'))
    cases = read_json(source / 'desks.json')
    require(set(cases) == set(truth) and bool(cases), 'Procurement case index differs from the frozen truth')
    root.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=root.parent, prefix='.procurement-') as work:
        pending = Path(work) / 'replay'
        summaries = {}
        for case, desks in cases.items():
            require(re.fullmatch(r'[a-zA-Z0-9_-]+', case) and len(desks) == 2
                    and all(re.fullmatch(r'desk[0-9]+', desk) for desk in desks),
                    'Invalid frozen procurement case or desk name')
            case_truth = truth[case]
            for site, row in case_truth['rows'].items():
                tags = {record['tag'] for record in case_truth['records'].values() if record['site'] == site}
                require(len(tags) == 1, f'{case}: expected one source meeting per site')
                expected = row['truth']
                require(contract[tags.pop()] == [site, *(expected[field] for field in
                        ('decision', 'quantity', 'action', 'owner', 'date'))],
                        f'{case}: frozen truth differs from the independent source check')
            summaries[case] = render_case(pending / case, desks, case_truth, frozen_file)
        summary = {'passed': True, 'material_mode': 'frozen_procurement_attribution',
                   'source_run': source.name, 'cases': summaries}
        save_json(pending / 'summary.json', summary)
        pending.rename(root)
    return summary


def render_case(root, desks, truth, frozen_file):
    a, b = desks
    raw_grouped = frozen_file(f'desks/{a}/records.txt').read_text(encoding='utf-8').splitlines()
    raw_mixed = frozen_file(f'desks/{b}/records.txt').read_text(encoding='utf-8').splitlines()
    records = []
    for line in raw_mixed:
        rid, text = line.split('\t', 1)
        original = truth['records'][rid]
        require(text == original['text'], f'Frozen procurement record differs from source: {rid}')
        records.append({'public_id': rid, 'owner_key': original['site'], 'text': text})
    require({record['public_id'] for record in records} == set(truth['records']),
            'Office replay must include every frozen record')
    sites = sorted(truth['rows'])
    for arm, desk in zip(('A', 'B'), desks, strict=True):
        public = root / arm / 'public'
        public.mkdir(parents=True)
        copyfile(frozen_file(f'desks/{desk}/task.txt'), public / 'instruction.md')
        copyfile(frozen_file(f'desks/{desk}/template.xlsx'), public / 'template.xlsx')
        render_records(public / RECORDS, records, sites if arm == 'A' else None,
                       evidence_mode='procurement-replay')
    hashes, grouped, mixed = verify_pair(root, public_names=PUBLIC_FILES)
    require([f"{item['public_id']}\t{item['text']}" for item in mixed] == raw_mixed,
            'Office replay changed mixed record text or order')
    grouped_lines = []
    last_heading = None
    for item in grouped:
        heading = item['heading']
        if heading != last_heading:
            grouped_lines.append(f'[{heading}]')
            last_heading = heading
        grouped_lines.append(f"{item['public_id']}\t{item['text']}")
    require(grouped_lines == raw_grouped, 'Office replay changed the grouped records')
    save_json(root / 'private' / 'attribution_contract.json', truth)
    return {'record_count': len(records), 'site_count': len(sites), 'public_sha256': hashes}
