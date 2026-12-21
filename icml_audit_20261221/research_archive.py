from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from shutil import copyfile
import subprocess
import sys
import tarfile
from zipfile import BadZipFile

def read(path):
    return json.loads(path.read_text(encoding='utf-8'))

def digest(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()

def verify_inventory(path, expected_digest=None):
    receipt = path / 'inventory.json'
    if expected_digest and digest(receipt) != expected_digest:
        raise ValueError('Private inventory hash differs from the public manifest')
    for name, record in read(receipt).items():
        relative = Path(name)
        target = path / relative
        if relative.is_absolute() or '..' in relative.parts or target.is_symlink() or (not target.is_file()):
            raise ValueError(f'Invalid archived path: {name}')
        if target.stat().st_size != record['bytes'] or digest(target) != record['sha256']:
            raise ValueError(f'Evidence hash differs: {name}')
