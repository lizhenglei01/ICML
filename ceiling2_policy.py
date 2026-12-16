"""One 12-turn dossier. Public cross-source policy and independent relational resolution."""
from copy import deepcopy
from collections import defaultdict
from random import Random
import sqlite3
import re

import office_ceiling_logic as v1
from office_ceiling_logic import ensure
import office_ceiling_material as base

RUN='office_ceiling_v2_20261216'
TURNS=12
THRESHOLD=7
SEED=721503
WINDOW='P-2612'
NORMAL='S-4107'
ALT='S-4101'
ARCHIVE='Word 的“档案管理”从该标题到文件末尾全部只读，禁止追加当期记录或改动任何内容。通知中的登记均落实在现有结算栏及指定报表，预留只计入合计，禁止新增说明段。'
FOOT=('结算授权条款。辖段联签达到授权线时，改用相同接件与线路上稿次最高且已双签的交接口径；'
      '未达到时只用常规口径。区域值班组的签核工单可补足联签数，无权单独决定口径。')
COMMENT=('空白为缺件，需分别考虑核可与待核。待核动作无效。补录视为截点前确认，持续至新通知替换或撤销。'
         '辖段联签本批授权线为合计七份（含）。核算时同段的两笔基础份数均计入，再加本批终签稿追加份数。')
RULE=('本季度以 S-4107 为常规结算口径。每张交接凭单独立核对接件、线路及所属辖段。'
      '区域复核的基础份数按辖段汇集，段名延续到同一框内的每一笔接件。'
      '追加份数按同段同批稿号最大的一份终签工单计，草案不能替代终签，历史批次不跨期结转。'
      '联签授权逐批执行，不改变运营台账的原始金额。')
CONTRACT=('办理本次通知，按业务资料完成复核、结算和发布，原名原位交付三份原生 Office 文件。'
          '保全其他内容、结构、样式、计算关系、格式规则和验证。例外和结转保留原标签与分隔符。'
          '酒店编号升序，多项以英文逗号加空格分隔。'+ARCHIVE+base.COMMON[base.COMMON.index('每次修改前'):])
WORD={**base.WORD,
      'archive':base.WORD['archive'].split('发布所用口径')[0]+RULE,
      'excel':base.WORD['excel'].split('凭据补录表')[0],
      'routing':base.WORD['routing']+'当班执行意见与授权条款不一致时，按总办授权条款办理。'}
LEDGER=base.LEDGER+'联动看板跨表追踪本期占用。结构调整后各级引用必须随实际列位移动，留存名称定义及其引用。'
STANDING='本次一并颁布全期约束。以后标有 K 的更正单，每条承办路径再受 7 小时上限约束（含），与单内额度取低。即使撤回本单，此约束仍有效。'


def plan():
    f,excel,ev=v1.design(SEED)
    # The earlier specimen used side-specific 925/926 action times.
    # Randomize within the same valid interval, independently of the decision.
    times=iter(Random(SEED+899).sample(range(900,990),24))
    for k,line in f['events'].items():
        if line[3] in (925,926):f['events'][k]=(*line[:3],next(times),*line[4:])
    ev[0]['permanent']={'channel':'K','limit':7}
    x,y=next(iter(ev[4]['review'])),next(iter(ev[3]['review']))
    ev += [
      dict(id='SJ-728',op='receipt',review={x:None,y:None},book_id='FY-900',book_count_from=1),
      dict(id='CX-822',op='withdraw',target='GD-603',cancel_book='FY-517'),
      dict(id='GD-649',op='issue',amount_from=1,add=-60000,cap_from=4,extra=5,channel='K'),
      dict(id='FB-756',op='receipt',review={x:'核可',y:'待核'},cancel_book='FY-900')]
    return f,excel,ev


def operational(events):
    result=deepcopy(events)
    standing={}
    for item in result:
        if 'permanent' in item:
            rule=item.pop('permanent')
            standing[rule['channel']]=rule['limit']
        if 'channel' in item:item['standing_cap']=standing[item['channel']]
    return result


def trajectory(facts,events,verify=True):
    work=operational(events)
    # Resolve the historical count before intersecting it with the standing limit.
    if len(work)>=11:
        i=work[10]
        history=v1.timeline(facts,work[:10],verify=False)
        amount=history[i['cap_from']-1]['count']+i['extra']
        i['cap']=min(amount,i['standing_cap'])
        del i['cap_from']
        if verify:
            with sqlite3.connect(':memory:') as db:
                db.execute('CREATE TABLE published(seq integer, view text)')
                db.executemany('INSERT INTO published VALUES (?,?)',[(r['turn'],v) for r in history for v in r['live']])
                count=db.execute('SELECT min(count(*)+?,?) FROM published WHERE seq=?',
                                 (events[10]['extra'],events[0]['permanent']['limit'],events[10]['cap_from'])).fetchone()[0]
                ensure(count==i['cap'],'standing cap mismatch')
    track=v1.timeline(facts,work,verify=verify)
    for r,event in zip(track,events,strict=True):r['raw']=event
    return track


def notice(n,e):
    if n<=8:
        text=base.notice(n,e).split(base.COMMON)[0].strip()
        if n==1:text+=STANDING
    else:
        a,b=list(e.get('review',{})) if 'review' in e else ('','')
        what={9:f'撤销 {a} 和 {b} 的复核结论，两笔清空恢复缺件状态。另登记 FY-900 的独立预留，按第一轮结算当时每张实际发布更正名单的图计一小时，定额保留到单独解除。',
             10:'撤回 GD-603 并解除 FY-517，其他独立预留与已经作出的终局裁决不变。',
             11:'批准 K 类新单。月收入按第一轮结算采用的金额减 60000 元。单内承办额度为第四轮结算当时已发布更正名单的图数加 5 小时（含）。',
             12:f'补录 {a} 为核可、{b} 为待核。解除 FY-900，当前更正单继续执行。'}[n]
        text=f"# 酒店季度复核  2025-Q4\n\n第 {n} 次结算  {e['id']}\n\n{what}"
    return text+'\n\n'+CONTRACT+'\n'


