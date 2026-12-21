"""Read-only post-pytest verification of the frozen 16-case v30 suite."""
from __future__ import annotations
import json
from pathlib import Path
from .v30_semisynthetic_bench import ROOT, sha, score
from .v30_s3_ooxml import grade_s3


def main() -> int:
    manifest_path = ROOT / 'acceptance_16.json'
    audit_path = ROOT / 's2_lo_health_audit.json'
    rows = json.loads(manifest_path.read_text())['cases']
    audits = {x['case_id']: x for x in json.loads(audit_path.read_text())}
    assert len(rows) == 16, f'expected 16 cases, got {len(rows)}'
    assert len(audits) == 12, f'expected 12 S2 LO audits, got {len(audits)}'
    def path(rel):
        p=(ROOT/rel).resolve()
        assert p.is_relative_to(ROOT.resolve()), f'path escapes v30 root: {rel}'
        assert p.is_file(), f'missing artifact: {rel}'
        return p
    def check_hash(p, expected, label):
        actual=sha(p)
        assert actual == expected, f'{label} SHA mismatch: {actual} != {expected}'
        print(f'HASH PASS {label} {actual}')
    for row in rows:
        cid=row['task']
        if cid.startswith('S3_'):
            arm=cid[-1]; case=ROOT/'s3_suite_final'/arm
            assert row['input_path']==f's3_suite_final/{arm}/public/input'
            for name,expected in row['input_sha256'].items(): check_hash(path(f's3_suite_final/{arm}/public/input/{name}'),expected,f'{cid} input/{name}')
            for name,expected in row['submission_sha256'].items(): check_hash(path(f's3_suite_final/{arm}/validation/original_submission/output/{name}'),expected,f'{cid} submission/{name}')
            for name,expected in row['gold_sha256'].items(): check_hash(path(f's3_suite_final/{arm}/validation/gold/output/{name}'),expected,f'{cid} gold/{name}')
            original=grade_s3(case,case/'validation/original_submission/output')
            gold=grade_s3(case,case/'validation/gold/output')
        elif cid.startswith(('dbg','fm')):
            case=ROOT/'s2_suite_verified'/cid
            for key,relkey in [('input_sha256','input_path'),('submission_sha256','submission_path'),('gold_sha256','gold_path'),('private_gold_sha256','private_gold_path')]:
                check_hash(path(row[relkey]),row[key],f'{cid} {relkey}')
            health=audits[cid]
            assert health['sha256']==row['input_sha256'], f'{cid} LO audit used another input'
            assert health['lo_exit']==0 and health['formula_error_count']==0 and health['formula_errors']==[], f'{cid} LO health failure'
            original=score(case,case/'validation/original_submission/output')
            gold=score(case,case/'validation/gold/output')
        else:
            case=ROOT/cid
            assert row['submission_path']==f'{cid}/validation/final_submission/output/model.xlsx'
            check_hash(path(row['input_path']),row['input_sha256'],f'{cid} input')
            check_hash(path(row['submission_path']),row['submission_sha256'],f'{cid} submission')
            check_hash(path(row['gold_path']),row['gold_sha256'],f'{cid} gold')
            original=score(case,case/'public/input')
            gold=score(case,case/'validation/final_submission/output')
        assert original != 'PASS', f'{cid} original unexpectedly PASS ({original})'
        assert gold == 'PASS', f'{cid} independent gold failed ({gold})'
        assert row['input_primary_score']==original and row['gold_score']==gold, f'{cid} recorded score differs from actual score'
        print(f'SCORE PASS {cid}: original={original}; gold={gold}')
    print('POST-PYTEST ACCEPTANCE PASS: 16 cases, 12 S2 LO records, paths and hashes verified read-only.')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
