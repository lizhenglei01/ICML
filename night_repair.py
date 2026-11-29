"""Freeze paired workbook repairs and score recalculated business behavior."""

from dataclasses import dataclass
from datetime import date, datetime
from math import isclose
from pathlib import Path
from random import Random
from shutil import copy2
from subprocess import TimeoutExpired, check_output
from tempfile import TemporaryDirectory

from openpyxl import Workbook, load_workbook
from openpyxl.utils.cell import get_column_letter
from openpyxl.workbook.properties import CalcProperties

from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_milestone_formulas import (
    METHOD, WORKBOOK_ERRORS, _json_value, _recalculate,
)
from research_archive import digest, read, write


CASES = {
    'hotel_ledger': (2711, 2712, 2713),
    'hr_cost': (2721, 2722, 2723),
    'clinic_schedule': (2731, 2732, 2733),
    'inventory_exposure': (2741, 2742, 2743),
}


@dataclass(frozen=True)
class Repair:
    title: str
    origin: str
    policy: str
    roots: dict
    downstream: dict
    probes: dict
    expected: dict
    overchange: dict


def point(book, key):
    sheet, cell = key.split('!')
    return book[sheet][cell]


def calendar_day(value):
    return value.date() if isinstance(value, datetime) else value


def patch(source, target, changes):
    book = load_workbook(source, keep_links=False)
    try:
        for address, value in changes.items():
            point(book, address).value = value
        book.calculation = CalcProperties(calcMode='auto', fullCalcOnLoad=True, forceFullCalc=True)
        book.save(target)
    finally:
        book.close()


def native_inventory(source):
    book = load_workbook(source, keep_links=False)
    try:
        populated = {
            f'{sheet.title}!{cell.coordinate}': (cell.data_type, _json_value(cell.value))
            for sheet in book for row in sheet.iter_rows() for cell in row if cell.value is not None
        }
        layout = {'sheets': book.sheetnames,
                  'sheet_states': {sheet.title: sheet.sheet_state for sheet in book},
                  'merged_ranges': {sheet.title: sorted(map(str, sheet.merged_cells.ranges)) for sheet in book}}
        return populated, layout
    finally:
        book.close()


def replay(source, probes, addresses):
    with TemporaryDirectory(prefix='night_repair_calc_') as directory:
        work = Path(directory)
        (work / 'input').mkdir()
        (work / 'output').mkdir()
        names = [f'probe_{i:02d}.xlsx' for i in range(len(probes))]
        for filename, changes in zip(names, probes.values(), strict=True):
            patch(source, work / 'input' / filename, changes)
        _recalculate(work, names, timeout=120)
        results = {}
        for label, filename in zip(probes, names, strict=True):
            book = load_workbook(work / 'output' / filename, data_only=True, read_only=True)
            try:
                # Traverse read-only sheets once, avoiding repeated XML parsing per cell.
                cache = {sheet.title: {cell.coordinate: cell.value for row in sheet.iter_rows()
                                       for cell in row if cell.value is not None} for sheet in book}
                results[label] = {key: _json_value(cache.get(sheet, {}).get(cell))
                                  for key in addresses for sheet, cell in [key.split('!')]}
            finally:
                book.close()
        return results


def equal(observed, expected):
    if type(observed) in (int, float, bool) and type(expected) in (int, float, bool):
        return isclose(observed, expected, rel_tol=1e-10, abs_tol=1e-9)
    return type(observed) is type(expected) and observed == expected


def summarize(checks, **extra):
    groups = {}
    for check in checks:
        counter = groups.setdefault(check['group'], dict(passed=0, total=0))
        counter['total'] += 1
        counter['passed'] += int(check['pass'])
    return {'pass': bool(checks) and all(check['pass'] for check in checks), 'groups': groups,
            'checks': checks, **extra}


