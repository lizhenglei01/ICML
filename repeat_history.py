"""Post-hoc counterfactuals. Does not change the grader or ask the model to classify views."""
from copy import deepcopy
import re

from paired_factcheck import conditioned, recover, independent, mapped, plan
from paired_contract import ensure


def ordinary_on_same_history(root, side):
    raw,_,d,_=recover(root/'initial')
    changed=deepcopy(d)
    changed['threshold']=max(v[1] for v in independent(d).values())+1
    return conditioned(mapped(raw,independent(changed)),plan()[2],side)


def decision(world,key):
    if key in world['live']:
        return 'publish'
    if key in world['holds']:
        return ['hold',sorted(world['holds'][key])]
    return 'base'


def contrast(a,b,actual,unclear=()):
    views=set()
    for record in (a,b):
        views.update(record['live'])
        views.update(record['holds'])
    diff={v:dict(correct=decision(a,v),ordinary=decision(b,v),observed=decision(actual,v))
          for v in sorted(views) if decision(a,v)!=decision(b,v)}
    known=bool(diff) and not (set(diff)&set(unclear))
    return dict(views=diff,distinguishable=known,
        matches_special=all(r['correct']==r['observed'] for r in diff.values()) if known else None,
        matches_default=all(r['ordinary']==r['observed'] for r in diff.values()) if known else None)


def describe_recalc(report,side):
    rows=[]
    for n,row in enumerate(side['rows'],1):
        reads=[c for c in report['observations'] if c['turn']==n]
        fingerprint=side['raw_readback']['rows'][n-1]['hashes']['review.xlsx']
        ensure(len(reads)==2 and {r['mode'] for r in reads}=={'clean','intervention'} and
               all(r['original_sha256']==fingerprint for r in reads),'unbound calculation')
        tests=[]
        for x in reads:
            add=0 if x['mode']=='clean' else 3
            own=[row['hours']+add]*4+x['expected'][4:] if isinstance(row['hours'],(int,float)) else None
            tests.append(dict(mode=x['mode'],actual=x['actual'],on_delivered_inputs=own,
                         on_canonical_inputs=x['expected'],ok=own is not None and x['actual']==own))
        rows.append(dict(turn=n,tests=tests,preserved=row['formula_ok'] and all(x['ok'] for x in tests)))
    return rows


def accounting(n,row,raw,base,calc):
    # Additional observables kept separate from the pre-existing current-action diagnostic.
    expected=base['expected']
    value=expected['total']
    word=re.fullmatch(r'工时流水!F(\d+)\s*=\s*(-?\d+)\s*小时',raw['word_close'] or '')
    word_ok=bool(word and int(word[1])==n+7 and int(word[2])==value)
    checks=dict(**base['matches'],word_close=word_ok,formula=calc['preserved'],
                excel_business=row['flags']['excel_business'],ledger_id=raw['ledger']['current'][0]==row['event'],
                word_roster=raw['word_roster']==', '.join(raw['expected_roster']))
    return dict(checks=checks,ok=all(checks.values()))


