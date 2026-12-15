"""Choose counterfactual products by reachability and actual semantic change."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import random

from .program_graph import evaluate
from .program_operators import require
from .program_reference import reference
from .unified_program import sample


@dataclass(frozen=True)
class Product:
    key: str
    label: str
    parents: tuple[str, ...]
    before: object
    after: object
    kind: str = 'summary'


def classify(graph, source, products):
    """Compute descendants on the augmented graph, including independent snapshots."""
    reachable = {source}
    for rule in graph['productions']:  # compiler returns topological order
        if reachable.intersection(rule['inputs']):
            reachable.add(rule['output'])
    groups = {'required': [], 'related': [], 'unrelated': []}
    for p in products:
        if reachable.intersection(p.parents):
            group = 'related' if p.before == p.after else 'required'
        else:
            require(p.before == p.after, 'Unreachable product changed')
            group = 'unrelated'
        groups[group].append(p.key)
    return groups


def chart_candidates(graph, old, new):
    """One group per distinct dimension/measure pair, with a stable category domain."""
    source = graph['decision_object']
    obj = graph['objects'][source]
    roster = graph['targets'][0]
    pk = obj['key']['id']
    groups = [obj['key'], *(f for f in obj['fields'] if f['kind'] != 'number')]
    metrics = [None, *(f for f in obj['fields'] if f['kind'] == 'number')]
    seen = set()
    for metric in metrics:
        for field in groups:
            dimension = field['id']
            categories = sorted({row[dimension] for row in old[source]})
            if len(categories) < 2 or len(categories) > 14:
                continue
            def values(state):
                data = dict.fromkeys(categories, 0)
                for row in state[source]:
                    if row[pk] in state[roster]:
                        data[row[dimension]] += row[metric['id']] if metric else 1
                return data
            before, after = values(old), values(new)
            signature = tuple(before.items()), tuple(after.items())
            if before == after or signature in seen:
                continue
            seen.add(signature)
            name = (metric['label'] + '合计' if metric else '入选数')
            if dimension == pk and metric is None:
                name = '入选状态（1为入选）'
            yield Product(f"chart.{dimension}.{metric['id'] if metric else 'count'}",
                          f"按{field['label']}统计 · {name}", (roster, source), before, after, 'chart')


def independent_history(graph, count, seed):
    """Recompute the same roster indicator from disjoint, independently drawn source tables."""
    rng = random.Random(seed ^ 0xA61)
    snapshots = []
    roster = graph['targets'][0]
    for _ in range(max(20, count * 10) if count else 0):
        data = sample(graph, rng)
        try:
            state = evaluate(graph, data)
        except (ZeroDivisionError, ValueError):
            continue
        require(state == reference(graph, data), 'Independent history SQL mismatch')
        names = sorted(state[roster])
        if not names or any(r['names'] == names for r in snapshots):
            continue
        snapshots.append(dict(source=f'archive.{len(snapshots)+1}', observations=data, names=names))
        if len(snapshots) == count:
            break
    require(len(snapshots) == count, 'Insufficient distinct historical rosters')
    return snapshots


def select_products(graph, old, new, event, profile, history):
    roster, *reports = graph['targets']
    title = graph['nodes'][roster]['label']
    products = [Product('current.roster', title, (roster,), sorted(old[roster]), sorted(new[roster]), 'roster')]
    for key in reports:
        products.append(Product('current.' + key, graph['nodes'][key]['label'], (key,),
                                round(old[key], 4), round(new[key], 4)))
    # Count all unchanged current reports before adding any optional conclusion.
    # Each conclusion is independently falsifiable on a different roster.
    checks = [
        ('work', '是否仍有入选对象', lambda n: '是' if n else '否'),
        ('batches', '复核批数（每批最多4项）', lambda n: (n + 3) // 4),
        ('joint', '是否需联合复核（入选至少6项）', lambda n: '是' if n >= 6 else '否'),
        ('single', '是否适用单项简审（仅1项入选）', lambda n: '是' if n == 1 else '否'),
        ('shifts', '值班组数（每组最多3项）', lambda n: (n + 2) // 3),
    ]
    remaining = profile.related - len(classify(graph, event['source'], products)['related'])
    for key, label, decide in checks:
        if remaining <= 0:
            break
        before, after = (decide(len(state[roster])) for state in (old, new))
        if before == after:
            products.append(Product('current.' + key, label, (roster,), before, after))
            remaining -= 1
    if remaining:
        return None
    for i, row in enumerate(history, 1):
        key = row['source']
        products.append(Product(key + '.roster', f'前{i}期 · {title}', (key,), row['names'], row['names'], 'roster'))
    charts = list(chart_candidates(graph, old, new))
    if len(charts) < profile.chart_groups:
        return None
    products.extend(charts[:profile.chart_groups])
    groups = classify(graph, event['source'], products)
    if (len(groups['related']), len(groups['unrelated'])) != (profile.related, profile.unrelated):
        return None
    require(len(set(p.key for p in products)) == len(products), 'Duplicate output product')
    return products, groups


def product_record(products, groups, history):
    return {'products': [asdict(p) for p in products], 'groups': groups, 'history': history}
