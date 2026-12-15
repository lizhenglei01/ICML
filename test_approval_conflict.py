from multifile_reconstruction.reasoning_graph_mvp.logic_first import approval_conflict as conflict


def test_terminal_revoke_is_not_overridden_by_later_resume():
    history = {
        "handoff":{"V001":("D","L")},
        "signatures":{"S1":("D","L","R1",500,"签批",2,"P1"),"S2":("D","L","R2",600,"签批",2,"P2")},
        "events":{"E1":("D","L","R1",1000,"作废","H1"),"E2":("D","L","R1",1110,"解除","H2")},
        "checks":{"H1":("核可",1020),"H2":("核可",1150)},
        "paths":{("P1","L"):"P1",("P2","L"):"P2"},
        "estimates":{"P1":("P-2612","S-4101",2,3),"P2":("P-2611","S-4101",2,12)},
    }
    correct=conflict.replay(history,2)
    assert correct["V001"]["winner"]=="S2"
    assert conflict.chosen(correct)==set(conflict.independent(history,2))==set()
    assert conflict.chosen(conflict.replay(history,2,"reopen_revoked"))=={"V001"}


def test_cost_cannot_be_replaced_by_latest_signing_time():
    history = {
        "handoff":{"V001":("D","L")},
        "signatures":{"S1":("D","L","R1",500,"签批",2,"P1"),"S2":("D","L","R2",600,"签批",2,"P2")},
        "events":{},"checks":{},
        "paths":{("P1","L"):"P1",("P2","L"):"P2"},
        "estimates":{"P1":("P-2612","S-4101",2,3),"P2":("P-2611","S-4101",2,12)},
    }
    assert conflict.chosen(conflict.replay(history,2))==set(conflict.independent(history,2))=={"V001"}
    assert not conflict.chosen(conflict.replay(history,2,"ignore_cost"))


def tied():
    return dict(handoff={"v": ("d", "l"), "outside": ("x", "l")},
                signatures={"a": ("d","l","R1",10,"签批",2,"p"),
                            "b": ("d","l","R2",10,"签批",2,"q"),
                            "c": ("x","l","R1",10,"签批",1,"p")},
                paths={("p","l"):"r", ("q","l"):"s"}, events={}, checks={},
                estimates={"r":("P-2612","S-4101",1,3),"s":("P-2612","S-4101",3,3)})


def compared(facts):
    py = conflict.replay(facts, 2)
    sql = conflict.independent(facts, 2, details=True)
    for v, row in sql.items():
        assert row == {k:val for k,val in py[v].items() if k not in ("histories","proof_steps")}
    assert sql["outside"]["action"] == "update"
    return sql["v"]


def test_rename_and_permute_business_tie():
    from office_borrow_audit import tie_audit
    assert tie_audit()["identifier_invariant"]
    for label in ("0","z"):
        f = tied()
        f["signatures"][label] = f["signatures"].pop("a")
        for variant in (f,{name:dict(reversed(list(rows.items()))) for name,rows in f.items()}):
            row = compared(variant)
            assert row["action"] == "hold" and row["winner"] is None
            assert set(row["blocker"]["parties"]) == {label,"b"}
            assert {b["action"] for b in row["blocker"]["branches"]} == {"update","preserve"}


def test_equal_conclusions_merge_without_picking_a_winner():
    f = tied()
    f["estimates"]["s"] = f["estimates"]["r"]
    row = compared(f)
    assert row["action"] == "update" and len(row["top_claims"]) == 2 and row["winner"] is None
    assert len(conflict.independent(f, 2)["v"]) == 2


def test_simultaneous_opposing_actions_are_not_sequenced_by_id():
    for first, second in (("X","Y"), ("Y","X")):
        f = tied()
        f["signatures"]["b"] = ("d","l","R2",10,"签批",1,"q")
        f["events"] = {first:("d","l","R1",20,"挂起","h"), second:("d","l","R1",20,"解除","i")}
        f["checks"] = {"h":("核可",22),"i":("核可",21)}
        for variant in (f,{name:dict(reversed(list(rows.items()))) for name,rows in f.items()}):
            row = compared(variant)
            assert row["action"] == "hold" and row["blocker"]["event_conflicts"] == ["X","Y"]
        f["events"]["Z"] = ("d","l","R1",30,"解除","h")
        assert compared(f)["action"] == "update"
        f["events"]["Z"] = ("d","l","R1",20,"作废","h")
        assert compared(f)["action"] == "preserve"


def test_ambiguous_only_route_and_irrelevant_ambiguity():
    f = tied()
    f["events"]={"x":("d","l","R1",20,"挂起","h"),"y":("d","l","R1",20,"解除","i")}
    f["checks"]={"h":("核可",21),"i":("核可",22)}
    f["signatures"]["b"]=("d","l","R2",10,"签批",3,"q")
    assert compared(f)["action"] == "preserve"
    del f["signatures"]["b"]
    row=compared(f)
    assert row["action"] == "hold" and row["no_active_possible"]
    f["checks"]["h"]=("待核",22)
    assert compared(f)["action"] == "update"


def test_explicit_delegation_is_limited_to_its_lane():
    f = tied()
    f["signatures"]["b"] = ("d","l","R2",20,"签批",1,"q")
    assert compared(f)["action"] == "update"
    f["time_lanes"] = ["other"]
    assert compared(f)["action"] == "update"
    f["time_lanes"] = ["l"]
    assert compared(f)["action"] == "preserve"