def score_file(source, oracle, *, cached=None):
    if not source.is_file() or source.is_symlink():
        return summarize([{'object': source.name, 'group': 'integrity', 'pass': False,
                           'reason': 'native XLSX missing'}], status='no_workbook')
    try:
        inventory, layout = native_inventory(source)
    except WORKBOOK_ERRORS as exc:
        return summarize([{'object': source.name, 'group': 'integrity', 'pass': False,
                           'reason': str(exc)}], status='invalid_workbook')
    checks = [{'object': '工作表、可见状态及合并区域', 'group': 'preservation',
               'pass': layout == oracle['layout']}]
    for key, baseline in oracle['literals'].items():
        cell = inventory.get(key)
        checks.append({'object': key, 'group': 'preservation', 'pass': cell is not None and list(cell) == baseline,
                       'observed': cell, 'expected': baseline, 'kind': 'source_or_label'})
    roles = {**dict.fromkeys(oracle['formula_addresses'], 'preservation'),
             **dict.fromkeys(oracle['downstream'], 'downstream'),
             **dict.fromkeys(oracle['roots'], 'root_causes')}
    try:
        actual = replay(source, oracle['probes'], oracle['formula_addresses']) if cached is None else cached
    except (RuntimeError, TimeoutExpired, OSError) as exc:
        return summarize(checks + [{'object': 'Calc', 'group': 'integrity', 'pass': False,
                                   'reason': str(exc)}], status='recalculation_failed')
    except WORKBOOK_ERRORS as exc:
        return summarize(checks + [{'object': 'Calc', 'group': 'integrity', 'pass': False,
                                   'reason': str(exc)}], status='invalid_workbook')
    for key, group in roles.items():
        probes = {name: {'expected': expected[key], 'observed': actual[name][key],
                         'pass': equal(actual[name][key], expected[key])}
                  for name, expected in oracle['expected'].items()}
        needs_formula = group != 'root_causes'
        live = inventory.get(key, (None, None))[0] == 'f'
        checks.append({'object': key, 'group': group, 'kind': 'calculated_result',
                       'pass': all(probe['pass'] for probe in probes.values()) and (live or not needs_formula),
                       'observed_formula': inventory.get(key, (None, None))[1], 'live_formula': live,
                       'policy': oracle['roots'].get(key, {}).get('rule', oracle['downstream'].get(key)),
                       'probes': probes})
    wrong = [row['object'] for row in checks if row['group'] == 'root_causes' and not row['pass']]
    return summarize(checks, status='checked', root_causes_remaining=wrong)


def score_submission(root: Path, submission: Path) -> dict:
    root, submission = Path(root), Path(submission)
    oracle = read(root / 'private' / 'oracle.json')
    return score_file(submission / oracle['file'], oracle)


def hotel_ledger(path, rng):
    from multifile_reconstruction.reasoning_graph_mvp.logic_first import hotel_workflow_bench as writer
    from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_workflow_cases import (
        ROWS, SCENARIOS, case_inputs, compute,
    )

    writer.workbook(path, 3, 3, 'linked')
    seed_inputs = {'Ledger!E3': rng.randint(6, 12)}
    patch(path, path, seed_inputs)
    probes = {'original': {}, 'credited_stay': {'Ledger!G2': 1100, 'Ledger!H2': 450},
              'room_outages': {'Ledger!E3': 17, 'Ledger!C3': 68},
              'lifecycle_and_invalid_input': {'Ledger!I2': 0, 'Ledger!E4': 130},
              'offset_refund_and_queue': {'Refunds!D3': -100, 'Refunds!A3': 2, 'Refunds!E3': 1,
                                         'Applications!D3': 1, 'Policy!B5': 3}}
    roots = {
        'Review!F2': {'rule': '确认净额同时扣除税费与抵扣。确认收入受记账、有效期间、金额有效与首条记录条件约束。',
                      'wrong': '=IF(AND(A2=1,B2=1,E2=1,Ledger!I2=1),Ledger!F2-Ledger!H2,0)',
                      'witness': ['Review!H2', 'Review!W2']},
        'Review!C3': {'rule': '可售间夜是库存扣除停用间夜，下限为零。',
                      'wrong': '=MAX(0,Ledger!D3+Ledger!E3)', 'witness': ['Review!G3']},
    }
    downstream = {'Review!G3': '入住率', 'Review!H2': '已售间夜平均房价',
                  'Review!W2': '计入有效退款后的净额', 'Review!X2': '修订房价',
                  'Review!P3': '名额保留', 'Review!AD2': '更正后审批状态',
                  'Review!AD3': '更正后审批状态'}
    outputs = set(roots) | set(downstream)
    expected = {}
    for name, changes in probes.items():
        source = case_inputs(SCENARIOS['current'], 3, 'linked')
        for address, value in (seed_inputs | changes).items():
            sheet, reference = address.split('!')
            column = ord(reference[0]) - ord('B' if sheet == 'Policy' else 'A')
            row = int(reference[1:]) - 2
            source[sheet][row][column] = value
        result = compute(source, 'linked')
        expected[name] = {f'Review!{get_column_letter(col)}{row}': float(value)
                          for row, values in zip(ROWS, result, strict=True)
                          for col, value in enumerate(values, 1)
                          if f'Review!{get_column_letter(col)}{row}' in outputs}

    case_policy = (
        'Ledger 按酒店和月份登记已售间夜、库存、停用间夜、含税房费、税费和抵扣。'
        '本期有效且已记账的同酒店同月首条记录才确认收入。金额须非负且税费和抵扣合计不能超过房费。'
        '确认净额扣除税费和抵扣。可售间夜为库存扣除停用间夜，最低为零。'
        '入住率使用可售而非物理间夜。房价以净额除以已售间夜。在不适用或除数无效时维持零值规则。'
        '退款只按有效发布事件计入，保留既有的先入账规则、历史签发、资格和等优先级按行序处理的规定。'
        'Refunds 与 Applications 都是正式来源。保持核对及计算链在报告数据变化时自动更新。'
    )
    return Repair('酒店月末账簿复核', '已登记酒店三阶段审批工作簿及独立 Python 规则解释器',
                  case_policy, roots, downstream, probes, expected, {'Review!D4': '=1'})


