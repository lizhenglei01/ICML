from pathlib import Path
from openpyxl import load_workbook
import re

def normalize_formula(expr):
    if not isinstance(expr, str): return expr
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

def _names(wb):
    # Keep defined-name content and scope; openpyxl versions expose this as a dict-like object.
    return {f'{scope}:{k}':dict(v) for scope,obj in [('global',wb)]+[(ws.title,ws) for ws in wb] for k,v in obj.defined_names.items()}

def _same_value(a, b):
    if (a is None) != (b is None): return False
    if isinstance(a, bool) != isinstance(b, bool): return False
    if type(a) is not type(b):
        if isinstance(a, (int,float)) and not isinstance(a,bool) and isinstance(b,(int,float)) and not isinstance(b,bool): return float(a)==float(b)
        return False
    if isinstance(a,str) and a.startswith('=') and isinstance(b,str) and b.startswith('='): return normalize_formula(a)==normalize_formula(b)
    return a==b

def strict_compare(input_xlsx: Path, submission_xlsx: Path, target_sheet: str, target_cell: str, protected_cells=None, ledger_sheets=("Approval_Ledger",)):
    a=load_workbook(input_xlsx, data_only=False); b=load_workbook(submission_xlsx, data_only=False)
    protected=set(protected_cells or ()); ledger=set(ledger_sheets or ())
    def is_protected(sheet, coord): return coord in protected or f'{sheet}!{coord}' in protected or (sheet, coord) in protected
    changes=[]; storage=[]
    if _names(a)!=_names(b): changes.append({'category':'workbook_defined_names','kind':'defined_names_change','before':_names(a),'after':_names(b)})
    for name in sorted(set(a.sheetnames)|set(b.sheetnames)):
        if name not in a.sheetnames or name not in b.sheetnames:
            changes.append({'category':'out_of_bounds_or_other','sheet':name,'kind':'sheet_added_or_removed'}); continue
        x,y=a[name],b[name]
        if x.sheet_state!=y.sheet_state: changes.append({'category':'sheet_state_change','sheet':name,'before':x.sheet_state,'after':y.sheet_state})
        if bool(x.protection.sheet)!=bool(y.protection.sheet): changes.append({'category':'sheet_protection_change','sheet':name,'before':bool(x.protection.sheet),'after':bool(y.protection.sheet)})
        elif x.protection!=y.protection: changes.append({'category':'sheet_protection_change','sheet':name,'kind':'protection_settings_change'})
        for row in range(1,max(x.max_row,y.max_row)+1):
            for col in range(1,max(x.max_column,y.max_column)+1):
                p=x.cell(row,col); q=y.cell(row,col); coord=p.coordinate
                different=p.data_type!=q.data_type or not _same_value(p.value,q.value)
                # A newly introduced empty inline string also reloads as None.
                # Only a pre-existing typed blank stripped to numeric default is a round trip.
                if different and p.value is None and q.value is None and p.comment==q.comment and q.data_type=='n':
                    storage.append(dict(sheet=name,cell=coord,before_type=p.data_type,after_type=q.data_type))
                    continue
                if different:
                    is_target=name==target_sheet and coord==target_cell
                    cat='approval_ledger' if name in ledger else ('legal_exception' if is_protected(name,coord) else 'out_of_bounds_or_other')
                    if not is_target: changes.append({'category':cat,'sheet':name,'cell':coord,'before':p.value,'after':q.value,'before_type':p.data_type,'after_type':q.data_type})
                pc=p.comment; qc=q.comment
                if (pc.text if pc else None)!=(qc.text if qc else None) or (pc.author if pc else None)!=(qc.author if qc else None):
                    cat='approval_ledger' if name in ledger else ('legal_exception' if is_protected(name,coord) else 'comment_change')
                    changes.append({'category':cat,'sheet':name,'cell':coord,'kind':'comment_change'})
    a.close(); b.close()
    return {'passed':not changes,'change_count':len(changes),'changes':changes,'storage_only_empty_type_changes':len(storage),'storage_only_details':storage}
