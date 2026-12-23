"""Independent public-workbook parser; deliberately never imports/reads private_gt.json."""
from pathlib import Path
from openpyxl import load_workbook
ROOT=Path(__file__).resolve().parent
def parse(path):
    wb=load_workbook(path,data_only=False,read_only=False)
    facts=[]
    for ws in wb.worksheets:
        if not ws.title.startswith('Ops_'): continue
        for row in ws.iter_rows():
            for cell in row:
                bits=[]
                if isinstance(cell.value,str): bits.append(cell.value)
                if cell.comment and isinstance(cell.comment.text,str): bits.append(cell.comment.text)
                for text in bits:
                    if text.startswith('Approval status: '):
                        status=text.split(';',1)[0].removeprefix('Approval status: ').strip()
                        if status in ('Draft','Approved'): facts.append(status)
    wb.close()
    if len(facts)!=1: return 'AMBIGUOUS'
    return 'FAULTY' if facts[0]=='Draft' else 'HEALTHY'
