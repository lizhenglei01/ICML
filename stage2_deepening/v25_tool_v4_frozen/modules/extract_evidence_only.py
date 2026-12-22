#!/usr/bin/env python3
"""Extract public workbook text and cell comments, with no interpretation."""
import argparse,json
from pathlib import Path
from openpyxl import load_workbook

def extract(path):
    wb=load_workbook(path,data_only=False)
    items=[]
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value,str) and c.value.strip():
                    items.append({'sheet':ws.title,'coordinate':c.coordinate,'channel':'cell_text','text':c.value})
                if c.comment and c.comment.text:
                    items.append({'sheet':ws.title,'coordinate':c.coordinate,'channel':'comment','text':c.comment.text})
    return {'file':Path(path).name,'items':items}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('workbook');p.add_argument('-o','--output');a=p.parse_args();s=json.dumps(extract(a.workbook),ensure_ascii=False,indent=2)
    Path(a.output).write_text(s,encoding='utf-8') if a.output else print(s)
