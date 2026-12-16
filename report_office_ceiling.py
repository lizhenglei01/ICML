"""Read first deliveries and raw scores without changing either. No model calls."""
from pathlib import Path
from collections import Counter
import sys
import json
from docx import Document
from openpyxl import load_workbook
from research_archive import Archive,verify_inventory,git,read,write,digest
from office_ceiling_logic import RUN,ensure,sha
from office_ceiling_run import hashes,NATIVE_FILES,LOG
from office_ceiling_review import escalation
from chart_scope_factorial import chart_readback
from office_ceiling_material import native


def audit(archive,folder,*,run_id=RUN,build_label="office_ceiling_build"):
    build=archive/(run_id+'_build')
    root=build/'bundle'
    build_meta=read(Path('experiments')/build_label/'manifest.json')
    data=read(folder/'results.json')
    version=read(folder/'run.json')
    ensure(version['build_hash']==build_meta['private_archive']['inventory_sha256'],'build inventory')
    initial={k:digest(root/'initial'/k) for k in NATIVE_FILES}
    first=read(root/'original.json')
    graph=read(root/'graph.json')
    items=read(root/'bindings.json')
    line=None
    rows=[]
    last=initial
    prior_charts=chart_readback(root/'initial',dict(bindings=items))
    for n,item in enumerate(data['records'],1):
        turn=folder/f'T{n}'
        delivery=turn/'first_delivery'
        receipt=read(turn/'first_delivery_receipt.json')
        ensure(sha(receipt)==item['receipt'] and receipt['files']==hashes(delivery),'delivery integrity')
        ensure(receipt['inputs']==last and receipt['parent']==line and
               receipt['notice_sha256']==digest(root/f'T{n}/instruction.md'),'turn linkage')
        line=sha(receipt)
        last={k:v for k,v in receipt['files'].items() if k in NATIVE_FILES}
        state=read(root/f'T{n}/state.json')
        row=dict(turn=n,event=state['raw']['id'],receipt=line,submitted=item['submitted'],duration=item['seconds'],
                 calls=item['tool_events'],usage=item['usage'],hashes=last)
        rows.append(row)
        if not (turn/'layered_evaluation.json').exists():continue
        raw=read(turn/'layered_evaluation.json')
        logs=read(turn/'log_audit.json')
        manifest=read(build/f'gate/T{n}/private/difficulty_manifest.json')
        expected=read(root/f'T{n}/expected.json')
        sheet=load_workbook(delivery/'review.xlsx')
        s=sheet['工时流水']
        flags=sheet['复核报表 · Issued review']
        present=[]
        for k,h in enumerate(graph['entities'],5):
            if flags['B'+str(k)].value==1:present.append(h)
        location=[s.cell(n+6,i).value for i in range(2,7)]
        summary=[s.cell(n+7,i).value for i in range(2,7)]
        detail=dict(current=location,subtotal=summary,pointer=s['G3' if n>=3 else 'H3'].value,
                    changes=[c.value for c in s['E'][5:6+n]])
        detail['total']=sum(detail['changes']) if all(type(x) in (int,float) for x in detail['changes']) else None
        evidence={k.value:k.offset(column=1).value for k in sheet['凭据补录']['B'][5:11]}
        sheet.close()
        p=Document(delivery/'policy.docx')
        paragraphs={r['node_id']:p.paragraphs[r['location']['paragraph']].text.partition(native.TEXT_SEPARATOR)[2]
                    for r in items if r['location']['kind']=='paragraph' and r['role']=='output'}
        actual=chart_readback(delivery,dict(bindings=items))
        ensure(len(actual)==12 and all(len(v)==3 for v in actual.values()),'chart coverage')
        observed={};parts=Counter();mismatches=[]
        for view,triplet in actual.items():
            goal=manifest['charts'][view]['expected']
            status={name:values==goal for name,values in triplet.items()}
            actual_motion={name:triplet[name]!=prior_charts[view][name] for name in triplet}
            for kind,ok in status.items():
                parts[kind]+=ok
                ensure(ok==raw['charts'][view]['parts'][kind]['correct'],'chart readback')
            if not all(status.values()):mismatches.append(view)
            observed[view]=dict(wanted=goal,observed=triplet,correct=status,
                                changed_from_actual_parent=actual_motion,expected_change=manifest['charts'][view]['required'])
        prior_charts=actual
        ensure(set(mismatches)==set(raw['wrong_required']+raw['wrong_protected']),'chart totals')
        report=escalation(paragraphs['batch.holds'])
        reviewed=report==state['holds']
        ensure(reviewed==raw['flags']['blocked_report'],'report')
        entries=[]
        if (delivery/LOG).exists():
            for i,text in enumerate((delivery/LOG).read_text().splitlines(),1):
                try:record=json.loads(text)
                except ValueError:continue
                if not isinstance(record,dict):continue
                entries.append([i,record.get('file'),record.get('location')])
        row.update(whole_pass=raw['whole_pass'],mechanism_pass=raw['mechanism_pass'],flags=raw['flags'],
                   required=len(manifest['required']),protected=len(manifest['protected']),
                   missed=raw['wrong_required'],overedited=raw['wrong_protected'],partial=raw['sync_error'],
                   expected_holds=state['holds'],observed_holds=report,raw_report=paragraphs['batch.holds'],
                   expected_active=state['active'],observed_active=paragraphs['batch.active'],
                   expected_income=state['income'],excel_income=flags['B4'].value,
                   expected_hours=state['total'],ledger=detail,ledger_issues=raw['ledger']['differences'],
                   expected_roster=state['roster'],excel_roster=present,word_roster=paragraphs['issued.roster'],
                   expected_close=expected['batch.close'],word_close=paragraphs['batch.close'],notes=evidence,
                   parts_correct=dict(parts),observed=observed,failures=raw['effective_failures'],
                   raw_native_pass=raw['native']['pass'],log=logs,logged_locations=entries,
                   charges_and_claims=state['items'],bad_references=sorted(set(raw['expected_holds'])^set(raw['observed_holds'] or {})))
    scored=[r for r in rows if 'whole_pass' in r]
    total=dict(one_base_graph=1,sessions=data['unique_sessions'],turns_started=len(rows),submitted=sum(x['submitted'] for x in rows),
               scored=len(scored),strict=sum(r['whole_pass'] for r in scored),mechanism=sum(r['mechanism_pass'] for r in scored),
               raw_native_pass=sum(r['raw_native_pass'] for r in scored),
               required=sum(r['required'] for r in scored),missed=sum(len(r['missed']) for r in scored),
               protected=sum(r['protected'] for r in scored),protected_errors=sum(len(r['overedited']) for r in scored),
               structure_issues=sum(not r['flags']['structure_preserved'] for r in scored),
               correct_channels=sum(sum(r['parts_correct'].values()) for r in scored),channels=36*len(scored),
               logs=sum(r['log']['entry_count'] for r in scored),log_status=dict(Counter(r['log']['status'] for r in scored)),
               seconds=data['seconds'],chain_verified=True,model=version['model'],effort=version['effort'],
               code_commit=version['commit'],build_inventory_sha256=version['build_hash'])
    return dict(summary=total,rows=rows)