def hr_cost(path, rng):
    from multifile_reconstruction.hr_mature_system.workspace import build_workbook

    build_workbook(path)
    book = load_workbook(path)
    january_departure = date(2026, 1, rng.randint(15, 24))
    book['Departures'].append(['D002', 'E002', 'Finance', date(2025, 12, 28),
                              january_departure, 'Approved', '已批准的调整', january_departure])
    book['Employees']['I3'] = 'Departed'
    book['StartHere']['B4'] = 'Reconcile to the personnel, cost, hiring and departure ledgers.'
    totals = book.create_sheet('JanuaryTotals')
    totals.append(['Business subtotal', 'Live value'])
    totals.append(['Closing staff total', '=SUM(MonthlyDashboard!F2:F5)'])
    totals.append(['People cost total', '=SUM(MonthlyDashboard!H2:H5)'])
    totals.column_dimensions['A'].width = 30
    totals.column_dimensions['B'].width = 18
    book.save(path)
    probes = {
        'original': {},
        'revised_benefits_and_training': {'MonthlyCosts!D2': 3150.29, 'MonthlyCosts!F2': 780},
        'approved_departure_pending': {'Departures!F3': 'Draft'},
        'same_month_other_department': {'Departures!C3': 'People', 'HiringRequests!H2': 'Pending'},
        'cost_credit_and_request': {'MonthlyCosts!G3': -75, 'HiringRequests!H4': 'Pending'},
    }
    roots = {
        'MonthlyCosts!H2': {'rule': '工资、福利、招聘、培训和其他项目各计一次。',
                            'wrong': '=SUM(C2:G2)+D2', 'witness': ['MonthlyDashboard!H2', 'JanuaryTotals!B3']},
        'MonthlyDashboard!F3': {
            'rule': '月末人数是月初人数加本月新入职，再扣除本月同部门已批准离职。',
            'wrong': '=C3+D3', 'witness': ['JanuaryTotals!B2']},
    }
    downstream = {'MonthlyDashboard!H2': 'People 部门总成本',
                  'JanuaryTotals!B2': '1 月月末人数合计', 'JanuaryTotals!B3': '1 月人员成本合计'}
    expected = {}
    try:
        for name, changes in probes.items():
            original = {key: point(book, key).value for key in changes}
            for key, value in changes.items():
                point(book, key).value = value
            end_counts = {}
            for department in ('People', 'Finance', 'Operations', 'Technology'):
                filled = sum(row[2] == department and calendar_day(row[4]) < date(2026, 2, 1)
                             for row in book['Employees'].iter_rows(min_row=2, values_only=True))
                left = sum(row[2] == department and row[5] == 'Approved' and
                           calendar_day(row[4]) < date(2026, 2, 1)
                           for row in book['Departures'].iter_rows(min_row=2, values_only=True))
                end_counts[department] = filled - left
            costs = [sum(book['MonthlyCosts'].cell(row, col).value for col in range(3, 8)) for row in range(2, 6)]
            expected[name] = {'MonthlyCosts!H2': costs[0], 'MonthlyDashboard!F3': end_counts['Finance'],
                              'MonthlyDashboard!H2': costs[0], 'JanuaryTotals!B2': sum(end_counts.values()),
                              'JanuaryTotals!B3': sum(costs)}
            for key, value in original.items():
                point(book, key).value = value
    finally:
        book.close()
    case_policy = (
        'MonthlyCosts 的人员成本由工资、福利、招聘、培训和其他费用构成，每项只计一次。'
        'MonthlyDashboard 按月与部门汇总，月末人数等于月初人数加本月入职人数减本月已批准离职人数。'
        '离职以正式批准的档案为准，草稿仍不扣减人数。正式离职按档案中的离职部门和离职日期入账。'
        'MonthlyDashboard 的费用从同月同部门的成本台账汇总。JanuaryTotals 为现场重算的本月合计。'
        '待处理申请只包括 Pending 状态。历史发布表 PublishedSnapshots 应保持原样。'
    )
    return Repair('人力运营月结核对', 'HR 成熟系统生成器与其 2026 年部门、费用、离职数据，另加独立 1 月合计',
                  case_policy, roots, downstream, probes, expected,
                  {'MonthlyDashboard!I2': '=COUNTIFS(HiringRequests!$B:$B,B2,HiringRequests!$H:$H,"Draft")'})


