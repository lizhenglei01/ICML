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
