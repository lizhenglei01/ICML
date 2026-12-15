"""Seven-parameter task targets and replayable local warehouse rule families."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import random

from .controlled_graph import GraphConfig
from .program_operators import require


@dataclass(frozen=True)
class TaskProfile:
    depth: int
    nodes: int
    max_out: int
    related: int
    unrelated: int
    chart_groups: int
    minimum_files: int

    def __post_init__(self):
        require(all(type(v) is int and v >= 0 for v in asdict(self).values()), 'Expected nonnegative integers')
        require(1 <= self.depth <= self.nodes <= 36 and self.max_out > 0, 'Invalid core graph targets')
        require(3 <= self.minimum_files <= 12, 'Native proof search supports 3 to 12 evidence files')
        require(self.chart_groups >= 1, 'At least one native chart is required')

    def config(self, *, max_in=None, branch_depth=None, **options):
        return GraphConfig(self.depth, self.nodes, self.nodes + 4 if max_in is None else max_in,
                           self.max_out, self.nodes - self.depth if branch_depth is None else branch_depth,
                           **options)

    def accept(self, observed):
        for name, target in asdict(self).items():
            actual = observed[name]
            require(type(actual) is int and actual >= 0, f'Invalid observation for {name}')
            ok = actual <= target if name == 'max_out' else actual == target
            require(ok, f'Profile mismatch for {name}: measured {actual}, requested {target}')


PROFILES = {
    'low': TaskProfile(4, 6, 2, 1, 1, 2, 3),
    'medium': TaskProfile(7, 12, 3, 2, 2, 5, 5),
    'high': TaskProfile(11, 22, 4, 3, 4, 8, 8),
}


def warehouse_level(profile):
    if profile.depth >= 9 or profile.nodes >= 16:
        return 4
    return 2 if profile.depth >= 6 or profile.nodes >= 10 else 1


def warehouse(profile, seed):
    """Author local alternatives, never bypassing ControlledSearch or the SQL verifier.

    Shortages, time/approval constraints and regional dispatch use different
    inventories. Equivalent alternatives can have different ancestry and depth.
    """
    rng = random.Random(seed)
    level = warehouse_level(profile)
    regional, multiple = level == 4, level >= 2
    wide = (regional and profile.max_out >= 4) or (level == 2 and profile.max_out >= 3)

    def number(key, label, low, high, unit='item'):
        return dict(id=key, label=label, kind='number', min=low, max=high, step=1,
                    unit={unit: 1} if unit else {})

    def source(key, label, pk, prefix, n, fields):
        return dict(id=key, label=label, rows=n, fields=fields,
                    key=dict(id=pk, label=prefix + '编号', examples=[f'{prefix}{i+1:02d}' for i in range(n)]))

    fields = [number('ordered', '订货量（件）', 42, 100), number('shipped', '已发量（件）', 14, 41),
              dict(id='channel', label='渠道', kind='category', values=['门店', '线上', '经销'])]
    objects = [source('orders', '订单台账', 'order_id', '订单', 12 if regional else 9, fields)]
    if multiple:
        fields.append(number('age', '待处理天数', 1, 14, 'day'))
        if regional:
            fields.append(dict(id='hub', label='所属仓', kind='reference', target='depots'))
            objects.append(source('depots', '仓库台账', 'hub_id', '仓', 6, [
                dict(id='region', label='配送区', kind='category', values=['华东', '华南', '华北']),
                number('stock', '库存（件）', 15, 120),
                *([] if wide else [number('reserve', '预留量（件）', 10, 45)]),
                number('staff', '在岗人数', 1, 8, 'person')]))
        else:
            fields.append(number('verified', '已审批（是为1）', 0, 1, None))
    raw = dict(title='仓配优先补发审核', period='2026-Q4', decision_object='orders', objects=objects)
    rules = []

    def add(key, label, op, *inputs, **params):
        rules.append(dict(id=key, label=label, op=op, inputs=list(inputs), params=params))

    def keep(key, label, parent, field, minimum):
        add(key, label, 'FILTER_NUM', parent, field=field, comparison='GE', threshold=minimum)

    def ids(key, label, parent, field='order_id'):
        add(key, label, 'PROJECT_SET', parent, field=field)

    add('gaps', '缺发明细', 'SUB', 'orders', left='ordered', right='shipped', **{'as': 'gap'})
    # The offline check uses a registered definition. It is not a second model proposal.
    backward = dict(target='shortfall', definition='订货量减已发量', nodes=[
        dict(id='shortfall', label='应发未发', op='SUB', inputs=['orders'],
             params={'left': 'ordered', 'right': 'shipped', 'as': 'gap'})])
    threshold = rng.choice((25, 30, 35)) if multiple else 30
    if not (regional and wide):
        keep('large', '达到缺发门槛的明细', 'gaps', 'gap', threshold)
    if not multiple:
        ids('roster', '优先补发名单', 'large')
    elif wide and not regional:
        # Three genuine downstream checks on the same shortlist. Delay, approval
        # and order volume represent distinct grounds for prioritizing dispatch.
        logic = rng.choice(('OR', 'AND'))
        criteria = [('late', '超期', 'age', 10 if logic == 'OR' else 3),
                    ('approved', '已审批', 'verified', 1),
                    ('bulk', '大额', 'ordered', 80 if logic == 'OR' else 55)]
        members = []
        for key, label, field, cutoff in criteria:
            keep(key, label + '缺发明细', 'large', field, cutoff)
            ids(key + '_ids', label + '达标订单', key)
            members.append(key + '_ids')
        add('roster', '优先补发名单', logic, *members)
        add('urgent', '超期或获批达标订单' if logic == 'OR' else '超期且获批达标订单', logic, *members[:2])
        add('roster', '优先补发名单', logic, 'urgent', members[2])
    elif wide:
        # A single grouping feeds four independent measures. Warehouse measures
        # are averaged over orders, so each order carries the status of its depot.
        add('zoned', '订单及所属仓明细', 'JOIN', 'gaps', 'depots', on=['hub', 'hub_id'],
            fields=['region', 'stock', 'staff'])
        add('regions', '配送区分组', 'GROUP_BY', 'zoned', by=['region'])
        add('volume', '分区缺发总量', 'GROUP_SUM', 'regions', value='gap', **{'as': 'demand'})
        add('ranking', '配送区优先次序', 'RANK', 'volume', score='demand', order='DESC')
        k = rng.choice((1, 2))
        add('priority', '优先配送区明细', 'TOP_K', 'ranking', k=k)
        if k == 1:
            add('priority', '优先配送区明细', 'ARGMAX', 'volume', score='demand')
        ids('zones', '优先配送区', 'priority', 'region')
        checks = [('age', '待处理时长', rng.randint(3, 5)), ('stock', '所属仓库存', rng.randint(24, 38)),
                  ('staff', '所属仓在岗人数', 2)]
        for field, label, cutoff in checks:
            value = 'avg_' + field
            add(value, '区内订单平均' + label, 'GROUP_AVG', 'regions', value=field, **{'as': value})
            keep(field + '_ok', label + '达标分区明细', value, value, cutoff)
            ids(field + '_zones', label + '达标区', field + '_ok', 'region')
        add('ready', '可调度分区', 'AND', 'age_zones', 'stock_zones', 'staff_zones')
        add('eligible_zones', '本期调度区', 'AND', 'zones', 'ready')
        add('eligible_zones', '本期调度区', 'AND', 'zones', 'age_zones', 'stock_zones', 'staff_zones')
        add('covered', '调度区订单明细', 'FILTER_IN', 'zoned', 'eligible_zones', field='region')
        ids('roster', '优先补发名单', 'covered')
    else:
        ids('short_ids', '缺发达标订单', 'large')
        delay = rng.randint(2, 5)
        keep('late', '超期明细', 'orders', 'age', delay)
        ids('late_ids', '超期订单', 'late')
        # Equivalent selection using an early row filter instead of a set intersection.
        keep('overdue_short', '超期且缺发达标明细', 'large', 'age', delay)
        ids('pending', '超期且缺发达标订单', 'overdue_short')
        add('pending', '超期且缺发达标订单', 'AND', 'late_ids', 'short_ids')
        if not regional:
            keep('approved', '获批明细', 'orders', 'verified', 1)
            ids('approved_ids', '获批订单', 'approved')
            extra = ['approved_ids']
        else:
            # Two typed implementations of the same reference lookup.
            for op, params in [('LOOKUP', {'field': 'region'}), ('JOIN', {'fields': ['region']})]:
                add('zoned', '各区缺发明细', op, 'gaps', 'depots', on=['hub', 'hub_id'], **params)
            add('regions', '配送区分组', 'GROUP_BY', 'zoned', by=['region'])
            add('volume', '分区缺发总量', 'GROUP_SUM', 'regions', value='gap', **{'as': 'demand'})
            add('ranking', '配送区优先次序', 'RANK', 'volume', score='demand', order='DESC')
            add('priority', '优先配送区明细', 'TOP_K', 'ranking', k=rng.choice((1, 2)))
            ids('zones', '优先配送区', 'priority', 'region')
            add('covered', '优先区全量明细', 'FILTER_IN', 'zoned', 'zones', field='region')
            ids('covered_ids', '优先区订单', 'covered')
            add('balance', '仓库可用量', 'SUB', 'depots', left='stock', right='reserve', **{'as': 'available'})
            checks = [('capacity', '库存充足的仓库', 'available', 10), ('on_duty', '值班达标的仓库', 'staff', 2)]
            for first, second in (checks, checks[::-1]):
                keep(first[0], first[1], 'balance', first[2], first[3])
                keep('ready', '可调度仓库明细', first[0], second[2], second[3])
            ids('ready_ids', '可调度仓库', 'ready', 'hub_id')
            add('dispatch', '可调度订单明细', 'FILTER_IN', 'orders', 'ready_ids', field='hub')
            ids('dispatch_ids', '可调度订单', 'dispatch')
            extra = ['dispatch_ids', 'covered_ids']
        for required in (['short_ids', 'late_ids'], ['pending']):
            add('roster', '优先补发名单', 'AND', *required, *extra)

    add('count', '优先补发订单数', 'COUNT', 'roster')
    if regional:
        add('zone_total', '调度区缺发总件数' if wide else '优先区全部缺发件数', 'TOTAL', 'covered', field='gap')
        other = 'zone_total'
    elif wide:
        add('selected', '本期补发明细', 'FILTER_IN', 'gaps', 'roster', field='order_id')
        add('gap_total', '本期补发订单缺发总件数', 'TOTAL', 'selected', field='gap')
        other = 'gap_total'
    else:
        add('selected', '补发明细', 'FILTER_IN', 'orders', 'roster', field='order_id')
        ids('channels', '本期补发渠道', 'selected', 'channel')
        if not multiple:
            ids('channels', '本期补发渠道', 'large', 'channel')
        add('channel_count', '补发渠道数', 'COUNT', 'channels')
        other = 'channel_count'
    inventory = dict(forward_target=dict(id='gaps', definition=backward['definition']),
                     roster='roster', reports=['count', other], rules=rules)
    return raw, inventory, backward, level
