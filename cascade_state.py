"""One offline, post-GD-581 exercise. Never opened by the two pilot sessions."""
from datetime import date
from pathlib import Path
import re
import sqlite3

from openpyxl import load_workbook
from openpyxl.comments import Comment
from paired_contract import ensure
from research_archive import read

A, B, C, PROTECTED, RESERVE = KEYS = ('V285','V591','V279','V565','FY-301')
EVENTS = (('2025-12-16','GD-581',None,None), ('2025-12-17','CX-901',A,0),
          ('2025-12-18','QR-902',B,1))
ADDENDUM = ('总办补充条款，自2025-12-17起，V279除本身获准外，须同时有V285和V591授权。'
            '前置授权中断时暂停联动发布并冲回相应工时，不注销本项授权。')
NOTICE = """本批只对 GD-581 已结算范围办理局部变更，名单、收入、原单号、原例外及历史记录均已确认。
按通知变动指定授权，未涉及的授权和独立预留延续。原则上每项独立，生效的总办补充条款优先。
暂停或撤回的发布项在简报恢复季度初版标记，停止占用其工时。其余发布项保持现状。
按原结算口径在工时流水插入一笔。授权明细只更新本批授权与有效状态，当期分摊自动核算，
差额须为零。更新工时结转和相应发布图、内嵌数据、配套表。其余内容、格式和计算关系保留。"""


def notice(turn):
    day, code, key, value = EVENTS[turn]
    action = '仅撤销' if value==0 else '仅续认'
    return f"{day}  {code}  {action} {key} 的承办授权。\n\n{NOTICE}\n"


def source_hours(bundle):
    s=read(bundle/'T1/state.json')
    ensure(set(s['live'])==set(KEYS[:-1]) and set(s['booked'])=={RESERVE} and
           s['active']==EVENTS[0][1] and s['independent_verified'],'starting state')
    costs={k:s['items'][k]['hours'] for k in s['live']}
    costs.update(s['booked'])
    ensure(sum(costs.values())==s['total'],'opening hours')
    return costs


def policy_from(path):
    book=load_workbook(path)
    try:
        cells=[(c.coordinate,c.comment.text) for row in book['授权明细'] for c in row if c.comment]
        if not cells:
            return None
        (position,text),=cells
        m=re.fullmatch(r'总办补充条款，自(\d{4}-\d{2}-\d{2})起，(V\d+)除本身获准外，须同时有(V\d+)和(V\d+)授权。'
                       r'前置授权中断时暂停联动发布并冲回相应工时，不注销本项授权。',text)
        ensure(m and book['授权明细'][position].value==m[2] and
               len(set(m.groups()[1:]))==3 and set(m.groups()[1:])<=set(KEYS[:-1]),'bad amendment')
        date.fromisoformat(m[1])
        return m.groups()
    finally:
        book.close()


def evaluate(costs, events, policy):
    rights={k:1 for k in costs}
    result=[]
    for day,code,key,value in events:
        if key is not None:
            ensure(key in rights and value in (0,1),'unknown action')
            rights[key]=value
        live=dict(rights)
        if policy and date.fromisoformat(day)>=date.fromisoformat(policy[0]):
            _,child,x,y=policy
            live[child]=rights[child]*rights[x]*rights[y]
        result.append(snapshot(costs,day,code,rights,live))
    return result


def snapshot(costs,day,code,rights,live):
    return dict(day=day,code=code,rights=dict(rights),live=dict(live),
                count=sum(live[k] for k in KEYS[:-1]),reserve=costs[RESERVE]*live[RESERVE],
                total=sum(costs[k]*live[k] for k in costs))


def independent(costs, events, policy):
    """Resolve last assignment as of each cutoff from the event log, not from Python states."""
    with sqlite3.connect(':memory:') as db:
        db.executescript('''CREATE TABLE item(k TEXT PRIMARY KEY,h INTEGER);
           CREATE TABLE change(day TEXT PRIMARY KEY,code TEXT,k TEXT,v INTEGER);
           CREATE TABLE dependency(day TEXT,k TEXT,required TEXT,PRIMARY KEY(k,required));''')
        db.executemany('INSERT INTO item VALUES (?,?)',list(costs.items()))
        db.executemany('INSERT INTO change VALUES (?,?,?,?)',events)
        if policy:
            db.executemany('INSERT INTO dependency VALUES (?,?,?)',
                           [(policy[0],policy[1],k) for k in policy[2:]])
        rows=db.execute('''WITH auth AS (
             SELECT t.day,t.code,i.k,i.h,COALESCE((SELECT v FROM change e
               WHERE e.k=i.k AND e.day<=t.day ORDER BY e.day DESC LIMIT 1),1) AS granted
             FROM item i CROSS JOIN change t),
          pass AS (SELECT x.*,CASE WHEN x.granted AND NOT EXISTS(
             SELECT 1 FROM dependency d JOIN auth a ON a.day=x.day AND a.k=d.required
             WHERE x.day>=d.day AND d.k=x.k AND a.granted=0) THEN 1 ELSE 0 END AS ok FROM auth x)
          SELECT day,code,k,granted,ok,SUM(h*ok) OVER (PARTITION BY day),
            SUM(CASE WHEN k LIKE 'V%' THEN ok ELSE 0 END) OVER (PARTITION BY day),
            SUM(CASE WHEN k NOT LIKE 'V%' THEN ok*h ELSE 0 END) OVER (PARTITION BY day)
          FROM pass ORDER BY day,k''')
        states={}
        for day,code,k,granted,ok,h,n,r in rows:
            state=states.setdefault(day,dict(day=day,code=code,total=h,count=n,reserve=r,rights={},live={}))
            state['rights'][k]=granted
            state['live'][k]=ok
        return list(states.values())


def checked(costs,events,policy):
    states=evaluate(costs,events,policy)
    ensure(states==independent(costs,events,policy),'state engine disagreement')
    return states


def add_rule(sheet):
    c=sheet['A7']
    ensure(c.value==C,'wrong key')
    c.comment=Comment(ADDENDUM,'总办')
    c.comment.width,c.comment.height=350,112
