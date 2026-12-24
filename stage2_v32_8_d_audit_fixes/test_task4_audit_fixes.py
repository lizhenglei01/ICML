import hashlib
import json
import re
import sys
from tempfile import TemporaryDirectory
from pathlib import Path
from zipfile import ZipFile
sys.dont_write_bytecode = True
import openpyxl
import jsonschema
from approval_loader_v328 import approval_status, PENDING
from enron_slot_counter_v328 import count_slots, KEYS
from collections import Counter
from enron18_offline_compat.offline_check import inspect

ROOT = Path(__file__).resolve().parent
COMPAT = ROOT / 'enron18_offline_compat'


def guard(event, args):
    if event in ('socket.connect','socket.getaddrinfo','subprocess.Popen','os.system'):
        raise AssertionError(event)
    if event == 'open' and isinstance(args[0], str):
        p = Path(args[0]).resolve()
        if p.suffix.lower() in ('.xlsx','.xls','.xlsm') and not p.is_relative_to(tmp):
            raise AssertionError("Non-synthetic workbook")
        assert not any(part.startswith('private_') for part in p.parts)


def read(p):
    return json.loads(p.read_bytes())


def test_slots():
    rows = []
    gates = {'a':True, 'b':True}
    for f in gates:
        for layout, state in sorted(KEYS):
            ident = f+layout+state
            folder = tmp / ident
            folder.mkdir()
            data = (tmp/'sample.xlsx').read_bytes()
            (folder/'input.xlsx').write_bytes(data)
            (folder/'prompt.txt').write_bytes(ident.encode())
            rows.append(dict(family=f, layout=layout, state=state, id=ident,
                             input_sha256=hashlib.sha256(data).hexdigest(),
                             prompt_sha256=hashlib.sha256(ident.encode()).hexdigest()))
    for n, sets, slots in [(0,0,0),(1,0,1),(7,0,7),(8,1,8),(16,2,16)]:
        assert count_slots(rows[:n], gates, tmp) == dict(raw_inputs=n,complete_sets=sets,valid_slots=slots)
    duplicate = rows[:7]+[dict(rows[7],layout=rows[0]['layout'],state=rows[0]['state'])]
    assert count_slots(duplicate,gates,tmp) == dict(raw_inputs=8,complete_sets=0,valid_slots=7)
    assert count_slots(rows[:8],{},tmp)['valid_slots'] == 0
    (tmp/rows[0]['id']/'prompt.txt').write_text('changed')
    assert count_slots(rows[:8],gates,tmp)['complete_sets'] == 0


def test_approval():
    p = tmp/'approval.json'
    obj = b'synthetic'
    e = dict(scope='internal_offline',object_sha256=hashlib.sha256(obj).hexdigest(),
             approver='reviewer_1',approved_at='2024-01-01T00:00:00Z',basis='explicit_approval')
    for entries, data, scope, expected in [
            ([e],obj,e['scope'],'approved'),([],obj,e['scope'],PENDING),
            ([e],b'bad',e['scope'],PENDING),([e],obj,'external_model_input',PENDING),
            ([dict(e,basis='MIT')],obj,e['scope'],PENDING),
            ([dict(e,scope='external_model_input')],obj,'external_model_input','approved')]:
        p.write_text(json.dumps(entries))
        assert approval_status(p,data,scope) == expected
    for key in e:
        p.write_text(json.dumps([{k:v for k,v in e.items() if k != key}]))
        assert approval_status(p,obj,e['scope']) == PENDING


def test_history():
    norm = read(ROOT/'enron_norm_audit.json')
    assert norm['traceback_retained'] is norm['historical_scores_changed'] is False
    assert set(norm['rows']) == {'enron_06','enron_07','enron_10'}
    for row in norm['rows'].values():
        assert row == dict(exception='ValueError', internal_branch=None,
                           branch='run_enron.py:24-25 sanitize → except → h=None',
                           conclusion='规范化失败，原因未核实')
    doc = read(ROOT/'ooxml_rels_inventory_and_c018.json')
    assert set(doc['relationships']) == {'C059','C030','C040'}
    alarm = doc['C018']
    assert (alarm['H_alarms'], alarm['sheet_index_1based'], alarm['cell']) == (1,3,'D33')
    assert alarm['joint_failed_checks'] == ['valid','unique','matched']
    assert Counter(alarm['attempts']) == alarm['counts']
    for tag, web, relative in [('C059',0,6),('C030',11,0),('C040',1,0)]:
        row = doc['relationships'][tag]
        assert set(row) == {'http_display','relative_file','external_workbook','connection',
                            'embedding','macro','other_external'}
        assert all(type(v) is int and v >= 0 for v in row.values())
        assert (row['http_display'],row['relative_file'],sum(row.values())) == (web,relative,web+relative)
    assert doc['C018']['counts'] == {'endpoint':4,'joint or exact parity failed':2,
                                    'unsupported dependency or protected error':2}


def test_compat():
    sys.path.insert(0,str(COMPAT))
    from synthetic import generate
    path = tmp/'sample.xlsx'
    generate(path)
    assert openpyxl.load_workbook(path).active['C1'].data_type == 'f'
    schema = read(COMPAT/'sanitized_schema.json')
    row = inspect(path)
    jsonschema.validate(row,schema)
    assert row == dict(status='parsed',worksheets=1,formulas=1,external_relationships=0,model_calls=0)
    with ZipFile(path,'a') as z:
        z.writestr('xl/worksheets/_rels/sheet1.xml.rels',
                   '<Relationships><Relationship TargetMode="External" Target="hidden"/></Relationships>')
    row = inspect(path)
    jsonschema.validate(row,schema)
    assert row['status'] == 'review' and 'hidden' not in json.dumps(row)
    assert inspect(tmp/'missing')['status'] == 'invalid'
    for name, digest in read(COMPAT/'fingerprints.json')['sha256'].items():
        if '.' in name:
            assert hashlib.sha256((COMPAT/name).read_bytes()).hexdigest() == digest


def test_public():
    patterns = [r'[\w.+-]+@[\w.-]+\.[a-zA-Z]+',
                r'(?i)bearer\s+[a-z0-9._-]{12,}',r'sk-[\w-]{16,}',r'(?i)enron\s+(corp|inc|energy)']
    for file in ROOT.rglob('*'):
        if file.is_file():
            assert file.suffix in {'.py','.json','.md'}
            assert not any(re.search(pattern,file.read_text()) for pattern in patterns),file.name


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    with TemporaryDirectory() as folder:
        tmp = Path(folder).resolve()
        sys.addaudithook(guard)
        test_compat()
        test_slots()
        test_approval()
        test_history()
        test_public()
    print('PASS slots, approval, published summaries, offline preflight, public scan')
