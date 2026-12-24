"""Caller supplies a trusted, independent manifest and the actual object bytes."""
import json
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker

SCHEMA = json.loads(Path(__file__).with_name('approval_manifest_schema.json').read_text())
VALIDATOR = Draft202012Validator(SCHEMA, format_checker=FormatChecker())
PENDING = 'pending_approval'


def unique_fields(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError
    return dict(pairs)


def approval_status(manifest, data, scope):
    try:
        entries = json.loads(Path(manifest).read_bytes(), object_pairs_hook=unique_fields)
        if not VALIDATOR.is_valid(entries):
            return PENDING
        digest = sha256(data).hexdigest()
        matches = [e for e in entries if e['scope'] == scope and e['object_sha256'] == digest]
        if len(matches) == 1:
            stamp = datetime.fromisoformat(matches[0]['approved_at'].replace('Z', '+00:00'))
            if stamp.tzinfo and stamp <= datetime.now(timezone.utc):
                return 'approved'
    except (OSError, ValueError, TypeError, OverflowError):
        pass
    return PENDING
