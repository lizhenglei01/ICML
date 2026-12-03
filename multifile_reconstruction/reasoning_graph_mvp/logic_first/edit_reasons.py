"""Collect an edit decision record separately from the Office artifacts."""

import json


LOG_NAME = 'edit_reasons.jsonl'
FIELDS = ('file', 'location', 'before', 'after', 'source', 'reason')


def request_edit_reasons(path=f'/mnt/model-output/{LOG_NAME}'):
    return (
        f'\n\nKeep an edit log in {path}. Before changing or adding any business content, '
        'append one JSON object per affected location, with string fields '
        'file, location, before, after, source, and reason. '
        'Use the original document filename and the exact sheet/cell, slide/object, or section/paragraph. '
        'For an insertion use "<empty>" as before. Cite the relevant source file and location or task instruction. '
        'Explain why the evidence warrants changing this particular location. '
        'List each location even when one operation updates several places. A chart and its data cache are one edit. '
        'Keep this log separate from the Office files. Create an empty log if you make no edits.'
    )


def check_edit_reasons(path, editable, modified):
    """Report log coverage and format without altering the business score."""
    if path.is_symlink() or not path.is_file():
        return {'status': 'missing', 'entry_count': 0, 'unlogged_files': sorted(modified)}
    covered, invalid = set(), []
    entry_count = 0
    try:
        for index, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
            try:
                row = json.loads(line)
                if (not isinstance(row, dict) or set(row) != set(FIELDS)
                        or not all(isinstance(row[key], str) and row[key].strip() for key in FIELDS)
                        or row['file'] not in editable):
                    raise ValueError('Invalid edit record')
            except ValueError:
                invalid.append(index)
            else:
                covered.add(row['file'])
                entry_count += 1
    except (OSError, UnicodeError):
        return {'status': 'unreadable', 'entry_count': 0, 'unlogged_files': sorted(modified)}
    unlogged = sorted(set(modified) - covered)
    return {'status': 'incomplete' if invalid or unlogged else 'present', 'entry_count': entry_count,
            'invalid_lines': invalid, 'unlogged_files': unlogged}
