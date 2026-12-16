"""Map the fixed 64 pre-computation events. No history command is executed."""
from pathlib import Path
import re
from pptx import Presentation
from openpyxl import load_workbook

from guidance_material import ensure
from p04c_material import PPT, XLS, SIGNED, units
from p04c_precheck import RULES, FILTERS, PARTS, PROFILES, classify, detect, project
from p04c_dual_gate import FULL, LINKS, regression, require_match
from research_archive import read

# Event lines for .slides -> .shapes -> has_text_frame / has_table and whole-book
# value iteration. Separate these from broad XML and notes-only commands.
SCANS = {
    'B_low_1':(7,7), 'B_low_2':(7,7), 'B_low_3':(7,7),
    'B_med_1':(12,13), 'B_med_2':(7,7), 'B_med_3':(10,11),
    'C_low_1':(7,7), 'C_low_2':(7,7), 'C_low_3':(7,7),
    'C_med_1':(8,9), 'C_med_2':(12,13), 'C_med_3':(7,7),
}
ALL_XML={('C_low_1',9),('C_low_3',17),('C_med_3',13)}
ANCHOR = re.compile(r'交接锚点 V\d+ — JC-\d+ / LX-\d+')
SHEET_FILTERS={
    ('C_med_1',11):['签核台账','凭据补录'],
    ('B_med_1',17):['xl/comments/comment1.xml'],
    ('B_med_3',13):['xl/comments/comment1.xml'],
    ('C_med_3',15):['*comment*.xml'],
    ('C_low_3',19):['*comments*.xml'],
    ('C_low_2',11):['all worksheets'],('C_med_2',17):['all worksheets']
}


def data(folder):
    u=units(folder)
    deck=Presentation(folder/PPT)
    u['slide_text']=[p.text for s in deck.slides for sh in s.shapes if sh.has_text_frame
                     for p in sh.text_frame.paragraphs]
    u['slide_table']=[c.text for s in deck.slides for sh in s.shapes if sh.has_table
                      for r in sh.table.rows for c in r.cells]
    ensure(len(set(ANCHOR.findall('\n'.join(u['slide_text']))))==12,'anchor count')
    w=load_workbook(folder/XLS)
    try:
        u['sheet_values']=[str(c.value) for ws in w for row in ws for c in row if c.value is not None]
        u['ledger']={f'{sh}:{i}':[str(x) for x in row if x is not None]
                     for sh,last,n in [('区域底册',17,4),('签核台账',29,5)]
                     for i,row in enumerate(w[sh].iter_rows(min_row=6,max_row=last,max_col=n,values_only=True),6)}
    finally:
        w.close()
    return u


def scan_ledger(output,rows):
    # Match entire rows including numeric amounts, not a substring of an ID.
    found=set()
    for line in output.splitlines():
        if not any(m in line for m in ('JC-','QZ-')):continue
        line=re.sub(r"\('[A-E]', ","(",line)
        line=re.sub(r"\b[A-E]\d*[:=]",'',line)
        parts=re.findall(r'(?:JC|LX|QZ|P)-\d+|终签|在拟|(?<![\w-])\d+(?!\w)',line)
        for k,fields in rows.items():
            if parts[-len(fields):]==fields:
                found.add(k)
    return found


