"""Check that a matched Office pair varies only where the standing instruction is displayed."""

import json
import shutil

from .hotel_office import BUSINESS_FILES, grade, snapshot


def verify_pair(root):
    packages = {name: root / name for name in ('adjacent', 'separate')}
    oracles = {name: json.loads((folder / 'private/oracle.json').read_text()) for name, folder in packages.items()}
    guides = {}
    for name, oracle in oracles.items():
        guide, = (row['location'] for row in oracle['bindings'] if row.get('review_guidance'))
        result, = (row['location'] for row in oracle['bindings'] if row['node_id'] == 'issued.note.0')
        if (guide['slide'] == result['slide']) != (name == 'adjacent'):
            raise ValueError('Review guidance is not on the intended slide')
        guides[name] = guide
    evidence = oracles['adjacent']['evidence_checks']
    if evidence != oracles['separate']['evidence_checks']:
        raise ValueError('Moving the guidance changed the expected answers')
    guide_truth, = (row for row in evidence if row['node_id'] == 'issued.note.1')
    result_truth, = (row for row in evidence if row['node_id'] == 'issued.note.0')
    if guide_truth['before'] != guide_truth['after'] or result_truth['before'] == result_truth['after']:
        raise ValueError('Pair must contain one enduring instruction and one obsolete conclusion')

    ppt = BUSINESS_FILES['ppt']
    def without_guidance(folder, location):
        state = snapshot(folder, tuple(BUSINESS_FILES.values()))
        page = f"{ppt}:slide:{location['slide']}:"
        shape = page + f"shape:{location['shape']}:"
        state[page + 'shape_count'] -= 1
        return {key: value for key, value in state.items() if not key.startswith(shape)}

    for version in ('public', 'private/reference'):
        left, right = (packages[name] / version for name in packages)
        if without_guidance(left, guides['adjacent']) != without_guidance(right, guides['separate']):
            raise ValueError('Native Office objects other than the guidance differ between versions')
        for file in ('instruction.md', BUSINESS_FILES['excel'], BUSINESS_FILES['word']):
            if (left / file).is_file() and (left / file).read_bytes() != (right / file).read_bytes():
                if file == 'instruction.md':
                    raise ValueError('Matched tasks have different instructions')
                shutil.copy2(left / file, right / file)
    if not grade(packages['separate'] / 'private/reference', oracles['separate'])['pass']:
        raise ValueError('Matched reference stopped passing after freezing identical attachments')
    return {'passed': True, 'only_native_object_relocated': 'issued.note.1',
            'guidance_slides': {key: location['slide'] + 1 for key, location in guides.items()},
            'changed_conclusion': result_truth, 'protected_guidance': guide_truth}
