"""Static, local OOXML preflight. No extraction, evaluation or link resolution."""
import json
import sys
from zipfile import ZipFile
from xml.etree import ElementTree as ET

NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'


def inspect(path):
    result = dict(status='invalid', worksheets=0, formulas=0, external_relationships=0,
                  model_calls=0)
    try:
        with ZipFile(path) as z:
            names = z.namelist()
            if len(names) != len(set(names)) or sum(i.file_size for i in z.infolist()) > 64000000:
                return result

            def xml(name):
                raw = z.read(name)
                if b'<!DOCTYPE' in raw or b'\0' in raw:
                    raise ValueError
                return ET.fromstring(raw)

            xml('[Content_Types].xml')
            xml('_rels/.rels')
            workbook = xml('xl/workbook.xml')
            sheets = workbook.findall(NS+'sheets/'+NS+'sheet')
            if workbook.tag != NS+'workbook' or not sheets:
                return result
            rels = {r.get('Id'): r for r in xml('xl/_rels/workbook.xml.rels')}
            seen = set()
            for sheet in sheets:
                rid = sheet.attrib['{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id']
                rel = rels[rid]
                target = rel.attrib['Target']
                name = target[1:] if target.startswith('/') else 'xl/'+target
                if (name in seen or not rel.attrib['Type'].endswith('/worksheet')
                        or not name.startswith('xl/worksheets/') or '..' in name):
                    return result
                tree = xml(name)
                if tree.tag != NS+'worksheet' or tree.find(NS+'sheetData') is None:
                    return result
                seen.add(name)
                result['formulas'] += sum(1 for _ in tree.iter(NS+'f'))
            result['worksheets'] = len(seen)
            review = False
            for name in names:
                if name.endswith('.rels'):
                    for r in xml(name):
                        result['external_relationships'] += int(r.get('TargetMode') == 'External')
                        review |= r.get('Type','').split('/')[-1].lower() in {
                            'externallink','connections','oleobject','package','vbaproject','querytable'}
            result['status'] = 'review' if review or result['external_relationships'] else 'parsed'
    except Exception:
        result['status'] = 'invalid'
    return result


if __name__ == '__main__':
    row = inspect(sys.argv[1] if len(sys.argv) == 2 else '')
    print(json.dumps(row, sort_keys=True))
    sys.exit({'parsed':0, 'review':2, 'invalid':1}[row['status']])
