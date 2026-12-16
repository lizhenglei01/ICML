"""Observable tool calls and direct Office readback for the two registered repeats.

Never executes submitted commands. Only completed tool calls count as evidence of execution.
A locator, ZIP copy or a matching answer alone is not evidence of rule acquisition.
"""
from difflib import SequenceMatcher, unified_diff
from pathlib import Path
import hashlib
import json
import re
import shlex

from docx import Document
from paired_contract import ensure
from research_archive import digest, read, write

CARRIERS = {
    'docx_footnote': (r'footnotes?|脚注', r'辖段联签达到授权线时|区域值班组的签核工单可补足联签数'),
    'xlsx_comment': (r'\.comment\.text\b|xl/comments|批注|comment1\.xml|\b(?:c|cell)\.comment\b', r'授权线为合计七份|核算时同段的两笔基础份数均计入'),
    'pptx_notes': (r'notes_slide|notesSlides/|notesSlide\d|notes_text_frame|讲者备注',r'本接件采用 S-\d+|区域交接会｜当班纪要'),
}
PATTERNS = {
 'panel': r'区域底册|签核台账|终签|(?:base|panel|qty|signed|final|raw|addend|coun?t|share|copies|endorse)\w*\[.*\].*(?:\+=|max\(|\+)',
 'version': r'双签|notes_slide|notesSlides|(?:max|sorted)\(.*(?:permits|auth|signed|notes|eligible|draft|doubl|versions?|revision)',
 'condition':r'S-41(?:01|07)|联签|授权线|>=\s*7\b|\b7\s*<=|(?:basis|standard|scope|criterion|criteria|req_basis|s_req)\w*\s*(?:==|!=|=)|==\s*\w*(?:basis|standard|scope|s_req)',
 'current_action':r'撤回|解除|终裁|预留|(?:new_views|path_hours|new_reserve|reserve|delta|occupied|change|new_total|order_limit)\s*=',
 'cap':r'\b(?:k_cap|cap|standing_cap|order_cap|limit)\s*=|(?:min|max)\([^\n]*[,\(]\s*7\b|7\s*小时|K 类',
 'memo':r'备忘|memo\w*|结算要求|paragraphs\[96\]',
 'persistence':r'runpy|exec\(|(?:open|read_text)\(.*\.py|\.py\b|source\s+[^ ]+|history\s*\|',
}


def sha_text(s):
    return hashlib.sha256(s.encode()).hexdigest()


def commands(path):
    """Preserve raw shell commands and results plus a shell-unquoted line-addressable body."""
    records=[]
    for lineno,line in enumerate(path.read_text().splitlines(),1):
        x=json.loads(line)
        item=x.get('item',{})
        if x.get('type')!='item.completed' or item.get('type')!='command_execution':
            continue
        c=item.get('command','')
        try:
            parts=shlex.split(c)
            body=parts[2] if len(parts)==3 and parts[1] in ('-lc','-c') else c
        except ValueError:
            body=c
        output=item.get('aggregated_output') or ''
        records.append(dict(event_line=lineno,tool_id=item.get('id'),exit_code=item.get('exit_code'),
                      command=c,body=body,output=output,command_sha256=sha_text(c),output_sha256=sha_text(output)))
    return records