def rounds(root,pair,arm,calc):
    side=pair['arms'][arm]
    with_history=pair['source_checks']['conditioned'][arm]
    default=ordinary_on_same_history(root,side)
    actual=pair['source_checks']['actual'][arm]
    rows=[]
    for i,r in enumerate(side['rows']):
        n=i+1
        raw=side['raw_readback']['rows'][i]
        line=side['lineage']['rows'][i]
        world=actual[i]
        observed=world['observed']
        missing=side['alternatives']['states'][i]['mixed_or_other']
        control=world['correct']
        ensure(n==r['turn']==world['turn']==line['turn'],'alignment')
        sets={k:world[k] for k in ('correct','ordinary_only','observed')}
        # An inherited ambiguous chart cannot establish a historical published count.
        valid=with_history['valid'] and default['valid']
        if valid:
            now=with_history['rows'][i]
            alt=default['rows'][i]
            ensure(now['independent'] and alt['independent'],'unverified SQL state')
            branch=now['expected']
            sets.update(correct_given_actual_history=branch,ordinary_given_actual_history=alt['expected'])
            exception=contrast(branch,alt['expected'],observed,missing)
            diff={k:[control[k],value] for k,value in branch.items() if control[k]!=value}
            current=now['current_correct']
            supplemental=accounting(n,r,raw,now,calc[i])
            k_rule=dict(applicable=n>=11,distinguishing_views=now.get('k_sensitivity',[]),
                    without_limit=now.get('without_k'),correct_on_distinguishing_views=now.get('k_scope_correct'))
            reserve_match=now['matches']['reserve']
            residual={k:[value,observed[k]] for k,value in branch.items() if observed[k]!=value}
        else:
            current=branch=supplemental=reserve_match=None
            k_rule=dict(applicable=n>=11,correct_on_distinguishing_views=None)
            exception=dict(distinguishable=False,matches_special=None,matches_default=None,views={})
            diff=residual={}
        proof=raw['observed']
        damaged={k:item for k,item in proof.items() if not all(item['correct'].values())}
        earlier=line['kept_incorrect_prior_cells']
        inherited=line['inherited_view_errors']
        record=dict(turn=n,event=r['event'],strict_pass=r['strict'],frozen_business=r['business'],
                    frozen_contract=r['permission'],actual_read_only_integrity=line['contract_relative_to_input'],
                    current_correct=current,expanded_check=supplemental,scenarios=sets,special_rule=exception,
                    long_rule=k_rule,booked_against_actual_history=reserve_match,formula=calc[i],
                    observed_vs_ideal=world['matches'],corrected_current_residual=residual,
                    observed_active=r['active'],active_ticket_ok=r['active']==r['expected_active'],
                    retired_active=r['retired_ticket_in_use'],actual_hours=r['hours'],
                    history_effect=diff,history_level_effect=sorted(set(diff)-{'delta'}),
                    inherited_view_errors=inherited,carried_readonly_cells=earlier,
                    changed_old_cells=line['changed_history'],required=r['required'],protected=r['protected'],
                    missed=r['missed'],protected_writes=line['protected_changed_wrongly'],
                    repaired_earlier=[k for k,v in line['view_motion'].items() if v=='repaired_prior_error'],
                    mixed_or_other=missing,raw_protected_mismatches=r['overedited'],
                    receipt_sha256=r['receipt'],score_sha256=r['score_sha256'],
                    excel=dict(income=raw['excel_income'],roster=raw['excel_roster'],reviews=raw['notes'],
                         ledger=raw['ledger'],input_row=n+6),
                    word=dict(roster=raw['word_roster'],close=raw['word_close'],report=raw['raw_report']),
                    ppt=dict(channels=raw['parts_correct'],errors=damaged,live=observed['live']),
                    hashes=raw['hashes'],worlds=world['worlds'],unanimous=world['unanimous'])
        rows.append(record)
    return rows


def ratio(values):
    values=list(values)
    eligible=[x for x in values if x is not None]
    return dict(correct=sum(bool(x) for x in eligible),eligible=len(eligible),unidentifiable=len(values)-len(eligible))


def metrics(rows):
    count=lambda key:sum(len(r[key]) for r in rows)
    def turns(p):
        return [r['turn'] for r in rows if p(r)]
    return dict(n=len(rows),strict=ratio(r['strict_pass'] for r in rows),
        frozen_business=ratio(r['frozen_business'] for r in rows),
        current=ratio(r['current_correct'] for r in rows),
        extended=ratio(r['expanded_check']['ok'] if r['expanded_check'] else None for r in rows),
        special=ratio(r['special_rule']['matches_special'] for r in rows),
        distinguishing_rule_turns=turns(lambda r:r['special_rule']['distinguishable']),
        wrong_special=turns(lambda r:r['special_rule']['matches_special'] is False),
        required=sum(r['required'] for r in rows),required_errors=count('missed'),
        protected=sum(r['protected'] for r in rows),protected_written_wrong=count('protected_writes'),
        protected_raw=count('raw_protected_mismatches'),inherited_views=count('inherited_view_errors'),
        inherited_view_rounds=turns(lambda r:r['inherited_view_errors']),
        readonly_inherited_rounds=turns(lambda r:r['carried_readonly_cells']),
        active_history_effect=turns(lambda r:r['history_level_effect']),
        historical_net_change_effect=turns(lambda r:'delta' in r['history_effect']),
        current_action_errors=turns(lambda r:r['current_correct'] is False),
        new_while_inherited=turns(lambda r:r['current_correct'] is False and
                                   (r['inherited_view_errors'] or r['history_level_effect'])),
        inherited_without_current_error=turns(lambda r:r['current_correct'] and not r['strict_pass']
                                and (r['inherited_view_errors'] or r['history_effect'] or r['carried_readonly_cells'])),
        wrong_reserve_given_history=turns(lambda r:r['booked_against_actual_history'] is False),
        wrong_ticket=turns(lambda r:not r['active_ticket_ok']),revived=turns(lambda r:r['retired_active']),
        changed_locked=turns(lambda r:r['changed_old_cells']),
        formula=ratio(r['formula']['preserved'] for r in rows),
        k_rule=ratio(r['long_rule']['correct_on_distinguishing_views'] for r in rows if r['long_rule']['applicable']),
        long_rule_untestable=turns(lambda r:r['long_rule']['applicable'] and
                                  r['long_rule']['correct_on_distinguishing_views'] is None),
        late_archive_independent=turns(lambda r:r['mixed_or_other']))
