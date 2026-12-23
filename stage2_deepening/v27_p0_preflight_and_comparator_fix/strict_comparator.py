from pathlib import Path
from openpyxl import load_workbook
import re

def normalize_formula(expr):
    if not isinstance(expr, str): return expr
    # Preserve quoted literals byte-for-byte; normalize numeric tokens elsewhere.
    out=[]; i=0
    while i < len(expr):
        if expr[i]=='"':
            j=i+1
            while j<len(expr):
                if expr[j]=='"':
                    if j+1<len(expr) and expr[j+1]=='"': j+=2; continue
                    j+=1; break
                j+=1
            out.append(expr[i:j]); i=j
        else:
            m=re.match(r'(?:\d+\.\d*|\.\d+|\d+)(?:[Ee][+-]?\d+)?',expr[i:])
            if m:
                token=m.group(0)
                try: out.append(format(float(token),'.15g'))
                except ValueError: out.append(token)
                i+=len(token)
            else: out.append(expr[i]); i+=1
    return ''.join(out)

def _v(v): return normalize_formula(v) if isinstance(v,str) and v.startswith('=') else v

def strict_compare(input_xlsx: Path, submission_xlsx: Path, target_sheet: str, target_cell: str, protected_cells=None, ledger_sheets=("Approval_Ledger",)):
    a=load_workbook(input_xlsx, data_only=False); b=load_workbook(submission_xlsx, data_only=False)
    protected=set(protected_cells or ()); ledger=set(ledger_sheets or ())
    # Accept legacy coordinate-only keys plus exact sheet-qualified keys.
    def is_protected(sheet, coord):
        return coord in protected or f'{sheet}!{coord}' in protected or (sheet, coord) in protected
    changes=[]; names=set(a.sheetnames)|set(b.sheetnames)
    for name in sorted(names):
        if name not in a.sheetnames or name not in b.sheetnames:
            changes.append({'category':'out_of_bounds_or_other','sheet':name,'kind':'sheet_added_or_removed'}); continue
        x,y=a[name],b[name]
        if x.sheet_state!=y.sheet_state: changes.append({'category':'sheet_state_change','sheet':name,'before':x.sheet_state,'after':y.sheet_state})
        maxr=max(x.max_row,y.max_row); maxc=max(x.max_column,y.max_column)
        for row in range(1,maxr+1):
            for col in range(1,maxc+1):
                p=x.cell(row,col); q=y.cell(row,col); coord=p.coordinate
                if p.value!=q.value and not (isinstance(p.value,str) and p.value.startswith('=') and isinstance(q.value,str) and q.value.startswith('=') and _v(p.value)==_v(q.value)):
                    is_target=name==target_sheet and coord==target_cell
                    cat='approval_ledger' if name in ledger else ('legal_exception' if is_protected(name, coord) else 'out_of_bounds_or_other')
                    if not is_target: changes.append({'category':cat,'sheet':name,'cell':coord,'before':p.value,'after':q.value})
                if (p.comment.text if p.comment else None)!=(q.comment.text if q.comment else None) or (p.comment.author if p.comment else None)!=(q.comment.author if q.comment else None):
                    cat='approval_ledger' if name in ledger else ('legal_exception' if is_protected(name, coord) else 'comment_change')
                    changes.append({'category':cat,'sheet':name,'cell':coord,'kind':'comment_change'})
    return {'passed':not changes,'change_count':len(changes),'changes':changes}
