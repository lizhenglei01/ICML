#!/usr/bin/env python3
"""Naive Draft-token baseline; reports matches only, without recommendations."""
import argparse,json,re
from pathlib import Path
from openpyxl import load_workbook
PAT=re.compile(r'\bdraft\b',re.I)
def run(path):
    wb=load_workbook(path,data_only=False); hits=[]
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                texts=[c.value if isinstance(c.value,str) else '', c.comment.text if c.comment else '']
                if any(PAT.search(t) for t in texts): hits.append({'sheet':ws.title,'coordinate':c.coordinate,'text':' | '.join(t for t in texts if t)})
    return {'file':Path(path).name,'matches':hits,'count':len(hits)}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('workbook');p.add_argument('-o','--output');a=p.parse_args();s=json.dumps(run(a.workbook),ensure_ascii=False,indent=2)
    Path(a.output).write_text(s,encoding='utf-8') if a.output else print(s)