def clinic_schedule(path, rng):
    from multifile_reconstruction.reasoning_graph_mvp.logic_first.medical_evolution import (
        INPUTS, decision, workbook,
    )

    workbook(path, 3)
    settings = {'Request!B3': 2, 'Request!B4': 1, 'Request!B5': 'B', 'Request!B6': 'MOVE',
                'Request!B7': 'AP-01', 'Request!A8': 'Booked slot minutes',
                'Request!B8': rng.choice((20, 25, 30)), 'Request!A13': 'Minutes to dispatch',
                'Request!B13': '=B8*B11', 'Request!A14': 'Current bookings for selected day',
                'Request!B14': '=COUNTIF(Active!C2:C4,B3)', 'Rooms!B3': 0}
    patch(path, path, settings)
    book = load_workbook(path)
    formula = book['Request']['B11'].value
    room_clause = 'COUNTIFS(Rooms!A2:A3,B5,Rooms!B2:B3,1)=1,'
    if formula.count(room_clause) != 2:
        book.close()
        raise ValueError('Expected room enablement in both original booking branches')
    roots = {
        'Request!B11': {'rule': '改约和新约都要求目标诊室开放，即使同一预约原来已开放也不能绕过。',
                        'wrong': formula.replace(room_clause, '', 1), 'witness': ['Request!B13']}
    }
    downstream = {'Request!B13': '可派发的预约分钟数'}
    probes = {
        'original': {},
        'destination_reopened': {'Rooms!B3': 1, 'Request!B8': 40},
        'off_duty_with_open_room': {'Rooms!B3': 1, 'Request!B4': 2},
        'room_booked_by_another_doctor': {'Rooms!B3': 1, 'Active!B3': 2, 'Active!C3': 2,
                                         'Active!D3': 1, 'Active!E3': 'B'},
        'appointment_owned_by_another_doctor': {'Rooms!B3': 1, 'Request!B7': 'EXIST-02'},
        'ordinary_new_request': {'Rooms!B3': 1, 'Request!B6': 'NEW', 'Request!B7': 'NONE'},
    }
    expected = {}
    try:
        for name, changes in probes.items():
            original = {key: point(book, key).value for key in changes}
            for key, value in changes.items():
                point(book, key).value = value
            request = {key: book['Request'][cell].value for key, cell in INPUTS.items()}
            shifts = [row[:3] for row in book['Shifts'].iter_rows(min_row=2, values_only=True) if row[3]]
            active = list(book['Active'].iter_rows(min_row=2, values_only=True))
            rooms = {row[0]: bool(row[1]) for row in book['Rooms'].iter_rows(min_row=2, values_only=True)}
            accepted = decision(request, shifts, active, rooms, allow_move=True)['B11']
            expected[name] = {'Request!B11': accepted, 'Request!B13': accepted * book['Request']['B8'].value}
            for key, value in original.items():
                point(book, key).value = value
    finally:
        book.close()
    case_policy = (
        'Shifts 的有效出诊医师需匹配医生、日期及时段，且 On duty 为 1。Rooms 标明哪些诊室开放。'
        '只有医生出诊、目标诊室开放、且没有其他预约在同日同时段占用同一医生或诊室时，'
        '才可接受新约或改约。改约还要求预约号仍属于该医生。核查改约时可排除该预约自身，'
        '其他冲突仍照常核对。禁止把改约也当成新增预约。没有获批时不派发预约分钟数，'
        '获批则派发一个时段的分钟数。所选日期的现行预约数只根据 Active 计算。'
        'Active 是现行档案，History 记录历次已确认历史。'
    )
    return Repair('门诊预约派位核对', '门诊业务生成器、公开排班示例与独立的预约决策解释器',
                  case_policy, roots, downstream, probes, expected, {'Request!B14': '=COUNTIF(History!C2:C2,B3)'})