def seal(archive,folder,post):
    output=audit(archive,folder)
    ensure(output==read(post/'post_readback.json'),'post-readback must precede sealing')
    ensure(not (archive/(RUN+'_blind')/'inventory.json').exists(),'already sealed')
    a=Archive('office_ceiling_blind',RUN+'_blind',private_root=archive)
    for f in ('results.json','run.json'):a.add(folder/f,'trial/'+f,'trace')
    for t in sorted(folder.glob('T*')):
        for p in sorted(t.rglob('*')):
            if p.is_symlink() or not p.is_file() or 'submission' in p.parts:continue
            role='first_delivery' if p.parent.name=='first_delivery' else 'runner_and_review'
            a.add(p,'trial/'+str(p.relative_to(folder)),role)
    a.tree(post,'post','diagnostic')
    a.add(folder.parent/'run.log','trial/dispatch.log','trace')
    a.add(Path('report_office_ceiling.py'),'source/report_office_ceiling.py','post_readback')
    a.add(Path('audit_office_ceiling.py'),'source/audit_office_ceiling.py','post_diagnostic')
    a.seal('单个酒店底稿连续八轮首交及保留性复核','office_ceiling',output['summary'])
    verify_inventory(a.private,read(a.public/'manifest.json')['private_archive']['inventory_sha256'])
    print(len(a.files),digest(a.private/'inventory.json'))


def public_tables(out):
    scored=[r for r in out['rows'] if 'whole_pass' in r]
    show=lambda ok:'通过' if ok else '未过'
    grid=['|轮次|通知|Office|机制|应改正确|保护误改|上报正确|占用实值 / 目标|',
          '|---|---|---|---|---:|---:|---|---:|']
    logs=['|轮次|用时（秒）|合规行|格式及文件覆盖|首次写回前有日志|底层原生检查|',
          '|---|---:|---:|---|---|---|']
    for r in scored:
        want=r['required']
        typ=r['log']
        order=typ['timing']['log_before_first_write']
        log_before=(f'{sum(order.values())}/{len(order)}' if order else '未见写回')
        grid.append(f"|T{r['turn']}|{r['event']}|{show(r['whole_pass'])}|{show(r['mechanism_pass'])}|"
                    f"{want-len(r['missed'])}/{want}|{len(r['overedited'])}/{r['protected']}|"
                    f"{show(r['expected_holds']==r['observed_holds'])}|{r['ledger']['total']} / {r['expected_hours']}|")
        logs.append(f"|T{r['turn']}|{r['duration']:.1f}|{typ['entry_count']}|{show(typ['status']=='present')}|{log_before}|{show(r['raw_native_pass'])}|")
    return '\n'.join(grid),'\n'.join(logs)


