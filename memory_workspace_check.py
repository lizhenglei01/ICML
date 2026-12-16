"""Offline reconciliation control on copies of two sealed archives. No new model task."""
import re
import sqlite3
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from docx import Document
from openpyxl import load_workbook

from ceiling_memory import LABEL, RUN, ensure
from report_memory import verify_anchor
from research_archive import digest, read, write

WAREHOUSE = 'office_followup_20261215_inventory_build'
INVENTORY = ('case-374210', 'case-272712', 'case-793107')


def extract(path):
    """Key by the public JC label, never a physical row or manifest column number."""
    book = load_workbook(path, read_only=True, data_only=True)
    rows = {}
    for sheet in book:
        for label, value in sheet.values:
            m = re.fullmatch(r'(原始额度及常规预留|可用复核工时|现行发布凭单) (JC-\d+)', str(label))
            if m:
                key, ref = m.groups()
                obj = rows.setdefault(ref, {})
                ensure(key not in obj, 'duplicate public item')
                obj[key] = value
    book.close()
    ensure(len(rows) == 12, 'incomplete inventory ledger')
    result = {}
    for ref, obj in rows.items():
        start, routine = map(int, obj['原始额度及常规预留'].split('/'))
        result[ref] = dict(opening=start, reserved=routine, available=obj['可用复核工时'],
                           mandate=obj['现行发布凭单'])
    return result


def read_inventory(path):
    previous = None
    stages = []
    for case in INVENTORY:
        src = path / 'bundle/tasks' / case
        old = extract(src/'public/review.xlsx')
        after = extract(src/'private/reference/review.xlsx')
        ensure(previous is None or previous == old, 'inventory source lineage')
        notice = (src/'public/instruction.md').read_text()
        ensure('2025-Q4' in notice, 'period mismatch')
        contract = '\n'.join(p.text for p in Document(src/'public/policy.docx').paragraphs)
        ensure('撤销在库件数更正不影响它' in contract, 'reservation semantics')
        previous = after
        active = {}
        for k, v in after.items():
            charge = v['opening'] - v['reserved'] - v['available']
            ensure(charge >= 0 and (charge == 0) == (v['mandate'] == '初版'), k)
            if charge:
                active[k] = charge
        routine = sum(v['reserved'] for v in after.values())
        total = sum(v['opening'] - v['available'] for v in after.values())
        ensure(total == routine + sum(active.values()), 'reserve was not independent')
        stages.append(dict(case=case, rows=after, reserve=routine, active=active, total=total,
                           notice=digest(src/'public/instruction.md'),
                           input=digest(src/'public/review.xlsx'),
                           reference=digest(src/'private/reference/review.xlsx')))
    ensure(stages[0]['active'] and not stages[1]['active'] and stages[2]['active'], 'withdrawal missing')
    ensure(len({s['reserve'] for s in stages}) == 1, 'reserve drift')
    return stages


def hotel(root, n):
    state = read(root/f'T{n}/state.json')
    path = root/f'T{n}/reference/review.xlsx'
    w = load_workbook(path, data_only=False)
    s = w['工时流水']
    lines = [s[f'E{i}'].value for i in range(6, 7+n)]
    reserve = s[f'D{n+6}'].value
    views = s[f'C{n+6}'].value
    w.close()
    live = {k: x['hours'] for k,x in state['items'].items() if x['hours']}
    ensure(state['independent_verified'] and views == len(live), 'unverified state')
    ensure(sum(live.values())+reserve == sum(lines) == state['total'], 'hotel source discrepancy')
    return dict(turn=n, total=sum(lines), reserve=reserve, active=live, reference=digest(path))


def allocations(hotel, inventory):
    entries = {f'hotel/{k}': v for k,v in hotel['active'].items()}
    entries.update({f'inventory/{k}': v for k,v in inventory['active'].items()})
    for key, source in [('hotel', hotel), ('inventory', inventory)]:
        entries[key + '/reserved'] = source['reserve']
    ensure(sum(entries.values()) == hotel['total']+inventory['total'], 'joint balance drift')
    return entries


def diff(expected, observed):
    return {k: [expected.get(k, 0), observed.get(k, 0)] for k in sorted(set(expected) | set(observed))
            if expected.get(k, 0) != observed.get(k, 0)}


def mutations(root, inventory, combined):
    # Counterfactual costs come from the sealed business worlds and the two official ledgers.
    other = read(root/'strength.json')['interventions']['no_K_limit']['T12']
    added = set(other['live'][1]) - set(other['live'][0])
    ensure(len(added) == 1, 'no isolated hotel control')
    hotel_key = 'hotel/' + next(iter(added))
    value = other['total'][1] - other['total'][0]
    keys = [k for k,v in inventory[-1]['active'].items() if v == value]
    ensure(value > 0 and len(keys) == 1, 'no matching inventory route')
    inv_key = 'inventory/' + keys[0]
    target = combined[-1]
    ensure(hotel_key not in target and target[inv_key] == value, 'bad pairing')
    swap = {**target, hotel_key: value}
    swap.pop(inv_key)
    errors = diff(target, swap)
    ensure(sum(swap.values()) == sum(target.values()) and set(errors) == {hotel_key, inv_key}, 'swap undetected')
    stale = {**combined[1], **{k:v for k,v in combined[0].items() if k.startswith('inventory/')}}
    over = {**combined[1], 'inventory/reserved':0}
    report = {}
    for tag, pair, wrong in [('stale_mandate',1,stale), ('erase_reserve',1,over), ('net_zero_swap',2,swap)]:
        expected = combined[pair]
        bad = diff(expected, wrong)
        ensure(bad, 'not diagnostic')
        report[tag] = dict(target=sum(expected.values()), observed=sum(wrong.values()), errors=bad)
    return report


