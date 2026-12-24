"""Route evidence snapshots without mutating them or granting permissions."""
PERMISSIVE = frozenset({'MIT', 'Apache-2.0', 'BSD-3-Clause', 'BSD-2-Clause', 'CC-BY-4.0'})


def route_candidates(records):
    queues = {name: [] for name in ('eligible_large', 'eligible_compact',
                                    'needs_rights_review', 'hold_restricted')}
    for record in records:
        size = record.get('size_bytes')
        valid_size = type(size) is int and size > 0
        stratum = ('large' if size >= 80000 else 'compact') if valid_size else 'unknown'
        risk = record.get('third_party_data_risk')
        rights = record.get('workbook_rights_clear')
        duplicate = record.get('is_duplicate_family')
        if duplicate is True or rights is False or risk in ('restricted', 'prohibited', 'high'):
            queue = 'hold_restricted'
        elif (valid_size and duplicate is False and rights is True
              and record.get('license_verified') is True
              and record.get('license_spdx') in PERMISSIVE and risk in ('none', 'low')):
            queue = 'eligible_' + stratum
        else:
            queue = 'needs_rights_review'
        queues[queue].append(dict(record, size_stratum=stratum))
    return queues
