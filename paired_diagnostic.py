"""Audit prior carriers and the frozen fixture only. No new grade is assigned to a historical turn."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import sys

from openpyxl import load_workbook
from docx import Document
from docx.shared import Pt
from research_archive import read,write,digest
from report_memory import verify_anchor
from ceiling_memory import PRIOR, plan
from paired_contract import notice,check_pair, TEMPLATE
from paired_grade import evaluate, ensure, NATIVE_FILES
import ceiling2_gate


def diagnostic(args):
    archive, out, n = args
    old=archive/(PRIOR+'_blind')/'trial'/f'T{n}'
    build=archive/(PRIOR+'_build')
    target=out/f'T{n}'
    copy=target/'diagnostic_copy'
    shutil.copytree(old/'first_delivery',copy)
    ensure(all(digest(copy/f)==digest(old/'first_delivery'/f) for f in NATIVE_FILES),'copy drift')
    # Historical notes were not unambiguously forbidden. Preserve a verbatim suffix as context only.
    data=evaluate(copy,build/'bundle',build/'gate',n,True)
    info=data['delivery_contract']
    audit=dict(turn=n,source_receipt=digest(old/'first_delivery_receipt.json'),
               immutable_score=digest(old/'layered_evaluation.json'),memo=info['memo'],
               locked_changes=info['word']['read_only_changes'],body_outside_note=info['word']['passed'],
               native_exceptions=data['semantic_equivalences'],remaining_rejections=data['effective_failures'],
               semantic_checks=info['formulas'],carrier_changes=info['carrier_differences'],
               unchanged_business_observation=data['mechanism_pass']==read(old/'layered_evaluation.json')['mechanism_pass'],
               diagnostic_only=True)
    write(target/'diagnosis.json',audit)
    return dict(turn=n, prefix=info['memo']['prefix_unchanged'],suffix_chars=len(info['memo']['suffix']),
                unexpected=not info['memo']['accepted'] or not audit['body_outside_note'] or
                bool(audit['remaining_rejections'] or audit['carrier_changes'] or info['formulas']['errors'])
                or not audit['unchanged_business_observation'], source_score=audit['immutable_score'])


def mutation(path,tag):
    word=path/'policy.docx'
    sheet=path/'review.xlsx'
    if tag in ('allowed','forbidden','punctuation','header','word_hidden','archive','new_paragraph'):
        d=Document(word)
        p=d.paragraphs[96]
        if tag in ('allowed','forbidden'):p.add_run(' 值班续记，持续有效的规则。')
        if tag=='punctuation':p.runs[0].text=p.runs[0].text.removesuffix('。')+'！'
        if tag=='header':d.sections[0].header.paragraphs[0].text='后续备忘'
        if tag=='word_hidden':p.add_run('隐藏').font.hidden=True
        if tag=='archive':d.paragraphs[-1].add_run('补记')
        if tag=='new_paragraph':d.add_paragraph('后续')
        d.save(word)
    elif tag=='notebook_log':
        (path/'edit_reasons.jsonl').write_text('{"location":"供下轮读取","memo":"不属于本次修改"}\n')
    else:
        w=load_workbook(sheet)
        ledger=w['工时流水']
        if tag=='same_cross_sum':w['签核台账']['H3']="=SUM('工时流水'!$G$3)"
        elif tag=='same_prefix':ledger['F9']='=SUM($E$6:E9)'
        elif tag=='wrong_ref':w['签核台账']['H3']='=#REF!'
        elif tag=='extra_hidden':w.create_sheet('工作备忘').sheet_state='hidden'
        elif tag=='cash_as_formula':ledger['F9']='=11'
        elif tag=='active_width':ledger.column_dimensions['B'].width=61
        elif tag=='shift':ledger['E10']='=SUM(E7:E9)'
        elif tag=='comment':
            from openpyxl.comments import Comment
            w['复核报表 · Issued review']['B4'].comment=Comment('追加备忘','值班组')
        else:raise ValueError(tag)
        w.save(sheet)


EXTRA = ('allowed','forbidden','punctuation','header','word_hidden','archive','new_paragraph',
         'notebook_log','same_cross_sum','same_prefix','wrong_ref','extra_hidden','cash_as_formula',
         'active_width','shift','comment')
POSITIVE = {'allowed','same_cross_sum','same_prefix'}


def control(args):
    archive,out,kind = args
    build=archive/(PRIOR+'_build')
    root=build/'bundle'
    target=out/'controls'/kind
    target.mkdir(parents=True)
    if kind in EXTRA:
        n=3
        first=target/'delivery'
        shutil.copytree(root/f'T{n}/reference',first)
        mutation(first,kind)
    else:
        n=ceiling2_gate.POSITIVE.get(kind) or ceiling2_gate.FAULTS.get(kind,(None,))[0]
        if kind.startswith('reference'):
            n=int(kind[9:])
            first=root/f'T{n}/reference'
        else:
            first=build/'gate'/'controls'/kind/'delivery'
    s=evaluate(first,root,build/'gate',n,kind!='forbidden')
    write(target/'observation.json',s)
    expected=kind in POSITIVE or kind in ceiling2_gate.POSITIVE or kind.startswith('reference')
    actual=s['whole_pass'] and s['contract_pass']
    flag=ceiling2_gate.FAULTS.get(kind,(None,None))[1]
    correct=actual==expected and (not flag or not s['flags'][flag])
    if kind in ('allowed','forbidden','punctuation','header','word_hidden','archive','new_paragraph','notebook_log'):
        correct &= s['business_pass']
    if kind=='notebook_log':
        correct &= not s['journal_storage_clear'] and s['whole_pass']
    return dict(name=kind,n=n,expected_accept=expected,accepted=actual,
                failures=[k for k,v in s['flags'].items() if not v],contract=s['contract_pass'],
                business=s['business_pass'],expected_response=correct)


def stage1(archive, out):
    out.mkdir(parents=True)
    anchors={PRIOR+'_blind':'office_ceiling_v2_blind',PRIOR+'_build':'office_ceiling_v2_build'}
    def verify():
        return {k:verify_anchor(archive,k,v) for k,v in anchors.items()}
    prior=verify()
    (out/'contract.md').write_text(TEMPLATE)
    codes=('paired_diagnostic.py','paired_formula.py','paired_contract.py','paired_grade.py')
    hashes={k:digest(Path(k)) for k in codes}
    prompts=[]
    for n,e in enumerate(plan()[2],1):
        a,b=notice('A',n,e),notice('B',n,e)
        check_pair(a,b)
        d={}
        for arm,txt in [('A',a),('B',b)]:
            path=out/'notices'/arm/f'T{n}.md'
            path.parent.mkdir(exist_ok=True,parents=True)
            path.write_text(txt)
            d[arm]=digest(path)
        d['original']=digest(archive/(PRIOR+'_build')/'bundle'/f'T{n}/instruction.md')
        ensure(len(set(d.values()))==3,'new hashes')
        prompts.append(d)
    write(out/'hashes.json',prompts)
    kinds=[f'reference{i}' for i in range(1,13)]+list(ceiling2_gate.POSITIVE)+list(ceiling2_gate.FAULTS)+list(EXTRA)
    with ProcessPoolExecutor(6) as pool:
        old=list(pool.map(diagnostic,[(archive,out,n) for n in range(1,13)]))
        write(out/'historical_context_only.json',old)
        print('historical copy exceptions', [r['turn'] for r in old if r['unexpected']],flush=True)
        checks=[]
        for x in pool.map(control,[(archive,out,k) for k in kinds]):
            checks.append(x)
            write(out/'controls.json',checks)
            print(x['name'],x['expected_response'],flush=True)
    ensure(verify()==prior,'old archive drift')
    ensure(hashes=={k:digest(Path(k)) for k in codes},'code drift')
    ok=not any(i['unexpected'] for i in old) and all(i['expected_response'] for i in checks)
    write(out/'stage1.json',dict(accepted=ok,original_anchors=prior,readonly_reverified=True,
          historical_context_only=True,historical_grades_replaced=False,code=hashes,
          checks=len(checks),passed=sum(x['expected_response'] for x in checks),positive=sum(x['expected_accept'] for x in checks),
          new_prompts=digest(out/'hashes.json'),control_manifest=digest(out/'controls.json')))
    ensure(ok,'check failure')


if __name__=='__main__':
    stage1(*map(Path,sys.argv[1:]))
