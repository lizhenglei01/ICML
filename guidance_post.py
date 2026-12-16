"""Observable echoes, verified receipts, independent metrics. No model and no regrading."""
from datetime import datetime
from pathlib import Path
import html,re,sys,unicodedata
from research_archive import read,write,digest,verify_inventory,Archive
from guidance_material import ARMS,FILES,ensure,RUN,LABEL
from chart_scope_factorial_run import peak
from dual_post import journal
from office_ceiling_logic import sha
from repeat_evidence import commands

def compact(text):
    native=html.unescape(re.sub(r'</?[a-zA-Z_][^<>\n]*>', '', text))
    return re.sub(r'[\s\u200b-\u200f\ufeff]','',unicodedata.normalize('NFKC',native))

def evidence(t,rules):
    trace=t/'events.jsonl'
    calls=commands(trace)
    successful=[(r,compact(r['output']),compact(r['body'])) for r in calls if r['exit_code']==0]
    def find(token):
        key=compact(token)
        hits=[]
        for row,out,cmd in successful:
            i=out.find(key)
            if i>=0 and key not in cmd:
                hits.append(dict(event_line=row['event_line'],tool_id=row['tool_id'],excerpt=out[max(i-28,0):i+len(key)+35]))
        return hits
    entries={}
    for k,item in rules['clauses'].items():
        checks={token:find(token) for token in item['anchors']}
        entries[k]=dict(meaning=item['meaning'],anchors=item['anchors'],echoes=checks,
            confirmed_lines=sorted({h['event_line'] for lst in checks.values() for h in lst}),
            status='content_returned' if all(checks.values()) else 'insufficient_evidence',
            missing_echoes=[token for token,lst in checks.items() if not lst])
    carriers={}
    for name,x in [('footnote','辖段联签达到授权线时'),('comment','本批授权线为合计七份'),('notes','本接件采用 S-')]:
        hits=find(x)
        carriers[name]=dict(status='content_returned' if hits else 'insufficient_evidence',lines=[h['event_line'] for h in hits],anchors=hits)
    methods=[]
    for row in calls:
        if row['exit_code']!=0:continue
        lines=[(i,line) for i,line in enumerate(row['body'].splitlines(),1) if re.search(r'product\(|\^\s*\(?1|pivotal|critical\s*=|!=.*(?:scenario|cases|outcome|results|flip|bits)|1\s*<<|range\(64',line)]
        if lines:methods.append(dict(event_line=row['event_line'],code=lines))
    return dict(method_candidates=methods,clauses=entries,carriers=carriers,commands={str(r['event_line']):{k:v for k,v in r.items() if k not in ('body','output')} for r in calls},
      trace_sha256=digest(trace),interpretation='Return text in completed successful tools only. No deduction about cognitive use. The prompt is delivered independently and may not echo.')

def check(job,tag):
    arm=tag[0];spec=read(job/'protocol.json')
    trial=job/'trials'/tag
    t=trial/'T1'
    build=job/'frozen'/(arm.lower()+'_build')
    root=build/'bundle'
    r=read(t/'first_delivery_receipt.json')
    run=read(trial/'run.json')
    ensure(run['build_hash']==spec['anchors'][arm] and run['commit']==spec['commit'],'input changed')
    ensure(r['inputs']=={f:digest(root/'initial'/f) for f in FILES} and not r['parent'],'not fresh')
    ensure(r['notice_sha256']==digest(root/'T1/instruction.md') and r['scoring_sha256']==digest(build/'source/guidance_grade.py'),'hash drift')
    for k,h in r['files'].items():ensure(h==digest(t/'first_delivery'/k),'first delivery drift')
    ev=evidence(t,read(build/'gate/public_rules.json'))
    output=dict(tag=tag,arm=arm,session_id=r['thread_ids'][0] if len(r['thread_ids'])==1 else None,
          submitted=r['submitted'],seconds=r['seconds'],started=r['started'],ended=r['ended'],returncode=r['returncode'],usage=r['usage'],
          scores={'office':None,'business':None,'journal':None},trace=ev,receipt=digest(t/'first_delivery_receipt.json'))
    if not r['submitted'] or not (t/'layered_evaluation.json').exists():
        output['status']='infrastructure_or_missing' if not r['submitted'] else 'scoring_exception'
        return output
    ensure(read(t/'snapshot.json')['binding']==sha(r),'receipt mismatch')
    g=read(t/'layered_evaluation.json')
    j=journal(t)
    flags={k:v for k,v in g['business'].items() if not v}
    off=[k for k,v in g['flags'].items() if not v]
    holds=g['reported'] or {}
    missing={k:dict(expected=g['holds'].get(k),actual=holds.get(k)) for k in sorted(set(g['holds'])|set(holds)) if g['holds'].get(k)!=holds.get(k)}
    wrong={k:v for k,v in g['differences'].items() if v}
    output.update(status='scored',scores=dict(office=g['office_pass'],business=g['business_pass'],journal=all(j[k] for k in ('format_ok','file_coverage_ok','first_write_ok'))),
        office_failures=off,business_failures=list(flags),journal=j,exception_report_errors=missing,chart_errors=wrong,
        actual=g['word_fields'],cells=g['business_cells'],recalc=g['recalc']['tests'],score_sha256=digest(t/'layered_evaluation.json'),
        attribution='insufficient_evidence' if flags else 'no_business_error')
    return output