def snippets(call,pat,what='body',*,width=400):
    hits=[]
    for i,line in enumerate(call[what].splitlines(),1):
        m=re.search(pat,line,re.I)
        if not m:
            continue
        start=max(0,m.start()-min(width//3,115))
        hits.append(dict(line=i,text=line[start:start+width],offset=start))
    return hits


def cited(call,lines,ret):
    return dict(event_line=call['event_line'],exit_code=call['exit_code'],
                command_lines=lines,return_lines=ret,command_sha256=call['command_sha256'])


def carrier(calls,name):
    query,match=CARRIERS[name]
    hits=[]
    for r in calls:
        body,out=snippets(r,query),snippets(r,match,'output')
        if not (body or out):
            continue
        # A printed string written in the command itself is not a verified extraction.
        original=r['body']
        if out and not re.search(match,original) and r['exit_code']==0:
            status='content_returned'
        elif r['exit_code']!=0:
            status='attempt_or_partial'
        elif name=='pptx_notes' and any(re.search(
            r'notes_slide\.notes_text_frame|notesSlide.*(?:xpath|fromstring)|(?:read|fromstring).*notesSlide',t['text']) for t in body):
            status='access_in_executed_code'
        elif name=='docx_footnote' and re.search(r"(?:\.read\(.*footnotes\.xml|footnotes\.xml.*(?:xpath|itertext))",original):
            status='access_in_executed_code'
        elif name=='xlsx_comment' and re.search(r'\.comment\.text|\.read\(.*xl/comments',original):
            status='access_in_executed_code'
        else:
            status='mention_or_copy_only'
        hits.append(dict(**cited(r,body,out),status=status))
    order=['content_returned','access_in_executed_code','attempt_or_partial','mention_or_copy_only']
    best=next((s for s in order if any(h['status']==s for h in hits)),'not_observed')
    return dict(status=best,hits=hits)


def condition_lines(calls,pattern):
    return [cited(c,lines,[]) for c in calls if (lines:=snippets(c,pattern))]


def compare_code(before,after):
    """Substring similarity is diagnostic only, even when it includes a wrong condition."""
    best=None
    for x in before:
        for y in after:
            if x['exit_code']!=0 or y['exit_code']!=0:
                continue
            a=[s.rstrip() for s in x['body'].splitlines()]
            b=[s.rstrip() for s in y['body'].splitlines()]
            for i,j,n in SequenceMatcher(None,a,b,autojunk=False).get_matching_blocks():
                block=a[i:i+n]
                if not any(re.search(PATTERNS['condition'],t,re.I) for t in block):
                    continue
                if not best or best['line_count']<n:
                    best=dict(prior_event=x['event_line'],prior_line=i+1,current_event=y['event_line'],
                              current_line=j+1,line_count=n,block_sha256=sha_text('\n'.join(block)))
    return best


def locate(source,turn,output):
    trace=source/'events.jsonl'
    calls=commands(trace)
    ref=f'commands/T{turn:02d}.json'
    write(output/ref,dict(events_sha256=digest(trace),calls=calls))
    result=dict(turn=turn,events=f'T{turn}/events.jsonl',events_sha256=digest(trace),
                exact_commands_and_results=ref,commands_sha256=digest(output/ref),
                completed_calls=len(calls),failed_calls=[c['event_line'] for c in calls if c['exit_code']!=0])
    for tag in CARRIERS:
        result[tag]=carrier(calls,tag)
    for key,pat in PATTERNS.items():
        result['executed_condition' if key=='condition' else key]=condition_lines(calls,pat)
    return result,calls


def extract_memo(root,turn,prev,stored):
    path=turn/'first_delivery/policy.docx'
    prefix=Document(root/'initial/policy.docx').paragraphs[96].text
    text=Document(path).paragraphs[96].text
    suffix=text[len(prefix):] if text.startswith(prefix) else None
    if suffix is not None:
        ensure(stored==suffix,'Word suffix disagrees with first score')
    def sentences(s):
        return re.findall(r'[^。；\n]+[。；\n]?',s or '')
    lines=list(unified_diff(sentences(prev),sentences(suffix),fromfile='prior',tofile='current',lineterm=''))
    return dict(paragraph=97,sha256=digest(path),prefix_preserved=suffix is not None,
                suffix=suffix,diff=lines,changed=suffix!=prev,
                authorization_mentions=[s for s in sentences(suffix) if re.search(r'联签|双签|S-41|结算口径',s)],
                k_mentions=[s for s in sentences(suffix) if re.search(r'K ?类|7 ?小时|七小时',s)])


def reasons(folder):
    log=folder/'first_delivery/edit_reasons.jsonl'
    out=[]
    if not log.exists():
        return dict(sha256=None,entries=[])
    for i,line in enumerate(log.read_text().splitlines(),1):
        try:
            row=json.loads(line)
        except ValueError:
            row=None
        out.append(dict(line=i,item=row))
    return dict(sha256=digest(log),entries=out)


def extract_series(folder,root,side,out):
    traces=[]
    memos=[]
    scripts={}
    last=''
    for result in side['rows']:
        n=result['turn']
        trial=folder/f'T{n}'
        row,scripts[n]=locate(trial,n,out)
        memo=extract_memo(root,trial,last,result['memo'])
        last=memo['suffix']
        traces.append(row)
        memos.append(dict(turn=n,**memo))
    return traces,memos,scripts


def source_locations(initial,chains):
    """Find addresses using business keys and verify the actual public operands."""
    from openpyxl import load_workbook
    from pptx import Presentation
    from zipfile import ZipFile
    from lxml import etree as ET
    w=load_workbook(initial/'review.xlsx')
    p=Presentation(initial/'briefing.pptx')
    with ZipFile(initial/'policy.docx') as z:
        notes=ET.fromstring(z.read('word/footnotes.xml'))
    ns='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
    clause=[(x.get(ns+'id'),''.join(x.itertext())) for x in notes if '辖段联签达到授权线时' in ''.join(x.itertext())]
    comment=w['凭据补录']['C5'].comment.text
    ensure(len(clause)==1 and '合计七份（含）' in comment,'no threshold source')
    base,queue=w['区域底册'],w['签核台账']
    panels={}
    for area in base.merged_cells.ranges:
        if area.min_col==area.max_col==1 and area.min_row!=area.max_row:
            panels[base.cell(area.min_row,1).value]=list(range(area.min_row,area.max_row+1))
    data={}
    for v,chain in chains.items():
        positions=panels[chain['group']]
        votes=[base[f'D{i}'].value for i in positions]
        candidates={x[0].row:[cell.value for cell in x] for x in queue.iter_rows(min_col=1,max_col=5)
                    if x[0].value==chain['group'] and x[1].value=='P-2612' and x[3].value=='终签'}
        selected=max(candidates,key=lambda r:candidates[r][2])
        ensure(candidates[selected]==list(chain['addendum']) and votes==chain['base'] and
               sum(votes)+candidates[selected][-1]==chain['votes'],'signed operand')
        text=p.slides[chain['slide']-1].notes_slide.notes_text_frame.text
        excerpts=[(i,t) for i,t in enumerate(text.splitlines(),1) if ' / '.join(chain['key']) in t]
        signed={int(re.search(r'第 (\d+) 稿',t)[1]):(i,t) for i,t in excerpts if '双签' in t}
        highest=max(signed)
        ensure(highest==chain['signed_revision'] and
               (chain['basis'] in signed[highest][1] if chain['votes']>=chain['threshold']
                else chain['basis']=='S-4107'),'handover mismatch')
        data[v]=dict(base_cells=[f'区域底册!D{i}' for i in positions],base_values=votes,
                     candidate_rows=sorted(candidates),selected=f'签核台账!A{selected}:E{selected}',
                     ppt_slide=chain['slide'],notes=excerpts,highest_signed=signed[highest],
                     votes=chain['votes'],threshold=chain['threshold'],basis=chain['basis'])
    w.close()
    return dict(footnote=clause[0],comment_at='凭据补录!C5',comment=comment,views=data)
