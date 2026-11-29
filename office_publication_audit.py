"""Audit failed Office submissions with native readback and isolated format probes."""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory

from openpyxl import load_workbook

from automatic_business_eval import grade_submission, source_unchanged
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_office import read_observations
from research_archive import Archive, ROOT, digest, read, refresh_docs, verify_inventory, write


PHASES = {'A': 'AB', 'B': 'AB', 'C': 'C', 'D': 'D', 'E': 'EF', 'F': 'EF'}


def printed_roster(package, oracle):
    binding = next(row for row in oracle['bindings'] if row['node_id'] == 'issued.roster')
    text = read_observations(package, [binding])[0]['value']
    return set(text.split(', ')) if text else set()


def flags(package, oracle):
    bindings = [row for row in oracle['bindings'] if row['node_id'].startswith(('issued.excel.', 'issued.ppt.'))]
    observed = read_observations(package, bindings)
    return {kind: sorted(row['label'].split(' · ', 1)[0] for row in observed
                         if row['location']['kind'] == kind and row['value'] is True)
            for kind in ('cell', 'table', 'chart_cache', 'chart_workbook')}


def representation_probe(case, submission, frozen, oracle):
    before = load_workbook(case / 'public/review.xlsx')
    work = load_workbook(submission / 'review.xlsx')
    reference = load_workbook(case / 'private/reference/review.xlsx')
    edits = []
    for binding in oracle['bindings']:
        if not binding['node_id'].startswith('issued.excel.'):
            continue
        location = binding['location']
        sheet, address = location['sheet'], location['cell']
        cell = work[sheet][address]
        if cell.value != '未通过 / Fail' or reference[sheet][address].value != '复核 / Review':
            continue
        baseline = before[sheet][address].value
        replacement = reference[sheet][address].value
        edits.append({'sheet': sheet, 'cell': address, 'before': baseline, 'submitted': cell.value,
                      'expected': replacement, 'decision_changed': baseline != replacement})
        cell.value = replacement
    if not edits:
        return None
    fingerprint = digest(submission / 'review.xlsx')
    with TemporaryDirectory() as temp:
        checked = Path(temp) / 'submission'
        copytree(submission, checked)
        work.save(checked / 'review.xlsx')
        score = grade_submission(checked, oracle, frozen)
        observed = flags(checked, oracle)
    if fingerprint != digest(submission / 'review.xlsx'):
        raise ValueError('The original submission changed during the probe')
    return {'edits': edits, 'restored_existing_cells': [row['cell'] for row in edits if not row['decision_changed']],
            'pass': score['pass'], 'score_groups': score['groups'], 'flags': observed}


def audit(study, summary, out):
    study, out = study.resolve(), out.resolve()
    frozen_manifest = read(ROOT / 'experiments/automatic_business_difficulty_study/manifest.json')
    if study.name != frozen_manifest['run_id']:
        raise ValueError('Expected the archived six-condition study')
    verify_inventory(study, frozen_manifest['private_archive']['inventory_sha256'])
    records, details = [], {}
    for row in read(summary)['trials']:
        if row['reviewed_native_pass'] is not False:
            continue
        domain, variant, route = row['domain'], row['variant'], row['route']
        task = f'{domain}__{variant}'
        phase = study / 'runs' / PHASES[variant]
        trial = phase / route / task
        case = study / 'construction/matched' / domain / variant
        frozen = read(phase / 'plan.json')['packages'][task] | {'package': str(case)}
        native = read(trial / 'run.json')
        submission = trial / 'submission'
        if not source_unchanged(frozen) or any(digest(submission / name) != sha for name, sha in native['submission_sha256'].items()):
            raise ValueError(f'Frozen or submitted files differ for {route}/{task}')
        oracle = read(case / 'private' / frozen['oracle_file'])
        official = read(trial / 'native_evaluation.json')
        if grade_submission(submission, oracle, frozen) != official or official['pass']:
            raise ValueError(f'The recorded failure did not replay for {route}/{task}')
        old = case / 'public'
        expected = printed_roster(case / 'private/reference', oracle)
        word = printed_roster(submission, oracle)
        if expected != word:
            raise ValueError(f'Unexpected Word roster error for {route}/{task}')
        probe = representation_probe(case, submission, frozen, oracle)
        observed = probe['flags'] if probe else flags(submission, oracle)
        comparison = {**row, 'word_roster': sorted(word), 'status_flags': observed}
        if probe and probe['pass']:
            protected = probe['restored_existing_cells']
            comparison.update(classification='overedit_and_unclear_encoding' if protected else 'unclear_encoding_only',
                              changed_excel_cells=[item['cell'] for item in probe['edits']],
                              unchanged_business_cells_rewritten=protected, normalization_passes=True)
        elif domain == 'finance':
            gt = read(case / 'private/truth.json')
            qualified = sorted(item['owning_center_ref'] for item in gt['nodes']['qualified_centers']['after'])
            if any(marks != qualified for marks in observed.values()) or set(qualified) == expected:
                raise ValueError('Finance flags do not match the pre-rank set')
            comparison.update(classification='ambiguous_publication_status', matched_alternative='pre_rank_qualification')
        elif domain == 'logistics':
            gt = read(case / 'private/truth.json')
            universe = {item['route_id'] for item in gt['nodes']['delivery_routes']['after']}
            if any(marks != sorted(universe - expected) for marks in observed.values()):
                raise ValueError('Logistics flags do not match the complement of the review roster')
            comparison.update(classification='ambiguous_publication_status', matched_alternative='not_on_review_list')
        else:
            raise ValueError(f'Unclassified failure {route}/{task}: an independent review is required')
        key = f'{route}/{task}'
        details[key] = {'representation_probe': probe, 'original_roster': sorted(printed_roster(old, oracle)),
                        'archived_score_sha256': digest(trial / 'native_evaluation.json'),
                        'archived_prompt_sha256': digest(case / 'public/instruction.md')}
        records.append(comparison)

    counts = Counter(row['classification'] for row in records)
    out.mkdir(parents=True, exist_ok=False)
    write(out / 'audit_evidence.json', details)
    control = ROOT / 'experiments/finance_f_header_control/test_summary.json'
    archive = Archive('office_publication_failure_audit', out.name)
    archive.tree(out, 'diagnostics', 'native_comparison_and_isolated_format_probes')
    write(archive.public / 'test_summary.json', {'audited': len(records), 'classes': dict(counts), 'records': records})
    archive.seal('Office 发布状态失分审计', 'office_publication_failure_audit', {
        'prior_study_id': study.name, 'prior_score_sha256': digest(summary),
        'prior_inventory_sha256': frozen_manifest['private_archive']['inventory_sha256'],
        'finance_label_control_sha256': digest(control), 'historical_scores_replaced': False,
    })
    verify_inventory(archive.private, read(archive.public / 'manifest.json')['private_archive']['inventory_sha256'])
    refresh_docs()
    print(dict(counts), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', required=True, type=Path)
    parser.add_argument('--summary', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    audit(args.study, args.summary, args.out)