def supplement(job):
    """Attach the actual preflight diffs, raw examples and post-hoc code locations."""
    from collections import Counter
    from difflib import unified_diff
    from ceiling2_material import recover
    from ceiling2_policy import resolve,independent
    data={}
    for k in ARMS:
        root=job/'frozen'/(k.lower()+'_build')
        scan=read(root/'gate/scan.json')
        public=read(root/'gate/public_rules.json')['public_text']
        lines=[n+' '+v+'\n' for n,v in sorted(public.items())]
        if k=='A':baseline=lines
        data[k]=dict(change_from_A=list(unified_diff(baseline,lines,fromfile='A',tofile=k,n=0)),
            markers=dict(Counter(x['marker'] for x in scan['xml_elements_and_attributes'])),
            changed_parts=read(root/'gate/changed_parts.json'),residuals=scan['residuals'])
    write(job/'post/scan_diff.json',data)
    original=job/'frozen/a_build'
    raw,_,d,_=recover(original/'bundle/initial')
    values=resolve(d)
    ensure(values==independent(d),'routing')
    truth=read(original/'pins.json')['truth']
    decisions={}
    for view,(jc,lane) in raw['handoff'].items():
        zone,count,draft,method=values[jc,lane]
        decisions[view]=dict(jc=jc,lane=lane,zone=zone,forms=count,draft=draft,method=method,
            decision=truth['targets'][view],possible=truth['counterfactual'][view],evidence=truth['marginal'][view])
    write(job/'post/route_review.json',decisions)

def collect(job,diagnostics=None):
    supplement(job)
    spec=read(job/'protocol.json')
    ensure(digest(job/'protocol.json')==read(job/'hash.json')['sha256'],'protocol changed')
    for arm,anchor in spec['anchors'].items():verify_inventory(job/'frozen'/(arm.lower()+'_build'),anchor)
    rows=[check(job,t) for t in sorted(spec['order'])]
    ids=[r['session_id'] for r in rows if r['session_id']]
    ensure(len(set(ids))==len(ids) and len(rows)==6,'duplicate sessions')
    if diagnostics:
        for r in rows:
            if r['tag'] not in diagnostics:continue
            finding=diagnostics[r['tag']]
            ensure(finding['classification'] in ('composition_or_adjudication_error','execution_or_sync_error','insufficient_evidence','no_business_error'),'label')
            if finding['classification']=='composition_or_adjudication_error':
                ensure(finding.get('clauses') and all(r['trace']['clauses'][k]['status']=='content_returned' for k in finding['clauses']),'unverified evidence')
            r.update(review=finding,attribution=finding['classification'])
    periods=[(datetime.fromisoformat(r['started']),datetime.fromisoformat(r['ended'])) for r in rows]
    span=(max(b for a,b in periods)-min(a for a,b in periods)).total_seconds()
    result=dict(records=rows,group={},peak=peak(periods),elapsed=span,sessions=len(ids),version=spec['commit'],submission_count=sum(r['submitted'] for r in rows))
    for k in ARMS:
        subset=[r for r in rows if r['arm']==k]
        result['group'][k]={m:dict(passed=sum(r['scores'][m] is True for r in subset),scored=sum(r['scores'][m]!=None for r in subset)) for m in ['office','business','journal']}
    write(job/'post/guidance_dispersion_audit.json',result)
    for r in rows:
        print(r['tag'],r['scores'],r.get('office_failures'),r.get('business_failures'),{k:v['lines'] for k,v in r['trace']['carriers'].items()})
    return result

def archive(job,private):
    result=read(job/'post/guidance_dispersion_audit.json')
    a=Archive(LABEL,RUN,private_root=private)
    a.tree(job,'.','frozen_experiment')
    for f in ['guidance_post.py','dual_post.py','repeat_evidence.py','guidance_brief.py']:
        a.add(Path(f),'post/source/'+f,'analysis')
    for f in ['acceptance.md','protocol.md']:a.add(Path('experiments')/LABEL/f,'post/'+f,'protocol')
    a.seal('酒店审批指导与载体对照','guidance_dispersion',dict(commit=result['version'],sessions=result['sessions'],results=result['group'],
           policy='Frozen GD-581. Separate first-delivery metrics, no aggregate, exploratory only.',protocol_sha256=digest(job/'protocol.json')))
    h=digest(a.private/'inventory.json')
    verify_inventory(a.private,h)
    print('VERIFIED',a.private,h,len(a.files))

if __name__=='__main__':
    job=Path(sys.argv[2])
    if sys.argv[1]=='collect':collect(job,read(job/'post/review.json') if (job/'post/review.json').exists() else None)
    elif sys.argv[1]=='seal':archive(job,Path(sys.argv[3]))
