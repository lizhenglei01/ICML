"""Independent relational solution, including legal completions, ranks and holds."""

import sqlite3
from contextlib import closing

METRICS = {
    "hotel": ("1.0*(a+extra)/b", "a+extra>=b and k<=l", "q"),
    "procurement": ("k", "(a+b)+2*extra>=170 and k<=l", "k*q"),
    "inventory": ("a*b+(k+extra)*l", "a*b+(k+extra)*l>=30000", "q"),
    "logistics": ("1.0*(a+extra)/b+1.0*k/l", "(a+extra)*l+k*b>2*b*l", "q"),
    "finance": ("a-k+extra-b+l", "a>=b and k<=l and a-k+extra-b+l>=5", "q"),
}


def independent(data):
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(
            """
          create table items(id text primary key, band, a,b,k,l,e,q);
          create table claims(doc text primary key, subject, power, conclusion);
          create view bits as select 0 as b union all select 1;
          create view alternatives as
            select distinct subject, null as u, null as v, conclusion='核定' as approved
            from claims where conclusion<>'待补' and power=(select max(power) from claims)
            union all
            select distinct subject,x.b,y.b,x.b*y.b from claims,bits x,bits y where conclusion='待补';
          create view expanded as select id,band,a,b,k,l,q,u,v,approved,
             case when subject=id then approved*e else e end extra from alternatives cross join items where band!='已结';
        """
        )
        db.executemany("insert into items values(?,?,?,?,?,?,?,?)", data["rows"])
        db.executemany("insert into claims values(?,?,?,?)", data["claims"])
        t = data["theme"]
        score, ok, qty = METRICS[t]
        db.execute(
            f"create view merits as select *,{score} as merit,({ok}) as valid,{qty} as value from expanded"
        )
        if t in ("procurement", "finance"):
            direction = "asc" if t == "procurement" else "desc"
            db.execute(
                f"""create view winners as select u,v,approved,id,rank() over
                        (partition by u,v,approved order by merit {direction}) place from merits where valid"""
            )
            index = "id"
        else:
            filt = "having avg(merit)>2" if t == "logistics" else ""
            db.execute(
                f"""create view winners as select u,v,approved,band,rank() over
             (partition by u,v,approved order by avg(merit) desc) place from merits group by u,v,approved,band {filt}"""
            )
            index = "band"
        db.execute(
            f"""create view results as select m.u,m.v,m.approved,m.id,
         case when m.valid and w.place<=2 then m.value else 0 end amount from merits m left join winners w
           on w.u is m.u and w.v is m.v and m.approved=w.approved and m.{index}=w.{index}
         union all select u,v,approved,id,q from alternatives cross join items where band='已结'"""
        )
        ids = [r[0] for r in db.execute("select doc from claims order by doc")]
        rows = {
            i: [s, v, ids if flag else []]
            for i, s, v, flag in db.execute(
                """
        select id,case when min(amount)<>max(amount) then '暂停待决'
        when max(amount)=0 then '确定不通过' else '正常执行' end,
        case when count(distinct amount)=1 then max(amount) else 0 end, count(distinct amount)>1
        from results group by id"""
            )
        }
        worlds = {}
        for u, v, grant, key, amount in db.execute(
            "select * from results order by u,v,approved,id"
        ):
            state = {"终裁": grant} if u is None else {ids[0]: u, ids[1]: v}
            worlds.setdefault((u, v, grant), dict(state=state, grant=grant, values={}))[
                "values"
            ][key] = amount
        total = db.execute(
            "select sum(v) from (select min(amount) v from results group by id having count(distinct amount)=1)"
        ).fetchone()[0]
        return dict(rows=rows, total=total, worlds=list(worlds.values()))
