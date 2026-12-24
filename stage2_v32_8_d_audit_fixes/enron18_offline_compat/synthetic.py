from pathlib import Path
import json
import sys
from zipfile import ZipFile
from offline_check import inspect, NS


def generate(path):
    office = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    package = 'http://schemas.openxmlformats.org/package/2006/'
    mime = 'application/vnd.openxmlformats-officedocument.'
    with ZipFile(path, 'x') as z:
        z.writestr('[Content_Types].xml', f'''<Types xmlns="{package}content-types">
        <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
        <Default Extension="xml" ContentType="application/xml"/>
        <Override PartName="/xl/workbook.xml" ContentType="{mime}spreadsheetml.sheet.main+xml"/>
        <Override PartName="/xl/worksheets/sheet1.xml" ContentType="{mime}spreadsheetml.worksheet+xml"/></Types>''')
        for name, kind, target in [('_rels/.rels','officeDocument','xl/workbook.xml'),
                                   ('xl/_rels/workbook.xml.rels','worksheet','worksheets/sheet1.xml')]:
            z.writestr(name, f'<Relationships xmlns="{package}relationships"><Relationship Id="rId1" Type="{office}/{kind}" Target="{target}"/></Relationships>')
        z.writestr('xl/workbook.xml', f'<workbook xmlns="{NS[1:-1]}" xmlns:r="{office}"><sheets><sheet name="S1" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr('xl/worksheets/sheet1.xml', f'''<worksheet xmlns="{NS[1:-1]}"><sheetData>
        <row r="1"><c r="A1"><v>2</v></c><c r="B1"><v>3</v></c>
        <c r="C1"><f>SUM(A1:B1)</f><v>5</v></c></row></sheetData></worksheet>''')


if __name__ == '__main__':
    try:
        path = Path(sys.argv[1])
        generate(path)
        row = inspect(path)
        assert row['status'] == 'parsed' and row['formulas'] == 1
        print(json.dumps(row))
    except Exception:
        sys.exit('Synthetic check failed')
