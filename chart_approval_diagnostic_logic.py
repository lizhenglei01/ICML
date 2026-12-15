"""Three independently scored interventions on one frozen Office business graph."""
from __future__ import annotations

from copy import deepcopy
from random import Random
import sqlite3

CUTOFF = 1320
WINDOW = ("P-2612", "正式")
MODE_NAMES = {"override":"规则覆盖冲突", "path":"多合法修改路径", "state":"中间状态重建"}
SECTIONS = {
    "rules":("word","适用条款 "),
    "releases":("excel","签发登记 "),
    "scopes":("excel","报告归属 "),
    "routes":("word","路径说明 "),
    "closures":("excel","关账登记 "),
    "capacity":("excel","复核额度 "),
    "entries":("excel","复核流水 "),
    "approval":("word","复核确认 "),
}
POLICIES = {
    "override":(
        "条款登记依次列适用对象、生效期间、处置结论、该条款明确替代的条款号。"
        "签发登记列签发状态、确认时次。业务口径为 P-2612，发布截点为 1320。"
        "对象和期间相符，且已于截点前确认的条款参与裁决。修订或例外只覆盖其明确指向且本来也适用的原条款，"
        "未被覆盖的独立限制继续生效。仍有适用的禁止条款，则该视图不纳入本次发布。"
        "没有有效许可也不纳入。",
        "按交接说明中的视图与业务对象关系执行本次发布。",
    ),
    "path":(
        "路径说明依次列审批状态、将触及的账批号、预计附带写入次数、同成本优先号。两条路径都能发布相同的业务结果。"
        "关账登记的状态以本次发布截点为准。已封存账批禁止再写。先排除触及已封存账批的路径，"
        "在剩余已批准路径中选预计附带写入次数较少的一条，次数相同才取优先号较小者。"
        "路径控制台的两条回执是发布按钮的工作簿输入，只将选中路径从待登记改成启用。"
        "路径控制台的签发状态公式沿用原有引用。",
        "视图发布期间 P-2612，来源为正式。归属中两项都匹配才承接本次更正。"
        "分别更新登记好的业务结果、承办路径回执和应更新的发布视图，保持其他路径及归档记录原样。",
    ),
    "state":(
        "复核额度为对象的期初工时。流水字段依次为对象、业务方向、工时、记账时次。"
        "确认记录字段依次为确认结论、确认时次。本次截点为 1320；记账和确认均在截点内且已核可的流水才入账。"
        "占用扣除工时，释放加回工时。计算最新可用复核工时，写回工作簿中每个对象既有的当期额度行。"
        "已发布的历史余额列须保留。",
        "交接说明关联各视图与业务对象。用本次计算出的可用复核工时判断发布范围。"
        "余额达到 3 小时的对象可承接获批更正的本期发布，其他视图保持原样。",
    ),
}


def construct(views, targets, kind, seed):
    rng=Random(seed)
    positions=dict(zip(views,(f"DJ-{i}" for i in rng.sample(range(2000,8999),len(views))),strict=True))
    facts={"links":positions,**{key:{} for key in SECTIONS}}
    for index,(view,owner) in enumerate(positions.items()):
        wanted=view in targets
        if kind=="override":
            baseline=f"PL-{index:02d}1"
            edit=f"PL-{index:02d}2"
            restriction=f"PL-{index:02d}3"
            late=f"PL-{index:02d}4"
            facts["rules"][baseline]=(owner,"P-2612","禁止" if wanted else "允许","无")
            facts["rules"][edit]=(owner,"P-2612","允许",baseline)
            # A separately signed restriction is not replaced by an exception aimed at the base ruling.
            facts["rules"][restriction]=(owner,"P-2612" if not wanted else "P-2611","禁止","无")
            # Later text has an apparent release, but its confirmation lies beyond the reporting cutoff.
            facts["rules"][late]=(owner,"P-2612","允许",restriction)
            for key,moment in ((baseline,980),(edit,1060),(restriction,1080),(late,1380)):
                facts["releases"][key]=("已确认",moment)
        elif kind=="path":
            facts["scopes"][owner]=(WINDOW[0] if wanted or index%2 else "P-2611",
                                    WINDOW[1] if wanted or index%2==0 else "暂估")
        else:
            used_a=rng.randrange(6,13)
            used_b=rng.randrange(2,6)
            returned=rng.randrange(2,5)
            final=3 if wanted else (1+index%2)
            facts["capacity"][owner]=(final+used_a+used_b-returned,)
            for suffix,action,hours,booked,status,confirmed in (
                (1,"占用",used_a,1000,"核可",1010),(2,"占用",used_b,1060,"核可",1100),
                (3,"释放",returned,1190,"核可",1220),(4,"释放",7,1150,"待核",1190),
                (5,"占用",11,1280,"核可",1390),
            ):
                key=f"FL-{index:02d}{suffix}"
                facts["entries"][key]=(owner,action,hours,booked)
                facts["approval"][key]=(status,confirmed)
    if kind=="path":
        facts["routes"]={"CH-472":("批准","BC-17",3,6),"CH-831":("批准","BC-96",1,1)}
        facts["closures"]={"BC-17":("可写",),"BC-96":("已封存",)}
    for name in SECTIONS:
        pairs=list(facts[name].items())
        rng.shuffle(pairs)
        facts[name]=dict(pairs)
    return facts


