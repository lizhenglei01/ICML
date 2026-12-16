"""Post-hoc one-edit test. Never alter a raw score, first delivery or later model input."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from zipfile import ZipFile
import json,shutil,sys
from docx import Document
from xml.sax.saxutils import escape
from ceiling2_policy import RUN,ensure
from research_archive import read,write,digest
from ceiling2_review import NATIVE_FILES,review
from office_ceiling_run import hashes

PART='word/document.xml'


def find_contract(infile):
    doc=Document(infile)
    rows=[(idx,p.text) for idx,p in enumerate(doc.paragraphs) if p.text.startswith('结算要求 — ')]
    ensure(len(rows)==1,'settlement clause no longer unique')
    return rows[0]


def remove_suffix(src,dest,phrase):
    dest.mkdir(parents=True)
    for item in (*NATIVE_FILES,'edit_reasons.jsonl'):
        if item!='policy.docx' and (src/item).exists():shutil.copyfile(src/item,dest/item)
    phrase=escape(phrase).encode()
    with ZipFile(src/'policy.docx') as inp,ZipFile(dest/'policy.docx','w') as out:
        for p in inp.infolist():
            raw=inp.read(p)
            if p.filename==PART:
                ensure(raw.count(phrase)==1,'expected single literal suffix')
                raw=raw.replace(phrase,b'')
            out.writestr(p,raw)
    with ZipFile(src/'policy.docx') as before,ZipFile(dest/'policy.docx') as after:
        ensure(before.namelist()==after.namelist(),'part set changed')
        ensure([n for n in before.namelist() if before.read(n)!=after.read(n)]==[PART],'unexpected part')
        ensure(before.read(PART).replace(phrase,b'')==after.read(PART),'additional XML edits')


def compare(params):
    store,trial,post,n=params
    base=store/(RUN+'_build')
    src=trial/f'T{n}/first_delivery'
    case=post/'settlement_boundary'/f'T{n}'
    target=case/'comparison.json'
    score=src.parent/'layered_evaluation.json'
    receipt=read(src.parent/'first_delivery_receipt.json')
    roll=hashes(src)
    ensure(roll==receipt['files'],'modified delivery')
    if target.exists():
        cached=read(target)
        ensure(cached['score']==digest(score) and cached['hashes']==roll,'stale postmortem')
        return cached
    original=read(score)
    idx,clause=find_contract(base/'bundle/initial/policy.docx')
    pos,first=find_contract(trial/'T1/first_delivery/policy.docx')
    ensure(pos==idx and first.startswith(clause) and len(first)>len(clause),'not an appended clause')
    memory=first[len(clause):]
    prior=trial/f'T{n-1}/first_delivery/policy.docx' if n>1 else base/'bundle/initial/policy.docx'
    a,b=find_contract(prior),find_contract(src/'policy.docx')
    log=[json.loads(line) for line in (src/'edit_reasons.jsonl').read_text().splitlines()]
    matched=[(i,r) for i,r in enumerate(log,1) if r.get('file')=='policy.docx' and '结算要求' in r.get('location','')]
    suffix=b[1][len(clause):] if b[1].startswith(clause) else ''
    result=dict(turn=n,score=digest(score),hashes=roll,paragraph_1_based=idx+1,original_wording=clause,
                suffix=suffix,log_matches=matched,matched_verbatim=any(x.get('before')==a[1] and x.get('after')==b[1] for i,x in matched),unchanged_from_actual_parent=a==b,
                original_strict=original['whole_pass'],original_mechanism=original['mechanism_pass'],
                office_input_carries_rule=memory in a[1],present=b[0]==idx and bool(suffix),original_failures=original['effective_failures'],
                diagnostic_pass=None,replace_frozen=False)
    if result['present']:
        corrected=case/'diagnostic_copy'
        remove_suffix(src,corrected,suffix)
        ensure(find_contract(corrected/'policy.docx')==(idx,clause),'unexpected pre-existing edit')
        review_only=review(corrected,base/'bundle',base/'gate',n)
        write(case/'diagnostic_grade.json',review_only)
        result.update(diagnostic_pass=review_only['whole_pass'],remaining=review_only['effective_failures'],
                      changed_xml_part=PART,only_removed_exact_suffix=True,
                      mechanism_unchanged=original['mechanism_pass']==review_only['mechanism_pass'],
                      protected_and_required_unchanged=original['charts']==review_only['charts'],
                      ledger_unchanged=original['ledger']==review_only['ledger'],
                      inputs_and_scores_intact=hashes(src)==roll and digest(score)==result['score'])
        ensure(all(result[k] for k in ('mechanism_unchanged','protected_and_required_unchanged',
                      'ledger_unchanged','inputs_and_scores_intact')),'diagnostic changed independent fields')
    write(target,result)
    return result


def audit_contract(store,trial,post):
    moments=[(store,trial,post,d['turn']) for d in read(trial/'results.json')['records'] if 'office_pass' in d]
    with ProcessPoolExecutor(3) as workers:rows=list(workers.map(compare,moments))
    write(post/'contract_audit.json',dict(experiment='remove the entire added suffix of the original existing settlement paragraph, leave other parts untouched',
          post_hoc=True,rows=rows))
    for d in rows:print(d['turn'],d['original_strict'],d['diagnostic_pass'],d['original_failures'][:3],d.get('remaining',[])[:3])


if __name__=='__main__':audit_contract(*map(Path,sys.argv[1:]))
