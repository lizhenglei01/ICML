from __future__ import annotations
import hashlib, json, random, shutil, subprocess, tempfile, os, re
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from openpyxl import load_workbook

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def norm(v):
    if isinstance(v, (int, float, Decimal)) and (not isinstance(v, bool)):
        return ('n', Decimal(str(v)).normalize())
    return ('s', str(v).strip())

def cellkey(v):
    if isinstance(v, str) and v.startswith('=+'):
        v = '=' + v[2:]
    if hasattr(v, '__dict__'):
        return (type(v).__name__, tuple(sorted(v.__dict__.items())))
    return norm(v)

def numeric_cells(path):
    w = load_workbook(path, data_only=False, read_only=True)
    out = {}
    for s in w:
        for row in s.iter_rows():
            for c in row:
                if isinstance(c.value, (int, float)) and (not isinstance(c.value, bool)):
                    out[f'{s.title}!{c.coordinate}'] = c.value
    w.close()
    return out

def classify_s2_error(actual, expected):
    if isinstance(actual, (int, float, Decimal)) and (not isinstance(actual, bool)) and isinstance(expected, str) and expected.startswith('='):
        return 'hardcode'
    if not isinstance(actual, str) or not actual.startswith('='):
        return 'unknown'
    if '!' in actual and '!' not in str(expected):
        return 'crossref'
    body = actual.strip()[1:].lstrip('+').replace(' ', '')
    depth = 0
    parts = []
    start = 0
    for i, ch in enumerate(body):
        if ch == '(':
            depth += 1
        elif ch == ')':
            depth -= 1
        elif ch == '+' and depth == 0:
            parts.append(body[start:i])
            start = i + 1
    parts.append(body[start:])

    def unparen(value):
        value = value.strip()
        while value.startswith('(') and value.endswith(')'):
            depth = 0
            ok = True
            for i, ch in enumerate(value):
                depth += ch == '('
                depth -= ch == ')'
                if depth == 0 and i < len(value) - 1:
                    ok = False
                    break
            if not ok:
                break
            value = value[1:-1].strip()
        return value
    if len(parts) == 2 and unparen(parts[0]) == unparen(parts[1]):
        return 'double'
    return 'unknown'

def numerical_overlap(src, dst):
    a = {norm(v) for v in numeric_cells(src).values()}
    b = {norm(v) for v in numeric_cells(dst).values()}
    return a & b
