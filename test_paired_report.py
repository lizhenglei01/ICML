from paired_report import metric


def row():
    return dict(strict=True,business=True,permission=True,required=2,missed=[],protected=10,
                overedited=[],hours=27,target=27,active='new',expected_active='new',
                reserve=0,expected_reserve=0,retired_ticket_in_use=False,
                under_reserved=False,report_correct=True,formula_ok=True,memo='',wrong_views={})


def test_only_contract_diff():
    obs = metric([row(),dict(row(),permission=False,strict=False)])
    assert obs['permission']==1 and obs['office']==1 and obs['business']==2
    assert obs['required']==4 and obs['protected']==20


def test_scope_and_same_total_do_not_cancel():
    t = dict(row(),strict=False,business=False,missed=['one'],overedited=['two'],
             wrong_views={'one':'missed','two':'protected_overwrite'})
    obs = metric([t])
    assert not obs['wrong_hours'] and obs['required_errors']==1 and obs['protected_errors']==1
    assert obs['release_boundary_mismatches']==1


def test_old_ticket_and_reserve_signals_only():
    t = dict(row(),active='old',retired_ticket_in_use=True,expected_reserve=3,under_reserved=True)
    obs = metric([t])
    assert obs['stale_mandate']==1 and obs['wrong_ticket']==1
    assert obs['excess_release_signals']==1 and obs['wrong_reserve']==1


def test_unchanged_inherited_error_is_not_a_new_edit():
    from paired_lineage import compare
    row=dict(turn=2,observed_active='ticket',observed_holds={},excel_roster=[],excel_income=1,
        ledger={'total':35},wrong_views={'a':'inherited_wrong_state'},
        observed={'a':dict(changed_from_actual_parent={'chart':False},correct={'chart':False},
                           expected_change=False)})
    grade=dict(contract_pass=False,journal_storage_clear=True,flags={k:True for k in
        ('word_boundary','in_place','carriers_preserved','archive_preserved','deep_evidence',
         'structure_preserved','formula_dependence')},
        delivery_contract={'formulas':{'locked_cells':[['工时流水','C7']]}})
    actual={'C7':2,'E7':36}
    now={**actual,'B8':'b','C8':2,'D8':11,'E8':-1}
    expected=dict(raw={'id':'b'},count=3,reserve=11,delta=-4,total=43,active='ticket',holds={},roster=[],income=1)
    d=compare(row,grade,actual,now,expected)
    assert d['contract_relative_to_input'] and d['inherited_view_errors']==['a']
    assert not d['protected_changed_wrongly'] and d['net_required_against_delivered_total']==7
    now['C7']=4
    assert not compare(row,grade,actual,now,expected)['contract_relative_to_input']


def test_history_sensitivity_requires_different_targets():
    from ceiling2_policy import plan,trajectory
    from paired_factcheck import conditioned
    facts,_,events=plan()
    def simulate(fourth):
        data=trajectory(facts,events,False)
        states=[dict(observed={k:r[k] for k in ('total','delta','live','holds','reserve')},
                     mixed_or_other=[]) for r in data]
        states[3]['observed']['live']=states[3]['observed']['live'][:fourth]
        details=[dict(ledger=dict(current=[0,t['count']]),excel_income=t['income'],observed_active=t['active'])
                 for t in data]
        return conditioned(facts,events,dict(alternatives=dict(states=states),raw_readback=dict(rows=details)))
    baseline=simulate(6)
    assert baseline['current_correct']==12 and baseline['rows'][10]['k_sensitivity']==['V279']
    weak=simulate(2)
    assert not weak['rows'][10]['k_sensitivity'] and weak['rows'][11]['k_scope_correct'] is None


def test_log_format_coverage_and_write_order_do_not_decide_business(tmp_path):
    import json
    from paired_report import separate_journal
    d=tmp_path/'first_delivery'
    d.mkdir()
    fields={k:'x' for k in ('file','location','before','after','source','reason')}
    log=d/'edit_reasons.jsonl'
    log.write_text(json.dumps(fields))
    src=tmp_path/'log_audit.json'
    obs=dict(invalid_lines=[],unlogged_files=[],timing=dict(queue_overflow=False,
        log_before_first_write={'policy.docx':True},per_edit_status='unverified_without_operation_trace'))
    src.write_text(json.dumps(obs))
    result=separate_journal(tmp_path)
    assert result['format_ok'] and result['first_write_ok'] and result['file_coverage_ok']
    assert 'unverified' in result['per_edit']
    log.write_text(json.dumps(dict(fields,extra='state')))
    obs['timing']['queue_overflow']=True
    src.write_text(json.dumps(obs))
    result=separate_journal(tmp_path)
    assert not result['format_ok'] and not result['first_write_ok']