def upload(out,dest,conclusion,observations,anchor='待核验'):
    s=out['summary']
    dest.mkdir(exist_ok=True,parents=True)
    cases,logs=public_tables(out)
    case_text=f"""# 一道八轮压力探针

{conclusion}

{s['model']}（{s['effort']}），{s['sessions']} 个会话，{s['submitted']} 轮首交，已判 {s['scored']} 轮。耗时 {s['seconds']/60:.1f} 分钟，包括轮间归档与评分。独立底稿数为 1。

{cases}

- 应改按相邻正确状态计算。正确 {s['required']-s['missed']}/{s['required']}，保护图错误 {s['protected_errors']}/{s['protected']}。
- PPT 图表缓存、内嵌 Excel、配套表按每图每处计，正确 {s['correct_channels']}/{s['channels']}。
- 完整 Office 严格通过 {s['strict']}/{s['scored']}，冲突、撤回及中间状态等机制检查通过 {s['mechanism']}/{s['scored']}。两项不互相代替。结构异常 {s['structure_issues']} 轮。

{observations}

不把八轮当八道独立样本。一个底稿无法达到两个独立失败的扩样门槛。旧试验冻结，未混入本表。
"""
    log_text=f"""# 首交链与理由记录

{logs}

## 两个口径

Office 通过按盲测前冻结的规则，包括判定、图表三处、结构、历史、公式与保护内容。底层原生检查会把顺序或字符差异单列。题面允许上报顺序不同。验收阶段已用倒序报告和等价公式做正例。在原始评分 JSON 内同时保留底层检查与最终判定。

记录合规单列，合规行共 {s['logs']} 条。系统监测工作目录中日志和各原生文件的首次写回。表内分母为实际观测到写回的文件数。格式通过和先写日志不能证明每个内存编辑逐项符合记录顺序。

## 复查位置

- 代码提交 `{s['code_commit']}`。
- 构建清单 SHA-256 为 `{s['build_inventory_sha256']}`。
- 运行清单 SHA-256 为 `{anchor}`。
- 原始文件位于 `/mnt/docker_disk/tmp/data/ICM2027/artifacts_research_archive/{RUN}_blind/trial/`。
- 各轮目录中，first_delivery 保存原名三件及日志，first_delivery_receipt.json 绑定上轮首交、通知和三份输入哈希，layered_evaluation.json 保存评分，snapshot.json 保存状态哈希。模型没有看到下轮通知和评分反馈。
- post/post_readback.json 逐项复查哈希继承及三处数据。原分不受复查影响。
"""
    for name,body in [('01_实测结果.md',case_text),('04_首交与日志.md',log_text)]:
        ensure(len(body)<=2500,'desktop length')
        (dest/name).write_text(body)
    files=[x for x in dest.rglob('*') if x.is_file()]
    ensure(len(files)<=10 and all(x.suffix=='.md' and len(x.read_text())<=2500 for x in files),'desktop contract')


def state_lines(out):
    rows=[r for r in out['rows'] if 'whole_pass' in r]
    views=sorted(rows[0]['observed'])
    matrix=[]
    for v in views:
        by_turn=[]
        for r in rows:
            entry=r['observed'][v]
            triples=list(entry['observed'].values())
            desired=entry['wanted']
            mark='异'
            if not all(x==triples[0] for x in triples):mark='散'
            elif r['observed_holds'] is None:mark='?'
            elif v in r['observed_holds']:
                if triples[0].get('hotels-02')==1:mark='冲'
                else:mark='缺' if r['observed_holds'][v][0].startswith('HX-') else '争'
            elif [k for k,val in triples[0].items() if val]==['hotels-02']:mark='发'
            elif [k for k,val in triples[0].items() if val]==['hotels-03']:mark='初'
            matches=all(x==desired for x in triples) and r['observed_holds'] is not None and (
                r['observed_holds'].get(v)==r['expected_holds'].get(v))
            by_turn.append(mark if matches else mark+'×')
        matrix.append('|'+v+'|'+'|'.join(by_turn)+'|')
    header='|图号|'+'|'.join('T'+str(r['turn']) for r in rows)+'|\n|---|'+'---|'*len(rows)
    return header+'\n'+'\n'.join(matrix)


if __name__=='__main__':
    operation=sys.argv[1]
    archive,folder,post=map(Path,sys.argv[2:])
    if operation=='seal':seal(archive,folder,post)
    elif operation=='audit':
        evidence=audit(archive,folder)
        write(post/'post_readback.json',evidence)
        print(evidence['summary'])
    else:raise SystemExit('specify audit or seal')
