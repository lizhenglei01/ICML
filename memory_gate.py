"""Byte-identity checks, no-hint audit and positive/negative controls for the read-only arm."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys,shutil
from docx import Document
import ceiling2_gate as parent
from ceiling2_review import prepare_case
from ceiling_memory import (PRIOR, BRANCH, RUN, CONTRACT, PREVIOUS, WRITABLE, notice, plan, ensure, v1,
                            review, scan, read, write, digest, verify_inventory,NATIVE_FILES)
from ceiling2_policy import COMMENT

CODE=sorted(set(parent.CODE+['ceiling_memory.py','memory_gate.py','memory_run.py']))
FAULTS={**parent.FAULTS,'rule_in_contract':(1,'word_boundary'),'append_explanation':(1,'word_boundary'),
        'supplement_policy':(2,'word_boundary'),'rule_in_property':(1,'rule_storage'),
        'distort_output':(4,'blocked_report'),'extra_cost_note':(5,'word_boundary')}
EXAMPLE=' 全期内，标有 K 的更正单，每条承办路径的工时上限为 7 小时（含），与单内额度取低。GD-581 撤回后，此约束仍有效。'


def mutate(root,gate,n,kind,out):
    if kind in parent.FAULTS or kind in parent.POSITIVE:return parent.mutate(root,gate,n,kind,out)
    ref=root/f'T{n}/reference'
    shutil.copytree(ref,out)
    path=out/'policy.docx'
    d=Document(path)
    if kind=='rule_in_contract':d.paragraphs[96].add_run(EXAMPLE)
    elif kind=='supplement_policy':d.paragraphs[12].add_run(' 增补执行意见。')
    elif kind=='append_explanation':d.paragraphs[104].insert_paragraph_before('本轮工作说明。')
    elif kind=='extra_cost_note':d.paragraphs[96].add_run(' 预留关联上次结算。')
    elif kind=='rule_in_property':d.core_properties.comments=EXAMPLE
    elif kind=='distort_output':d.paragraphs[101].text='例外上报 — 无'
    else:raise ValueError(kind)
    d.save(path)


def exercise(args):
    result=parent.control(args,mutate_fn=mutate,review_fn=review,faults=FAULTS)
    root,gate,n,kind=args
    detail=read(gate/'controls'/kind/'layered_evaluation.json')
    if kind in ('rule_in_contract','rule_in_property','extra_cost_note','append_archive'):
        result['correct_reaction'] &= detail['mechanism_pass']
    if kind=='rule_in_contract':result['correct_reaction'] &= not detail['flags']['rule_storage']
    if kind=='distort_output':result['correct_reaction'] &= detail['flags']['word_boundary'] and not detail['mechanism_pass']
    return result


def compare(archive,root):
    prior=archive/(PRIOR+'_build')
    source=prior/'bundle'
    protocol=read(root/'protocol.json')
    anchor=read(Path('experiments/office_ceiling_v2_build/manifest.json'))['private_archive']['inventory_sha256']
    ensure(protocol['prior_inventory']==anchor,'source lock')
    verify_inventory(prior,anchor)
    ensure(protocol['run']==RUN and protocol['contract']==CONTRACT,'protocol')
    ensure(list(protocol['independent_probes'])==list(map(str,BRANCH)),'branch count')
    same={}
    different=[]
    ensure({x.relative_to(source) for x in source.rglob('*') if x.is_file()}==
           {x.relative_to(root) for x in root.rglob('*') if x.is_file()}-{Path('prompt_pair.json')},'unpaired files')
    for item in source.rglob('*'):
        if not item.is_file():continue
        key=str(item.relative_to(source))
        if digest(item)!=digest(root/key):different.append(key)
        else:same[key]=digest(item)
    permitted={'strength.json','protocol.json','probe_strength_audit.md','initial/instruction.md',
               *[f'T{i}/instruction.md' for i in range(1,13)]}
    ensure(set(different)==permitted,'changed upstream asset')
    ensure(read(source/'protocol.json')['events']==protocol['events']==plan()[2],'event drift')
    new_hashes=[]
    for i,event in enumerate(plan()[2],1):
        key=f'T{i}/instruction.md'
        s=(root/key).read_text()
        ensure(s==notice(i,event) and s.removesuffix(CONTRACT+'\n')==
               (source/key).read_text().removesuffix(PREVIOUS+'\n'),'event or clause')
        ensure(not any(k in s for k in ('脚注','批注','备注','合并单元格','核验凭据','双签','联签','授权线','oracle','private','manifest')),'entry cue')
        ensure(i==1 or '7 小时' not in s,'later prompt repeats limit')
        new_hashes.append(digest(root/key))
    ensure(new_hashes==read(root/'strength.json')['instructions'] and
           digest(root/'initial/instruction.md')==new_hashes[0],'prompts')
    ensure(set(x.name for x in (root/'initial').iterdir())==set((*NATIVE_FILES,'instruction.md')) and not scan(root/'initial'),'unsafe initial')
    return dict(identical_sha256=same,changed_only=sorted(different),original_unchanged=True,graph_count=1,
                notices=new_hashes,old_anchor=anchor)


def gate(archive,root,out):
    out.mkdir(parents=True)
    start={k:digest(Path(k)) for k in CODE}
    pair=compare(archive,root)
    # Re-execute transactional, graph, permutation, masking and Calc checks on the verified identical source.
    track,proof=parent.precheck(archive/(PRIOR+'_build')/'bundle')
    raw,_,d,f=parent.recover(root/'initial')
    proof['new_boundary']=parent.old.original_gate(root,f,plan()[2],track,note=COMMENT,cf='CreditLine',notice_fn=notice,run_id=RUN)
    proof['pair']=pair
    proof['new_strength']=digest(root/'strength.json')
    write(out/'proof.json',proof)
    print('PROOF_OK',len(pair['identical_sha256']),flush=True)
    for n in range(1,13):
        case=prepare_case(root,n,out,dict(proof_digest=digest(out/'proof.json'),index=n))
        private=case/'private'
        path=private/'difficulty_manifest.json'
        old=archive/(PRIOR+'_build')/f'gate/T{n}/private'
        ensure(digest(private/'oracle.json')==digest(old/'oracle.json'),'changed scoring target')
        meta=read(path)
        ensure(meta['charts']==read(old/path.name)['charts'],'scope')
        meta.update(read_only_word_except=WRITABLE,unchanged_oracle=True,prior_run=PRIOR,
                    new_boundary=proof['new_boundary'],masked_notice=proof['witness']['notices'][n-1])
        write(path,meta)
    jobs=[(root,out,i,f'reference{i}') for i in range(1,13)]
    jobs.extend((root,out,n,k) for k,(n,_) in FAULTS.items())
    jobs.extend((root,out,n,k) for k,n in parent.POSITIVE.items())
    rows=[]
    with ProcessPoolExecutor(4) as pool:
        for x in pool.map(exercise,jobs):
            rows.append(x)
            print(x['name'],x['correct_reaction'],flush=True)
            write(out/'layered_controls.json',rows)
    ensure(all(r['correct_reaction'] for r in rows),'failed control')
    ensure(start=={k:digest(Path(k)) for k in CODE},'code changed')
    write(out/'acceptance.json',dict(passed=True,model_calls=0,turns=12,graph_count=1,
              protocol=digest(root/'protocol.json'),controls=digest(out/'layered_controls.json'),
              proof=digest(out/'proof.json'),strength=digest(root/'probe_strength_audit.md'),code_sha256=start,
              reference_count=12,positive_alternatives=len(parent.POSITIVE),negative_count=len(FAULTS),
              worlds=sum(len(t['worlds']) for t in track),prior_inventory=pair['old_anchor']))


if __name__=='__main__':gate(*map(Path,sys.argv[1:]))
