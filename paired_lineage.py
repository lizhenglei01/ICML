"""Classify discrepancies relative to BOTH the authorized target and the actual inherited input."""
from collections import Counter
from pathlib import Path
from openpyxl import load_workbook
from research_archive import read


def history(xlsx, turn):
    w=load_workbook(xlsx,read_only=True,data_only=False)
    s=w['工时流水']
    old={f'{c}{i}':s[f'{c}{i}'].value for c in 'BCDEF' for i in range(6,7+turn)}
    w.close()
    return old


def compare(row, score, old, now, state):
    n=row['turn']
    # Locked rows are defined by the actual previous delivery, not an error-free substitute.
    changed={k:[v,now.get(k)] for k,v in old.items() if now.get(k)!=v}
    mismatches=score['delivery_contract']['formulas']['locked_cells']
    kept=[]
    other=[]
    for sheet,cell in mismatches:
        if sheet=='工时流水' and cell in old and now.get(cell)==old[cell]:
            kept.append(cell)
        else:
            other.append([sheet,cell])
    contract=score['contract_pass']
    if not contract and kept and not other and not changed:
        contract=all(score['flags'][key] for key in ('word_boundary','in_place','carriers_preserved',
            'archive_preserved','deep_evidence','structure_preserved','formula_dependence')) and score['journal_storage_clear']
    views={}
    for k,v in row['observed'].items():
        changed_now=any(v['changed_from_actual_parent'].values())
        accurate=all(v['correct'].values())
        if not accurate and not changed_now:
            views[k]='missed' if v['expected_change'] else 'inherited'
        elif not accurate:
            views[k]='wrong_write' if v['expected_change'] else 'new_protected_edit'
        elif v['expected_change'] and not changed_now:
            views[k]='target_already_present'
        elif not v['expected_change'] and changed_now:
            views[k]='repaired_prior_error'
    due=7+n-1
    current=[now[f'{letter}{due}'] for letter in 'BCDE']
    expected=[state['raw']['id'],state['count'],state['reserve'],state['delta']]
    previous=[x for k,x in old.items() if k.startswith('E')]
    anchored=state['total']-sum(previous) if all(type(v) in (float,int) for v in previous) else None
    return dict(turn=n,kept_incorrect_prior_cells=kept,changed_history=changed,
                other_locked=other,contract_relative_to_input=contract and not changed,
                current_line=current,canonical_line=expected,same_current_line=current==expected,
                net_required_against_delivered_total=anchored,view_motion=views,
                protected_changed_wrongly=[k for k,v in views.items() if v=='new_protected_edit'],
                inherited_view_errors=[k for k,v in views.items() if v=='inherited'],
                correct_live_business=(row['observed_active']==state['active'] and
                    row['observed_holds']==state['holds'] and row['excel_roster']==state['roster'] and
                    row['excel_income']==state['income'] and row['ledger']['total']==state['total']
                    and current[:3]==expected[:3] and not row['wrong_views']))


def diagnostic(source, trials, result):
    prior=history(source/'initial/review.xlsx',0)
    reports=[]
    for row in result['rows']:
        n=row['turn']
        p=trials/f'T{n}'
        if 'whole_pass' not in row:
            break
        now=history(p/'first_delivery/review.xlsx',n)
        report=compare(row,read(p/'layered_evaluation.json'),prior,now,read(source/f'T{n}/state.json'))
        reports.append(report)
        prior=now
    return dict(rows=reports,summary=dict(
        contract_relative_to_input=sum(r['contract_relative_to_input'] for r in reports),
        current_business_matches=sum(r['correct_live_business'] for r in reports),
        protected_actual_wrong_writes=sum(len(r['protected_changed_wrongly']) for r in reports),
        inherited_chart_discrepancies=sum(len(r['inherited_view_errors']) for r in reports),
        history_edits=sum(bool(r['changed_history']) for r in reports),
        motion=dict(Counter(x for r in reports for x in r['view_motion'].values()))))
