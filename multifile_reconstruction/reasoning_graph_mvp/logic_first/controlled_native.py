"""Joint revision search, native-object binding and seven-dimensional acceptance."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from openpyxl import load_workbook

from .controlled_evidence import audit_columns, plan_columns
from .controlled_graph import Rule, measure
from .controlled_products import independent_history, product_record, select_products
from .controlled_render import render, workbook_bytes
from .hotel_graph import save_json
from .hotel_office import BUSINESS_FILES, build_layout, grade, native_controls, patch_reference
from .program_operators import OPERATORS, require
from .program_reference import reference
from .unified_program import revisions


def surfaces(graph, old, new, event, products, placement):
    slots, before, after, addresses, support = [], {}, {}, {}, {}
    policies = []
    labels = {k: v['label'] for k, v in graph['nodes'].items()}

    def add(key, file, role, label, prior, revised, **extra):
        slots.append(dict(node_id=key, file=file, role=role, label=label, **extra))
        before[key], after[key] = prior, revised

    for s, obj in graph['objects'].items():
        pk = obj['key']['id']
        policies.append(f"{obj['label']}按{obj['key']['label']}（{pk}）匹配。")
        for col in obj['fields']:
            k = col['id']
            where = placement[s, k]
            filename = BUSINESS_FILES.get(where, where)
            policies.append(f"{obj['label']}的 {k} 对应{col['label']}，见 {filename}。")
            entries = []
            for i, (x, y) in enumerate(zip(old[s], new[s], strict=True)):
                key = f'fact.{s}.{i}.{k}'
                addresses[key] = (where, s, x[pk], k)
                if where not in BUSINESS_FILES:
                    require(x[k] == y[k], 'Supplementary column is not read-only')
                    entries.append((x[pk], x[k]))
                else:
                    add(key, where, 'output' if x[k] != y[k] else 'evidence',
                        f"{obj['label']} · {x[pk]} · {col['label']}", x[k], y[k])
                if x[k] != y[k]:
                    require((s, i, k, where) == (event['source'], event['record_index'], event['field'], 'excel'),
                            'Unexpected amendment')
            if entries:
                support[where] = workbook_bytes(f"{obj['label']} · {col['label']}", entries)

    for rule in graph['productions']:
        step = OPERATORS[rule['op']].describe([labels[k] for k in rule['inputs']], rule['program_parameters'])
        policies.append(f"{step}结果记为{rule['label']}。")
    policies.append('本期图表仅统计入选对象，未入选者不计入合计，分组无入选时记为0。汇总保留至多四位小数，半数取偶。')
    for i, text in enumerate(policies, 1):
        add(f'policy.{i}', 'word', 'policy', f'口径 {i:02d}', text, text)
    for p in products:
        if p.kind == 'chart':
            for i, category in enumerate(p.before):
                add(f'{p.key}.{i}', 'ppt', 'output', f'{p.label} · {category}', p.before[category],
                    p.after[category], chart=p.label, category=category, series=p.label, product=p.key)
        else:
            prior, revised = ((', '.join(v) if p.kind == 'roster' else v) for v in (p.before, p.after))
            add(p.key, 'word', 'context' if p.key.startswith('archive.') else 'output', p.label,
                prior, revised, product=p.key)
    field = next(f['label'] for f in graph['objects'][event['source']]['fields'] if f['id'] == event['field'])
    task = (f"# {graph['title']}｜{graph['period']}\n\n"
            f"请将{labels[event['source']]}中 {event['record']} 的{field}从 {event['before']} 更正为 {event['after']}。"
            "依据现行口径同步更新所有受影响的本期内容。名单按编号的 Unicode 顺序排列，以英文逗号和空格分隔。"
            "图表需保持原生格式，表格、图表和内嵌数据保持一致。\n\n"
            "按原文件名交付 review.xlsx、policy.docx 和 briefing.pptx。保留仍然有效的记录、历史发布内容、公式和版式。"
            + ("附件 evidence_*.xlsx 为只读来源。" if support else "") + "\n")
    return slots, before, after, task, addresses, support


def read_columns(folder, observations, addresses, support):
    seen = {}
    readers = {name: load_workbook(folder / name, data_only=False).active for name in support}
    data = {}
    for name, sheet in readers.items():
        rows = list(sheet.values)[1:]
        data[name] = dict(rows)
        require(len(rows) == len(data[name]), 'Duplicate record in supplementary evidence')
    observed = {r['node_id']: r['value'] for r in observations}
    for key, address in addresses.items():
        where, source, identity, column = address
        seen[address] = data[where][identity] if where in support else observed[key]
    return seen


def measure_native(native, groups):
    """Count a table, chart cache and chart workbook as one product, not three."""
    oracle = native['oracle']
    changes = {v['evidence_id'] for v in oracle['evidence_checks'] if v['group'] == 'required'}
    seen, changed, charts = set(), set(), defaultdict(lambda: defaultdict(set))
    for binding in oracle['bindings']:
        if 'product' not in binding:
            continue
        key = binding['product']
        seen.add(key)
        if binding['evidence_id'] not in changes:
            continue
        changed.add(key)
        if binding.get('chart'):
            loc = binding['location']
            charts[key][loc['kind']].add((loc['slide'], loc['shape']))
    require(seen == set().union(*groups.values()), 'Missing or unexpected product binding')
    require(changed == set(groups['required']), 'Native changes differ from counterfactual products')
    for kinds in charts.values():
        require(set(kinds) == {'table', 'chart_cache', 'chart_workbook'}
                and all(len(shapes) == 1 for shapes in kinds.values())
                and kinds['chart_cache'] == kinds['chart_workbook'], 'Incomplete current chart group')
    unique = set().union(*(k['chart_cache'] for k in charts.values()))
    require(len(unique) == len(charts), 'Duplicate chart group')
    return len(unique)


def interference_controls(root, oracle, groups):
    """Mutate only a protected product or an evidence book on a valid reference."""
    reference_dir = root / 'private' / 'reference'
    results = {}
    for group in ('related', 'unrelated', 'support'):
        with TemporaryDirectory(dir=root) as tmp:
            probe = Path(tmp)
            if group == 'support':
                if not oracle.get('support_sha256'):
                    continue
                shutil.copytree(reference_dir, probe, dirs_exist_ok=True)
                name = next(iter(oracle['support_sha256']))
                (probe / name).unlink()
                expected = name + ':frozen_file'
            else:
                if not groups[group]:
                    continue
                key = groups[group][0]
                row, = (b for b in oracle['bindings'] if b['node_id'] == key)
                value = next(r['after'] for r in oracle['evidence_checks'] if r['node_id'] == key)
                wrong = value + 1 if row['value_type'] == 'number' else '误改'
                patch_reference(reference_dir, probe, [row], {key: value}, {key: wrong}, files=BUSINESS_FILES)
                for name in oracle.get('support_sha256', {}):
                    shutil.copy2(reference_dir / name, probe / name)
                expected = row['evidence_id']
            report = grade(probe, oracle)
            errors = [r['object'] for r in report['checks'] if not r['pass']]
            require(not report['pass'] and expected in errors, f'Undetected {group} error')
            results['wrong_' + group] = {'pass': report['pass'], 'failed_objects': errors, 'groups': report['groups']}
    return results


def select_revision(graph, profile, seed, worlds):
    obj = graph['objects'][graph['decision_object']]
    numbers = sum(f['kind'] == 'number' for f in obj['fields'])
    require(profile.chart_groups <= (numbers + 1) * (len(obj['fields']) - numbers + 1),
            'Not enough distinct chart dimensions and measures in the decision object')
    require(profile.minimum_files <= 1 + sum(len(t['fields']) for t in graph['objects'].values()),
            'Not enough input columns for the required file count')
    require(profile.related <= len(graph['targets']) - 1 + 5, 'Not enough distinct summary predicates')
    history = independent_history(graph, profile.unrelated, seed)
    candidates, layouts = 0, 0
    try:
        for old, new, event, stats in revisions(graph, seed, worlds=worlds):
            candidates += 1
            selected = select_products(graph, old, new, event, profile, history)
            if selected is None:
                continue
            layouts += 1
            plan = plan_columns(graph, new, event, profile.minimum_files, seed)
            if plan is not None:
                return (old, new, event, dict(stats, revision_candidates=candidates, layouts_tried=layouts),
                        *selected, history, *plan)
    except ValueError as exc:
        raise ValueError(f'No joint match after {candidates} corrections and {layouts} layout attempts: {exc}') from exc
    raise ValueError('No suitable revision')


def build_profile_case(root, graph, profile, seed, diagnostics, worlds):
    old, new, event, stats, products, groups, history, placement, certificates = select_revision(
        graph, profile, seed, worlds)
    for state in (old, new):
        require(state == reference(graph, {s: state[s] for s in graph['objects']}), 'SQLite cross-check failed')
    slots, before, after, task, addresses, support = surfaces(graph, old, new, event, products, placement)
    native = build_layout(root, slots, before, after, task, title=graph['title'] + '｜' + graph['period'],
                          renderer=render, support=support)
    private = root / 'private'
    proofs = []
    for folder, version in ((root / 'public', 'before'), (private / 'reference', 'after')):
        columns = read_columns(folder, native[version + '_observations'], addresses, support)
        proofs.append(audit_columns(graph, columns, placement, new, event))
    require(proofs[0] == proofs[1] and proofs[0]['minimum_depth'] == profile.depth,
            'Native evidence changed the required depth or file footprint')
    # Recompute actual core metrics from compiled edges, independent of the requested configuration.
    rules = {r['output']: Rule(r['output'], r['label'], 'compiled', r['op'], tuple(r['inputs']),
                               r['program_parameters']) for r in graph['productions']}
    metrics, _ = measure(rules, set(graph['objects']), diagnostics['main_chain'])
    require(asdict(metrics) == diagnostics['metrics'], 'Compiler changed graph structure')
    observed = dict(depth=metrics.depth, nodes=metrics.nodes, max_out=metrics.max_out,
                    related=len(groups['related']), unrelated=len(groups['unrelated']),
                    chart_groups=measure_native(native, groups), minimum_files=proofs[0]['minimum_files'])
    profile.accept(observed)
    controls = native_controls(root, native['oracle'])
    require({'reference', 'unchanged_original', 'unchanged_word', 'wrong_corrected_value',
             'protected_formula_replaced', 'chart_cache_corrupted'} <= controls.keys(), 'Incomplete grading controls')
    probes = interference_controls(root, native['oracle'], groups)
    save_json(private / 'interference_controls.json', probes)
    save_json(private / 'graph.json', graph)
    source_states = {key: {'before': old[key], 'after': new[key]} for key in graph['objects']}
    save_json(private / 'truth.json', {'event': event, 'search': stats, 'sources': source_states,
                                       **product_record(products, groups, history)})
    save_json(private / 'source_cell_map.json', addresses)
    visibility = dict(proofs[0], column_witnesses=certificates)
    visibility['physical_files'] = [BUSINESS_FILES.get(name, name) for name in visibility['necessary_files']]
    save_json(private / 'visibility.json', visibility)
    save_json(private / 'acceptance.json', {'requested': asdict(profile), 'measured': observed})
    return dict(passed=True, level=graph['level'], event=event, search=stats, profile=asdict(profile),
                measured=observed, minimum_files=observed['minimum_files'], minimum_depth=observed['depth'],
                sqlite_nodes_checked=2 * metrics.nodes, required_native_objects=len(native['required_native_objects']),
                reference_grade=native['reference_grade']['groups'],
                controls={k: v['pass'] for k, v in {**controls, **probes}.items()})
