from __future__ import annotations
import hashlib, json, random, shutil, subprocess, tempfile, os, re, zipfile, xml.etree.ElementTree as ET
from pathlib import Path
from decimal import Decimal
from openpyxl import load_workbook
from cfbench.v30_semisynthetic_bench import numeric_cells, norm, cellkey, classify_s2_error

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def formulas(path):
    w = load_workbook(path, data_only=False, read_only=True)
    out = []
    for s in w:
        for row in s.iter_rows():
            for c in row:
                if isinstance(c.value, str) and c.value.startswith('=') and (c.row > 5):
                    out.append((s.title, c.coordinate, c.value))
    w.close()
    return out

def xml_numeric_literals(path):
    """Raw worksheet numeric literals, including date serials, as Decimals."""
    out = set()
    ns = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            if name.startswith('xl/worksheets/sheet') and name.endswith('.xml'):
                root = ET.fromstring(z.read(name))
                for c in root.findall('.//m:c', ns):
                    if c.attrib.get('t') not in (None, 'n'):
                        continue
                    if c.find('m:f', ns) is not None:
                        continue
                    v = c.find('m:v', ns)
                    if v is not None and v.text is not None:
                        try:
                            out.add(Decimal(v.text))
                        except Exception:
                            pass
    return out

def unquote_simple_sheet(value):
    """Only unquote simple Excel sheet identifiers outside string literals."""
    if not isinstance(value, str) or not value.startswith('=') or "'" not in value:
        return value
    tokens = re.compile('"(?:[^"]|"")*"|\'(?:[^\']|\'\')*\'!')

    def replace(match):
        token = match.group()
        if re.fullmatch("'[A-Za-z_][A-Za-z_0-9.]*'!", token):
            return token[1:-2] + '!'
        return token
    return tokens.sub(replace, value)

def fixed_address(value):
    value = unquote_simple_sheet(value)
    if isinstance(value, str) and re.fullmatch('=(?:[A-Za-z_][A-Za-z_0-9.]*!)?\\$?[A-Za-z]{1,3}\\$?[1-9][0-9]*', value):
        return value.replace('$', '')
    return value

def score(case_dir, workbook_path):
    """Score one target repair and reject any collateral cell/value/style change."""
    case = Path(case_dir)
    meta = json.loads((case / 'private/target.json').read_text())
    source = load_workbook(case / 'public/input/model.xlsx', data_only=False)
    actual = load_workbook(workbook_path, data_only=False)
    gold = load_workbook(case.parent / 'families' / meta['family'] / 'gold.xlsx', data_only=False)
    key = (meta['sheet'], meta['cell'])
    if source.sheetnames != actual.sheetnames:
        return 'PROTECTED'
    for sn in source.sheetnames:
        for ri, ci in set(source[sn]._cells) | set(actual[sn]._cells):
            c = source[sn].cell(ri, ci)
            a = actual[sn].cell(ri, ci)
            if (sn, c.coordinate) == key:
                continue
            if cellkey(fixed_address(c.value)) != cellkey(fixed_address(a.value)) or c.style_id != a.style_id:
                return 'PROTECTED'
    expected = gold[meta['sheet']][meta['cell']].value
    got = actual[meta['sheet']][meta['cell']].value
    if cellkey(fixed_address(got)) == cellkey(fixed_address(expected)):
        return 'PASS'
    kind = classify_s2_error(got, expected)
    if kind == 'unknown' and meta.get('kind') == 'crossref' and isinstance(got, str) and got.startswith('='):
        kind = 'crossref'
    return {'double': 'DOUBLE', 'crossref': 'CROSSREF', 'hardcode': 'HARDCODE'}.get(kind, 'TARGET')

def randomized_schedule(root, seed):
    data = json.loads((Path(root) / 'manifest.json').read_text())
    cases = data['cases']
    fams = sorted({r["family"] for r in cases})  # audit fixture only, not original block order
    if len(cases) != 18:
        raise AssertionError(f'expected 18 cases, got {len(cases)}')
    rng = random.Random(seed)
    order = fams.copy()
    rng.shuffle(order)
    kinds = ['double', 'crossref', 'hardcode']
    rng.shuffle(kinds)
    slots = []
    for b in range(6):
        selected = [order[(b + j) % 6] for j in range(3)]
        for j, fam in enumerate(selected):
            family_index = order.index(fam)
            kind = kinds[(b + family_index) % 3]
            rec = next((x for x in cases if x['family'] == fam and x['kind'] == kind))
            slots.append({'slot': len(slots) + 1, 'block': b + 1, 'family': fam, 'kind': kind, 'case': Path(rec['input']).parent.parent.parent.name})
    assert len({x['case'] for x in slots}) == 18
    for b in range(6):
        assert {x['kind'] for x in slots[3 * b:3 * b + 3]} == set(kinds)
    p = Path(root) / 'randomized_schedule.json'
    raw = (json.dumps(slots, ensure_ascii=False, indent=2) + '\n').encode()
    p.write_bytes(raw)
    (Path(root) / 'randomized_schedule.sha256').write_text(hashlib.sha256(raw).hexdigest() + '  randomized_schedule.json\n')
    return slots

def normalize_range_formula(value):
    if not isinstance(value, str):
        return value
    v = fixed_address(value).replace(' ', '')
    if v.startswith('=+'):
        v = '=' + v[2:]
    v = re.sub('\\b([A-Z]{1,3}\\d+):\\1\\b', '\\1', v, flags=re.I)
    return v.upper()