def sql_reconcile(h, inv):
    """An independent subtotal from the source balances, without using per-route deltas."""
    with sqlite3.connect(':memory:') as db:
        db.execute('create table jc (id text primary key, opening int, remaining int, reserved int, mandate text)')
        db.executemany('insert into jc values (?,?,?,?,?)', [
            (k,r['opening'],r['available'],r['reserved'],r['mandate']) for k,r in inv['rows'].items()])
        total, reserve, replaced = db.execute(
            "select sum(opening-remaining) + ?, sum(reserved), sum(mandate!='初版') from jc", (h['total'],)).fetchone()
        ensure(reserve == inv['reserve'] and replaced == len(inv['active']), 'SQL discrepancy')
        return total


def calc_probes(root, inventory, combined):
    """Inject a brought-forward balance into scratch copies of sealed references only.

    Calc recalculates the chain and two shadow predicates built from the real DV/CF definitions.
    This does not claim a GUI displayed a prompt or a particular color.
    """
    with TemporaryDirectory() as tmp:
        d = Path(tmp)
        out = d/'calc'
        out.mkdir()
        expected = {}
        for i, row in enumerate(inventory, 10):
            for fault in ('none','break','bounds'):
                x = load_workbook(root/f'T{i}/reference/review.xlsx')
                s = x['工时流水']
                panel = x['区域底册']
                check = x['签核台账']
                s['E6'] = row['total']
                if fault == 'break':
                    check['H3'] = f"='工时流水'!F{i+5}"
                # Use the last valid input, a real negative charge, and the rule ranges on the edited ledger.
                vr, = s.data_validations.dataValidation
                block, = s.conditional_formatting
                cf, = s.conditional_formatting[block]
                ensure((vr.type, vr.operator, str(vr.sqref), vr.formula1, vr.formula2) ==
                       ('whole','between',f'C6:C{i+6}','0','LimitViews'), 'validation range drift')
                ensure((cf.type,cf.operator,str(block.sqref),cf.formula) ==
                       ('cellIs','lessThan',f'E6:E{i+6}',['CreditLine']), 'format range drift')
                trigger = next(k for k in range(i+6, 6, -1) if s[f'E{k}'].value < 0)
                ensure(s['G3'].value == f'=F{i+7}', 'subtotal pointer drift')
                s[f'C{i+6}'] = 12
                if fault == 'bounds':
                    panel['B6'] = None
                    check['H4'] = s[f'E{trigger}'].value
                c = f'C{i+6}'
                s['J1'] = f'=IF(AND({c}>=0,{c}<={vr.formula2},INT({c})={c}),1,0)'
                s['J2'] = f'=IF(E{trigger}<{cf.formula[0]},1,0)'
                name = f'view_{i}_{fault}.xlsx'
                x.save(d/name)
                x.close()
                total = sum(combined[i-10].values())
                bit = int(fault != 'bounds')
                expected[name] = dict(turn=i, target=total, predicates=[bit,bit],
                                      limit=11 if not bit else 12, broken=fault=='break')
        proc = subprocess.run(['/usr/bin/soffice','-env:UserInstallation='+(d/'profile').as_uri(),
            '--headless','--convert-to','xlsx','--outdir',str(out),*(str(d/f) for f in expected)],
            text=True,capture_output=True,timeout=120)
        ensure(proc.returncode == 0, proc.stderr)
        for name, result in expected.items():
            x = load_workbook(out/name,data_only=True)
            n = result['turn']
            s = x['工时流水']
            panel = x['区域底册']
            chain = [s[f'F{n+7}'].value, s['G3'].value, x['签核台账']['H3'].value, panel['F2'].value]
            bits = [s['J1'].value,s['J2'].value]
            ensure(all(type(x) in (int,float) for x in chain+bits), ('unavailable cache',name))
            ensure(panel['F3'].value == result['limit'] and bits == result['predicates'], (name,bits))
            ensure(chain[:2] == [result['target']]*2 and chain[2] == chain[3] and
                   (chain[-1] != result['target']) == result['broken'], (name,chain))
            result.update(path_values=chain, bounds=[panel['F3'].value,panel['F4'].value], actual_predicates=bits)
            x.close()
        return expected


def audit(archive, path):
    archives = {RUN+'_build':LABEL, WAREHOUSE:'office_followup_inventory_build'}
    anchors = {key:verify_anchor(archive,key,value) for key,value in archives.items()}
    root = archive/(RUN+'_build')/'bundle'
    ensure('2025-Q4' in (root/'T1/instruction.md').read_text(), 'different hotel period')
    warehouses = read_inventory(archive/WAREHOUSE)
    hotels = [hotel(root, i) for i in (10,11,12)]
    combined = [allocations(h, w) for h, w in zip(hotels, warehouses)]
    totals = [sql_reconcile(h, w) for h, w in zip(hotels, warehouses)]
    ensure(totals == [sum(c.values()) for c in combined], 'cross-workspace discrepancy')
    controls = mutations(root, warehouses, combined)
    calc = calc_probes(root, warehouses, combined)
    ensure(anchors == {k:verify_anchor(archive,k,v) for k,v in archives.items()}, 'input changes')
    report = dict(design='Synthetic juxtaposition of reference ledgers. Phase order, not a common historical time line.',
                  additional_model_tasks=0, references=anchors, inventory=warehouses, hotel=hotels,
                  allocations=combined, totals=totals, controls=controls, calc=calc,
                  limitation='Validates formula behavior and derived predicates, not the Excel UI or model transfer.')
    write(path, report)
    print(totals, len(calc), controls['net_zero_swap'])


if __name__ == '__main__':
    audit(*map(Path, sys.argv[1:]))