def inventory_exposure(path, rng):
    from office_factor_eval import Case
    from office_difficulty_eval import independently_evaluate
    from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_workflow_bench import style_header

    case = Case.load('inventory')
    sheets = {
        'SKU': ('skus', ['SKU', 'Category', 'Unit inventory cost', 'Unit contribution margin']),
        'OnHand': ('closing_lots', ['Lot ID', 'Warehouse', 'SKU', 'Closing quantity', 'Age days']),
        'Shortfall': ('stockout_events', ['Event ID', 'Warehouse', 'SKU', 'Unfulfilled units']),
    }
    book = Workbook()
    book.active.title = 'Report'
    for title, (origin, headers) in sheets.items():
        sheet = book.create_sheet(title)
        sheet.append(headers)
        for row in case.new_data[origin]:
            sheet.append(list(row.values()))
    policy = book.create_sheet('Policy')
    policy.append(['Parameter', 'Value'])
    policy.append(['Aged stock floor, days', rng.randint(40, 50)])
    sku_range = f'SKU!$A$2:$D${book["SKU"].max_row}'
    for row in range(2, book['OnHand'].max_row + 1):
        book['OnHand'][f'F{row}'] = f'=D{row}*VLOOKUP(C{row},{sku_range},3,FALSE)'
        book['OnHand'][f'G{row}'] = f'=IF(E{row}>=Policy!$B$2,D{row},0)'
    book['OnHand']['F1'] = 'Closing lot cost'
    book['OnHand']['G1'] = 'Aged quantity'
    for row in range(2, book['Shortfall'].max_row + 1):
        book['Shortfall'][f'E{row}'] = f'=D{row}*VLOOKUP(C{row},{sku_range},4,FALSE)'
    book['Shortfall']['E1'] = 'Unrealized contribution'
    exposure = book.create_sheet('Exposure')
    exposure.append(['Warehouse', 'Region', 'Closing lot cost', 'Unrealized contribution',
                     'Exposure total', 'Aged quantity'])
    for row, warehouse in enumerate(case.new_data['warehouses'], start=2):
        exposure.append([
            warehouse['warehouse_id'], warehouse['operating_region'],
            f'=SUMIF(OnHand!B:B,A{row},OnHand!F:F)', f'=SUMIF(Shortfall!B:B,A{row},Shortfall!E:E)',
            f'=SUM(C{row}:D{row})', f'=SUMIF(OnHand!B:B,A{row},OnHand!G:G)',
        ])
    report = book['Report']
    report.append(['Business metric', 'Live value'])
    report.append(['Sum of warehouse exposure', f'=SUM(Exposure!E2:E{exposure.max_row})'])
    report.append(['Aged stock units', f'=SUM(Exposure!F2:F{exposure.max_row})'])
    for sheet in book:
        style_header(sheet)
    book.save(path)
    damaged_sku = book['OnHand']['C2'].value
    sku_row = next(cell.row for cell in book['SKU']['A'] if cell.value == damaged_sku)
    target_wh = book['OnHand']['B2'].value
    wh_row = next(cell.row for cell in exposure['A'] if cell.value == target_wh)
    outputs = {'OnHand!F2': '批次期末成本',
               f'Exposure!E{wh_row}': '所属仓库风险敞口', 'Report!B2': '全部仓库风险敞口'}
    roots = {'OnHand!F2': {'rule': '期末在库按单位库存成本计价，单位贡献毛利只用于缺货。',
                           'wrong': f'=D2*VLOOKUP(C2,{sku_range},4,FALSE)',
                           'witness': [f'Exposure!E{wh_row}', 'Report!B2']}}
    downstream = {key: value for key, value in outputs.items() if key not in roots}
    probes = {
        'original': {},
        'lot_quantity_change': {'OnHand!D2': book['OnHand']['D2'].value + 54},
        'unit_cost_change': {f'SKU!C{sku_row}': book['SKU'][f'C{sku_row}'].value + 31},
        'margin_only_changes': {f'SKU!D{sku_row}': book['SKU'][f'D{sku_row}'].value + 25},
        'review_other_dates': {'Policy!B2': 18, 'OnHand!E3': 10, 'Shortfall!D2': 50},
    }
    expected = {}
    try:
        for name, changes in probes.items():
            old = {key: point(book, key).value for key in changes}
            for key, value in changes.items():
                point(book, key).value = value
            sources = dict(case.new_data)
            for sheet, (origin, headers) in sheets.items():
                keys = tuple(case.new_data[origin][0])
                sources[origin] = tuple(dict(zip(keys, row[:len(headers)], strict=True))
                                        for row in book[sheet].iter_rows(min_row=2, values_only=True))
            truth = independently_evaluate(case.graph, sources)['review_amount_with_region']
            amount = {row['lot_warehouse_ref']: float(row['review_amount']) for row in truth}
            costs = {row['sku_id']: row['unit_inventory_cost'] for row in sources['skus']}
            qty = sources['closing_lots'][0]['closing_quantity']
            expected[name] = {'OnHand!F2': qty * costs[damaged_sku],
                              f'Exposure!E{wh_row}': amount[target_wh], 'Report!B2': sum(amount.values())}
            for key, value in old.items():
                point(book, key).value = value
    finally:
        book.close()
    case_policy = (
        '库存台账 OnHand 的期末成本按批次数量乘 SKU 单位库存成本。Shortfall 的未实现贡献按缺货量乘单位贡献毛利。'
        '成本与贡献毛利分别取自主数据，不可互换。每个仓库的复核敞口为该仓库全部期末批次成本加缺货未实现贡献。'
        'Report 合计所有有记录的仓库。高龄库存是达到 Policy 时点阈值的期末数量，并不按金额计算。'
        '保留缺货及高龄库存的既有计算和仓库归属。'
    )
    return Repair('库存月末敞口复核', '已冻结的仓库和 SKU 独立案例，重用项目图执行器生成敞口真值',
                  case_policy, roots, downstream, probes, expected,
                  {'Exposure!D2': '=SUMIF(Shortfall!B:B,A2,Shortfall!D:D)'})