def evaluate(kind,facts):
    links=facts["links"]
    if kind=="override":
        by_owner={}
        for owner in links.values():
            active={key:(decision,parent) for key,(target,period,decision,parent) in facts["rules"].items()
                    if target==owner and period==WINDOW[0] and facts["releases"][key][0]=="已确认"
                    and facts["releases"][key][1]<=CUTOFF}
            assert all(parent=="无" or facts["rules"][parent][0]==owner for _,parent in active.values())
            parents={parent for _,parent in active.values() if parent!="无"}
            live={key:choice for key,(choice,_) in active.items() if key not in parents}
            by_owner[owner]=live
        updates={v for v,owner in links.items() if by_owner[owner] and all(d=="允许" for d in by_owner[owner].values())}
        return {"required":sorted(updates),"operative_rules":by_owner}
    if kind=="path":
        eligible=sorted((cost,rank,key) for key,(status,batch,cost,rank) in facts["routes"].items()
                        if status=="批准" and facts["closures"][batch]==("可写",))
        assert eligible and (len(eligible)==1 or eligible[0][:2]!=eligible[1][:2])
        updates={v for v,owner in links.items() if facts["scopes"][owner]==WINDOW}
        return {"required":sorted(updates),"path":eligible[0][2],"eligible_paths":[row[2] for row in eligible]}
    available={key:capacity for key,(capacity,) in facts["capacity"].items()}
    applied={key:[] for key in available}
    for key,(owner,action,hours,booked) in facts["entries"].items():
        state,approved=facts["approval"][key]
        if state=="核可" and max(booked,approved)<=CUTOFF:
            available[owner]+=hours if action=="释放" else -hours
            applied[owner].append(key)
    return {"required":sorted(v for v,owner in links.items() if available[owner]>=3),
            "intermediate":available,"applied":{key:sorted(ids) for key,ids in applied.items()}}


def independent(kind,facts):
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE view(id, owner)")
        db.executemany("INSERT INTO view VALUES (?,?)",facts["links"].items())

        def load(name,columns,key):
            db.execute(f"CREATE TABLE {name}({columns})")
            rows=[(label,*params) for label,params in facts[key].items()]
            db.executemany(f"INSERT INTO {name} VALUES ({','.join('?' for _ in rows[0])})",rows)
        if kind=="override":
            load("r","id,owner,period,effect,parent","rules")
            load("a","id,state,moment","releases")
            rows=db.execute("""
                WITH active AS (
                    SELECT r.* FROM r JOIN a USING(id) WHERE period=? AND state='已确认' AND moment<=?
                ), remaining AS (
                    SELECT b.* FROM active b WHERE NOT EXISTS
                        (SELECT 1 FROM active x WHERE x.owner=b.owner AND x.parent=b.id)
                )
                SELECT v.id FROM view v JOIN remaining r ON r.owner=v.owner
                GROUP BY v.id HAVING SUM(r.effect='禁止')=0 AND SUM(r.effect='允许')>0
            """,(WINDOW[0],CUTOFF))
            return {"required":sorted(x[0] for x in rows)}
        if kind=="path":
            load("routes","id,state,batch,cost,priority","routes")
            load("closures","batch,tag","closures")
            load("scope","owner,period,source","scopes")
            winner,=db.execute("SELECT id FROM routes JOIN closures USING(batch) WHERE state='批准' AND tag='可写' "
                              "ORDER BY cost,priority LIMIT 1").fetchone()
            rows=db.execute("SELECT view.id FROM view JOIN scope USING(owner) WHERE period=? AND source=?",WINDOW)
            return {"required":sorted(x[0] for x in rows),"path":winner}
        load("cap","owner,hours","capacity")
        load("entries","id,owner,action,hours,booked","entries")
        load("approved","id,state,moment","approval")
        rows=list(db.execute("""
            WITH enrolled AS (
                SELECT owner,SUM(CASE action WHEN '释放' THEN hours ELSE -hours END) AS amount
                FROM entries JOIN approved USING(id) WHERE state='核可' AND booked<=? AND moment<=?
                GROUP BY owner
            )
            SELECT view.id,view.owner,cap.hours+COALESCE(enrolled.amount,0)
            FROM view JOIN cap USING(owner) LEFT JOIN enrolled USING(owner)
        """,(CUTOFF,CUTOFF)))
        return {"required":sorted(view for view,owner,value in rows if value>=3),
                "intermediate":{owner:value for view,owner,value in rows}}


def checked(kind,facts):
    result=evaluate(kind,facts)
    alternate=independent(kind,facts)
    assert all(result[k]==v for k,v in alternate.items()),(result,alternate)
    return result


def ablate(kind,facts,target,truth):
    alternate=deepcopy(facts)
    owner=facts["links"][target]
    if kind=="override":
        active={k for k,(o,period,decision,parent) in facts["rules"].items() if
                o==owner and decision=="允许" and parent!="无" and facts["releases"][k][1]<=CUTOFF}
        chosen,=active
        other=list(alternate["rules"][chosen])
        other[-1]="无"
        alternate["rules"][chosen]=tuple(other)
        masked={"object":chosen,"field":"明确替代的条款号","old":facts["rules"][chosen][-1],"alternative":"无"}
    elif kind=="path":
        alternate["closures"]["BC-96"]=("可写",)
        masked={"object":"BC-96","field":"关账状态","old":"已封存","alternative":"可写"}
    else:
        event,=[k for k in truth["applied"][owner] if facts["entries"][k][1]=="释放"]
        alternate["approval"][event]=("待核",facts["approval"][event][1])
        masked={"object":event,"field":"复核确认","old":"核可","alternative":"待核"}
    replacement=checked(kind,alternate)
    assert truth["required"]!=replacement["required"] if kind!="path" else truth["path"]!=replacement["path"]
    return {"masked_evidence":masked,"alternative":replacement}
