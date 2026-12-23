"""Classify one workbook using only the approval ledger or a status comment."""
from openpyxl import load_workbook

def parse(path):
    with open(path, 'rb') as stream:
        book = load_workbook(stream, keep_links=False)
    found = []
    if 'Approval_Ledger' in book and book['Approval_Ledger']['A1'].value is not None:
        found.append(book['Approval_Ledger']['A1'].value)
    for sheet in book.worksheets:
        for cell in sheet._cells.values():
            if cell.comment and cell.comment.text.startswith('Status:'):
                found.append(cell.comment.text)
    if len(found) == 1 and found[0] in ('Status: APPR_OK', 'Status: PEND_NO'):
        return found[0][8:]
    return 'AMBIGUOUS'

if __name__ == '__main__':
    import sys
    print(parse(sys.argv[1]))