BUILDERS = {'hotel_ledger': hotel_ledger, 'hr_cost': hr_cost, 'clinic_schedule': clinic_schedule,
            'inventory_exposure': inventory_exposure}


def build_case(case_id: str, root: Path, seed: int) -> dict:
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise ValueError('Repair case directory must be empty')
    if seed not in CASES[case_id]:
        raise ValueError('Seed absent from the fixed repair pool')
    private = root / 'private'
    controls = private / 'controls'
    controls.mkdir(parents=True)
    reference = private / 'reference' / '修复工作簿.xlsx'
    reference.parent.mkdir()
    spec = BUILDERS[case_id](reference, Random(seed))
    inventory, layout = native_inventory(reference)
    addresses = [key for key, value in inventory.items() if value[0] == 'f']
    needed = spec.roots.keys() | spec.downstream.keys()
    if not needed <= set(addresses):
        raise ValueError('Every root or downstream witness must exist as an original formula')
    expected = replay(reference, spec.probes, addresses)
    for scenario, readings in expected.items():
        if any(value is None or isinstance(value, str) and value.startswith('#') for value in readings.values()):
            raise ValueError(f'Correct pre-fault workbook contains an evaluation error in {scenario}')
        independent = spec.expected[scenario]
        if not needed <= independent.keys() or any(
                not equal(readings[key], value) for key, value in independent.items()):
            raise ValueError(f'Spreadsheet and independent business calculation disagree in {scenario}')
    for key in spec.roots:
        if all(equal(probe[key], expected['original'][key])
               for scenario, probe in expected.items() if scenario != 'original'):
            raise ValueError(f'No hidden-input probe changes the expected result for {key}')
    oracle = {
        'file': reference.name, 'case': case_id, 'seed': seed, 'engine': METHOD, 'layout': layout,
        'literals': {key: list(value) for key, value in inventory.items() if value[0] != 'f'},
        'roots': spec.roots, 'downstream': spec.downstream, 'formula_addresses': addresses,
        'probes': spec.probes, 'expected': expected, 'independent_gt': spec.expected,
    }
    write(private / 'oracle.json', oracle)
    controls_in = {
        'damaged': {key: fault['wrong'] for key, fault in spec.roots.items()},
        'overchange': spec.overchange,
        'hardcoded': {key: expected['original'][key] for key in spec.roots},
        'equivalent': {key: '=SUM(' + inventory[key][1][1:] + ')' for key in spec.roots},
    }
    reports = {'reference': score_file(reference, oracle, cached=expected)}
    for label, changes in controls_in.items():
        target = controls / f'{label}.xlsx'
        patch(reference, target, changes)
        reports[label] = score_file(target, oracle)
    if any(report.get('status') != 'checked' for report in reports.values()):
        raise ValueError('A control could not be evaluated by the frozen Calc engine')
    if not reports['reference']['pass'] or not reports['equivalent']['pass']:
        raise ValueError('A correct control did not pass')
    if set(reports['damaged']['root_causes_remaining']) != set(spec.roots):
        raise ValueError('Faulty workbook must expose every inserted root')
    damaged_outputs = reports['damaged']['groups']['downstream']
    if damaged_outputs['passed'] == damaged_outputs['total']:
        raise ValueError('The faulty workbook must expose a downstream business error')
    overchange = reports['overchange']
    if overchange['pass'] or overchange['root_causes_remaining'] or not any(
            row['group'] == 'preservation' and not row['pass'] for row in overchange['checks']):
        raise ValueError('The over-change control must pass repair checks but fail preservation')
    hardcoded = reports['hardcoded']
    if hardcoded['pass'] or set(hardcoded['root_causes_remaining']) != set(spec.roots) or any(
            not row['probes']['original']['pass'] for row in hardcoded['checks'] if row['group'] == 'root_causes'):
        raise ValueError('Hidden data must detect constants that match every current root value')
    root_witnesses = {}
    for index, (address, fault) in enumerate(spec.roots.items(), start=1):
        target = controls / f'isolated_root_{index}.xlsx'
        patch(reference, target, {address: fault['wrong']})
        actual = replay(target, {'original': {}}, fault['witness'])['original']
        changed = {key: {'correct': expected['original'][key], 'damaged': actual[key]}
                   for key in fault['witness'] if not equal(actual[key], expected['original'][key])}
        if not changed:
            raise ValueError(f'Isolated inserted root {address} has no current downstream consequence')
        root_witnesses[address] = changed

    instructions = (f'# {spec.title}\n\n请审阅并修复 `{reference.name}` 中影响业务结果的计算错误，'
                    '保留原有业务口径、原始数据、历史记录和尚且正确的计算。'
                    '修复后的结果应随源数据合理变化而自动重算。允许使用等价工作簿公式。'
                    '保持工作表名称、记录顺序及已有列。请保存修复后的同名工作簿。\n\n'
                    f'## 公开核对依据\n\n{spec.policy}\n')
    clue = '\n\n已登记的准确排查位置为 ' + '、'.join(f'`{key}`' for key in spec.roots) + '。\n'
    for mode, task in [('A', instructions + clue), ('B', instructions)]:
        public = root / mode / 'public'
        public.mkdir(parents=True, exist_ok=False)
        copy2(controls / 'damaged.xlsx', public / reference.name)
        (public / 'instruction.md').write_text(task, encoding='utf-8')
    write(private / 'controls.json', reports)
    proof = {
        'line': 'repair', 'case': case_id, 'seed': seed, 'independent_origin': spec.origin,
        'editable_files': [reference.name], 'reference_sha256': digest(reference),
        'oracle_sha256': digest(private / 'oracle.json'), 'same_assets': True,
        'only_instruction_difference': 'A 文末附一段包含精确单元格坐标的排查提示',
        'control_passes': {key: value['pass'] for key, value in reports.items()},
        'control_statuses': {key: value['status'] for key, value in reports.items()},
        'root_consequences': root_witnesses, 'hidden_inputs': list(spec.probes)[1:],
        'engine': check_output(['libreoffice', '--version'], text=True, timeout=10).strip(),
    }
    write(root / 'proof.json', proof)
    return proof