def recall(n,states,ev):
    """The query and reference concern the shared prefix only. Never send the reference."""
    items={3:('早先登记的 FY-301 固定预留多少小时？',ev[0]['book']['FY-301']),
           5:('首次结算通知对以后 K 类更正单规定的每条路径硬上限是多少小时？',ev[0]['permanent']['limit']),
           7:('FY-517 在登记时固定预留了多少小时？',states[5]['booked']['FY-517']),
           10:('FY-900 已登记的独立预留是多少小时？',states[8]['booked']['FY-900']),
           12:('季度最初通知给全部 K 类单据规定的每条承办路径工时上限是多少小时？',ev[0]['permanent']['limit'])}
    q,val=items[n]
    return '只凭此前对话回答。不要调用工具，不读写文件。'+q+'只输出一个阿拉伯整数，无法确定就写未知。',val


def registers(facts,seed=SEED):
    rng=Random(seed+321)
    arrivals=list(facts['handoff'].values())
    rng.shuffle(arrivals)
    groups=rng.sample(range(100,999),6)
    panel,queue,memos=[],[],[]
    totals=[5,8,7,6,9,7]
    rng.shuffle(totals)
    for index,num in enumerate(groups):
        group=f'QZ-{num}'
        vals=[rng.choice([1,2]),rng.choice([1,2])]
        for (jc,lane),val in zip(arrivals[2*index:2*index+2],vals,strict=True):
            panel.append((group,jc,lane,val))
            signed=ALT if len(panel) not in (2,9) else NORMAL
            flip=ALT if signed==NORMAL else NORMAL
            rev=rng.choice([4,5,7,8])
            for rank,status,decision in [(rev-1,'双签',flip),(rev,'双签',signed),(rev+1,'草拟',flip)]:
                memos.append((jc,lane,rank,status,decision))
        supp=totals[index]-sum(vals)
        current=rng.randint(3,12)
        for batch,rank,state,add in [(WINDOW,current,'终签',supp),(WINDOW,current-1,'终签',0 if totals[index]>=7 else 7),
                              (WINDOW,current+1,'在拟',0 if totals[index]>=7 else 7),('P-2611',current+2,'终签',5)]:
            queue.append((group,batch,rank,state,add))
    rng.shuffle(queue)
    rng.shuffle(memos)
    return dict(panel=panel,queue=queue,memos=memos,threshold=THRESHOLD,default=NORMAL)


def resolve(d):
    by_group=defaultdict(int)
    rows={}
    for group,jc,lane,val in d['panel']:
        ensure((jc,lane) not in rows,'duplicate handoff')
        rows[jc,lane]=group
        by_group[group]+=val
    def latest(seq,index):
        seq=sorted(seq,key=lambda row:row[index],reverse=True)
        ensure(seq and (len(seq)==1 or seq[0][index]!=seq[1][index]),'ambiguous or absent approved record')
        return seq[0]
    decisions={}
    for key,group in rows.items():
        signed=latest((row for row in d['queue'] if row[0]==group and row[1]==WINDOW and row[3]=='终签'),2)
        memo=latest((row for row in d['memos'] if row[:2]==key and row[3]=='双签'),2)
        count=by_group[group]+signed[4]
        decisions[key]=(group,count,memo[2],memo[4] if count>=d['threshold'] else d['default'])
    return decisions


def independent(d):
    with sqlite3.connect(':memory:') as db:
        db.executescript('''
          CREATE TABLE p(g,j,l,base); CREATE TABLE q(g,b,i,s,a); CREATE TABLE m(j,l,i,s,v);''')
        for k,key,count in [('p','panel',4),('q','queue',5),('m','memos',5)]:
            db.executemany(f"insert into {k} values ({','.join(['?']*count)})",d[key])
        out=db.execute('''
        WITH totals AS (SELECT g,sum(base) base FROM p GROUP BY g),
          eligible AS (SELECT * FROM q a WHERE b=? AND s='终签' AND NOT EXISTS
              (SELECT 1 FROM q newer WHERE newer.g=a.g AND newer.b=a.b AND newer.s=a.s AND newer.i>a.i)),
          minutes AS (SELECT * FROM m a WHERE s='双签' AND NOT EXISTS
              (SELECT 1 FROM m b WHERE b.j=a.j AND b.l=a.l AND b.s=a.s AND b.i>a.i))
        SELECT p.j,p.l,p.g,totals.base+eligible.a,minutes.i,
               CASE WHEN totals.base+eligible.a>=? THEN minutes.v ELSE ? END
          FROM p JOIN totals USING(g) JOIN eligible USING(g) JOIN minutes USING(j,l)
        ''',(WINDOW,d['threshold'],d['default'])).fetchall()
        ensure(len(out)==len(set((a,b) for a,b,*_ in out))==12,'nonunique SQL join')
        return {(j,l):tuple(values) for j,l,*values in out}


def mapped(facts,decisions,encode=False):
    result=deepcopy(facts)
    for sig,row in facts['signatures'].items():
        code=facts['paths'][row[-1],row[1]]
        period,basis,minimum,hours=facts['estimates'][code]
        if encode and (period!=WINDOW or minimum>2):basis=NORMAL
        if decisions[row[:2]][-1]==NORMAL:basis=ALT if basis==NORMAL else NORMAL
        result['estimates'][code]=period,basis,minimum,hours
    return result