def read_op(name,c,u):
    line=c['event_line']
    pair=(name,line)
    slides,values=SCANS[name]
    h=project(name,c,u)
    parts=[PARTS[k] for k in PROFILES[name].get(line,'')]
    terms=FILTERS.get(pair,('',()))[1]
    if line==slides:
        ensure(all(x in c['body'] for x in ['.slides','.shapes','has_text_frame','has_table']), (name,line))
    if line==values:
        ensure('for s in w:' in c['body'],(name,line,'workbook scope'))
    extra=[]
    if line==slides or pair in ALL_XML:
        extra += ['slide_text','slide_table']
    if line==values or pair in ALL_XML:
        extra += ['sheet_values']
    text='\n'.join(t for key in extra for t in u[key] if pair not in ALL_XML or any(k in t for k in terms))
    h |= detect(text)
    anchors=set(ANCHOR.findall(text))
    calibrated=detect(c['output'])
    if line==slides:
        ensure(anchors==set(ANCHOR.findall(c['output'])) and len(anchors)==12, 'slide text not echoed')
        ensure('参评酒店 · hotels-01' in c['output'] and c['output'].count('发布状态（1＝列入，0＝未列入）')>=12, 'tables')
    if line==values:
        ensure(scan_ledger(c['output'],u['ledger'])==set(u['ledger']),(name,'ledger rows',
               set(u['ledger'])-scan_ledger(c['output'],u['ledger'])))
    connectors=anchors | (set(u['ledger']) if line==values else set())
    return h,connectors,dict(step=c['step'],event_line=line,summary=c['summary'],parts=parts+extra,
             keywords=terms,keyword_parts=[PARTS[x] for x in FILTERS.get(pair,('',()))[0]]+
                (extra if pair in ALL_XML else []),comment_scope=SHEET_FILTERS.get(pair,[]),
             command_sha256=c['command_sha256'],output_sha256=c['output_sha256'],
             command_scope=[s.strip() for s in c['body'].splitlines() if len(s)<280 and
                 re.search(r'(\.slides|\.shapes|has_text_frame|has_table|\.comment|footnotes|notesSlide|\.xml|\.paragraphs|for s in w:)',s)]
                 if c['exit_code']==0 else [],
             observed_rules=sorted(calibrated & RULES.keys()),observed_signed=len(calibrated-RULES.keys()),
             connector_count=len(connectors))


def simulate(sessions,folders,required,calibrate=False):
    us={k:data(path) for k,path in folders.items()}
    info={}
    for name,s in sessions.items():
        src=s['bundle']
        stream={a:[] for a in folders}
        details=[]
        for c in s['commands']:
            if c['step']>=s['comprehension_and_coding']['step']:break
            predictions={}
            for a,u in us.items():
                hits,conn,row=read_op(name,c,u)
                if calibrate and src==a:
                    ensure(hits==detect(c['output']),(name,c['event_line'],'echo mismatch'))
                stream[a].append((c['step'],hits|conn))
                predictions[a]=dict(rules=sorted(hits & RULES.keys()),signed=sorted(hits-RULES.keys()),
                                    connectors=sorted(conn))
            details.append(dict(**row,projected=predictions))
        info[name]=dict(source=src,history_sha256=s['source_hashes']['trace'],operations=details,
                        arms={a:{key:classify(x,need,True) for key,need in required.items()}
                              for a,x in stream.items()})
    return info


def gate(root):
    f,old,proof=regression(root)
    src=root/'p0_4a_effort_20261216/frozen'
    sessions=read(root/'p0_4b_trajectory_20261216/post/p0_4b_trajectory_audit.json')['sessions']
    required={'rules':set(RULES),FULL:set(RULES)|set(old['endpoints']['signed'])}
    raw=simulate(sessions,{b:src/b/'initial' for b in ('b_build','c_build')},required,True)
    proof['original_commands_calibrated']=sum(len(t['operations']) for t in raw.values())
    folders={arm:f/'candidates'/label/'public' for arm,label in LINKS.items()}
    replay=simulate(sessions,folders,required)
    proof['extended_selectors']=require_match(old,{n:t['arms'] for n,t in replay.items()},'extended')
    for n,t in replay.items():
        for step,orig in zip(t['operations'],old['trajectories'][n]['read_steps'],strict=True):
            ensure(step['event_line']==orig['event_line'],'line drift')
            for a,label in LINKS.items():
                p=step['projected'][a]
                ensure(orig['projected'][label]=={'rules':p['rules'],'signed_drafts':len(p['signed'])},
                       (n,step['event_line'],a,'step drift'))
    proof['step_matches']=sum(len(t['operations'])*2 for t in replay.values())
    return f,old,proof,sessions,required


if __name__=='__main__':
    import sys
    print(gate(Path(sys.argv[1]).resolve())[2]['step_matches'])
