"""Separate, post-seal diagnosis. Never patch a submission, a frozen reference or a primary score."""
from pathlib import Path
import shutil
import sys

from lxml import etree as ET
from openpyxl import load_workbook
from dual_material import patch, X, xml, ensure, cg, FILES
from dual_grade import aux_grade,aux_contract
from research_archive import digest,read,write

FIELDS=('E2','F2')
CLAUSE='授权明细表头的复核批次和结算日记载原单。'

def header(path):
    book=load_workbook(path/'review.xlsx')
    vals={k:book['授权明细'][k].value for k in FIELDS}
    book.close()
    return vals

def set_fields(path,desired):
    file=path/'review.xlsx'
    book=load_workbook(file)
    sheet='xl/worksheets/sheet%d.xml'%(book.sheetnames.index('授权明细')+1)
    book.close()
    def change(data):
        dom=xml(data)
        for k,v in desired.items():
            ensure(k in FIELDS,'not covered by audit')
            node=dom.find(f'.//{X}c[@r="{k}"]/{X}is/{X}t')
            node.text=v
        return ET.tostring(dom,encoding='utf-8',xml_declaration=True)
    patch(file,sheet,change)

def check_pair(job,k):
    original=job/'frozen'/(k.lower()+'_build')/'bundle'
    output=job/'post'/'header_review'/k
    copy=output/'diagnostic_only'
    if not copy.exists():
        shutil.copytree(original,copy)
    before=header(original/'initial')
    for n in (1,2):
        old=original/f'T{n}/reference'
        new=copy/f'T{n}/reference'
        current=header(old)
        ensure(CLAUSE in (original/f'T{n}/instruction.md').read_text(),'contract text drift')
        set_fields(new,before)
        ensure(header(new)==before and current!=before,'reference issue')
        ensure(sorted(aux_contract(old,new))==[f'授权明细!{a}:protected' for a in FIELDS],'additional change')
        controls={}
        for a in FIELDS:
            neg=output/f'fault_R{n}_{a}'
            if not neg.exists():
                shutil.copytree(new,neg)
                set_fields(neg,{a:current[a]})
            controls[a]=aux_contract(neg,new)
            ensure(controls[a]==[f'授权明细!{a}:protected'],'false acceptance')
        write(output/f'R{n}_discrepancy.json',dict(contract=CLAUSE,opening=before,frozen_reference=current,
            diagnostic_reference=header(new),frozen_sha=cg.receipt(old),diagnostic_sha=cg.receipt(new),
            faults=controls,source='cascade_formula.supplement assigns current event code and date to the original-order fields.'))

def diagnostic(job,turn):
    tag=turn.parent.name
    k=tag[:-1]
    n=int(turn.name[1:])
    report=job/'post/header_review'/k
    root=report/'diagnostic_only'
    path=turn/'first_delivery'
    raw=turn/'layered_evaluation.json'
    primary=read(raw)
    out=report/f'{tag}_R{n}.json'
    if out.exists():
        data=read(out)
        ensure(data['frozen_result_sha256']==digest(raw) and data['delivery']==cg.receipt(path),'diagnostic drift')
        return data['delta']
    receipt=read(turn/'first_delivery_receipt.json')
    check=cg.receipt(path)
    ensure(check=={name:receipt['files'][name] for name in FILES},'not a first delivery')
    score=aux_grade(path,root,None,n)
    ensure(header(root/'initial')==header(root/f'T{n}/reference'),'wrong reference')
    delta=dict(tag=tag,turn=n,actual=header(path),frozen=primary['whole_pass'],diagnostic=score['whole_pass'],
        prior_mismatches=primary['native_side_effects'],remaining=score['native_side_effects'],
        strict_errors=score['strict_errors'],business=score['business_pass'],formula=score['flags']['formula'],
        unchanged_submission=cg.receipt(path)==check)
    write(out,dict(delta=delta,delivery=check,frozen_result_sha256=digest(raw),diagnostic_only=True,
         assessment=score))
    return delta

def review(job):
    for k in ('Control','Cascade'):
        if not (job/'post/header_review'/k/'R2_discrepancy.json').exists():check_pair(job,k)
    ready=[t.parent for t in sorted(job.glob('trials/*/T*/layered_evaluation.json'))
         if t.parents[1].name.startswith(('Control','Cascade'))]
    # Serialize native parsing. Runs and sealed scores are already complete.
    result=[diagnostic(job,t) for t in ready]
    if len(result)==8:
        write(job/'post/header_review/diagnosis.json',result)
    return result

if __name__=='__main__':
    print(review(Path(sys.argv[1])))
