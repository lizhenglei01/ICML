"""PPT profile contract, terminal failure, native scoring and public exposure."""
from dataclasses import asdict, replace
import json
import shutil

from openpyxl import load_workbook
from pptx import Presentation
import pytest

from . import controlled_office as office
from .controlled_graph import Rule, useful_slots
from .controlled_native import measure_native
from .controlled_products import Product, classify
from .controlled_profiles import PROFILES, TaskProfile, warehouse
from .hotel_agent import freeze_packages, prepare_workspace
from .hotel_office import grade
from .unified_program import compile_objects


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


@pytest.mark.parametrize('tier,expected', [
    ('low', (4, 6, 2, 1, 1, 2, 3)),
    ('medium', (7, 12, 3, 2, 2, 5, 5)),
    ('high', (11, 22, 4, 3, 4, 8, 8)),
])
def test_complete_profile_native_readback_and_scoring(tmp_path, tier, expected):
    profile = PROFILES[tier]
    assert profile == TaskProfile(*expected)
    result = office.build(None, None, None, tmp_path, profile.config(), profile=profile, attempts=1)
    assert result['passed'], result
    assert result['search_diagnostics']['completed_rollouts'] > 0
    assert result['controls']['reference']
    assert not any(v for k, v in result['controls'].items() if k != 'reference')
    assert {'unchanged_original', 'wrong_related', 'wrong_unrelated', 'chart_cache_corrupted'} <= result['controls'].keys()
    actual = result['measured']
    # This seed exercises the full cap. Acceptance itself permits smaller degrees.
    assert actual['max_out'] == profile.max_out
    assert {**actual, 'max_out': profile.max_out} == asdict(profile)
    case = tmp_path / 'case'
    public, private = case / 'public', case / 'private'
    assert len(list(public.iterdir())) == profile.minimum_files + 1  # plus instruction
    assert not list(public.glob('*.json'))
    proof = read(private / 'visibility.json')
    assert proof['subsets_checked'] == 2 ** profile.minimum_files
    assert set(proof['physical_files']) == {p.name for p in public.iterdir()} - {'instruction.md'}
    assert len(proof['column_witnesses']) == profile.minimum_files - 1
    assert all(w['changed_targets'] for w in proof['column_witnesses'].values())
    truth = read(private / 'truth.json')
    assert len(truth['groups']['related']) == profile.related
    assert len(truth['groups']['unrelated']) == profile.unrelated
    assert all(name.startswith('archive.') for name in truth['groups']['unrelated'])
    original = Presentation(public / 'briefing.pptx')
    revised = Presentation(private / 'reference' / 'briefing.pptx')

    def charts(deck):
        return [tuple(sh.chart.series[0].values) for slide in deck.slides for sh in slide.shapes if sh.has_chart]
    start, end = charts(original), charts(revised)
    assert len(start) == len(end) == profile.chart_groups
    assert all(a != b for a, b in zip(start, end))
    oracle = read(private / 'oracle.json')
    assert measure_native({'oracle': oracle}, truth['groups']) == profile.chart_groups
    missing = next(r for r in oracle['bindings'] if r['location']['kind'] == 'chart_workbook')
    oracle['bindings'] = [r for r in oracle['bindings'] if r.get('product') != missing['product']
                          or r['location']['kind'] != 'chart_workbook']
    with pytest.raises(ValueError, match='Incomplete current'):
        measure_native({'oracle': oracle}, truth['groups'])
    frozen = freeze_packages({tier: case})[tier]
    workspace = tmp_path / 'workspace'
    prepare_workspace(public, workspace, tuple(frozen['public_sha256']))
    assert set(frozen['public_sha256']) == {p.name for p in workspace.iterdir()}
    if profile.minimum_files > 3:
        name = frozen['supplementary'][0]
        shutil.copytree(private / 'reference', workspace, dirs_exist_ok=True)
        book = load_workbook(workspace / name)
        book.active['B2'] = 'changed'
        book.save(workspace / name)
        score = grade(workspace, read(private / 'oracle.json'))
        assert not score['pass']
        assert [c['object'] for c in score['checks'] if not c['pass']] == [name + ':frozen_file']
        shutil.copy2(workspace / name, public / name)
        with pytest.raises(ValueError, match='Read-only evidence'):
            freeze_packages({tier: case})
    with pytest.raises(ValueError, match='immutable'):
        office.build(None, None, None, tmp_path, profile.config(), profile=profile)


def test_reachability_is_event_relative_and_similarity_alone_is_insufficient():
    graph = {'productions': [{'output': 'elig', 'inputs': ['facts']}, {'output': 'roster', 'inputs': ['elig']}]}
    a = Product('count', '订单数', ('roster',), 3, 2)
    b = Product('active', '仍需补发', ('roster',), True, True)
    c = Product('prior', '上期订单数', ('archive',), 3, 3)
    groups = classify(graph, 'facts', [a, b, c])
    assert groups == {'required': ['count'], 'related': ['active'], 'unrelated': ['prior']}
    assert classify(graph, 'facts', [replace(a, after=3)])['related'] == ['count']
    with pytest.raises(ValueError, match='Unreachable'):
        classify(graph, 'facts', [replace(c, after=2)])


def test_capacity_excludes_disconnected_outputs_and_ungrounded_cycles():
    def rule(name, *parents):
        return Rule(name, name, 'selection', 'AND', parents, {})
    pool = [rule('out', 'a'), rule('a', 'src'), rule('a', 'src'), rule('unused', 'src'),
            rule('out', 'loop'), rule('loop', 'loop2'), rule('loop2', 'loop')]
    assert useful_slots({'src'}, ['out'], pool) == {'a', 'out'}


def test_inventory_repair_preserves_first_pool_and_targets(monkeypatch, tmp_path):
    profile = PROFILES['low']
    data, raw, _, _ = warehouse(profile, 8128)
    _, schemas = compile_objects(data)
    # Two reports can have a grounded but too-small set of ancestors.
    small = {**raw, 'rules': [r for r in raw['rules'] if r['id'] not in ('selected', 'channels', 'channel_count')]}
    small['rules'].append(dict(id='channel_count', label='补发渠道数', op='COUNT', inputs=['roster'], params={}))
    calls = []

    def repair(prompt, *args):
        calls.append(json.loads(prompt['messages'][1]['content']))
        return {'rules': [r for r in raw['rules'] if r['id'] in ('selected', 'channels', 'channel_count')]}
    monkeypatch.setattr(office, '_proposal', repair)
    expanded = office.expand_inventory(small, schemas, profile, tmp_path, reuse=False, effort='low')
    assert calls[0]['missing_at_least'] == 1
    assert expanded['rules'][:len(small['rules'])] == small['rules']
    assert expanded['reports'] == small['reports']
    assert office.expand_inventory(expanded, schemas, profile, tmp_path, reuse=False, effort='low') is expanded
    assert len(calls) == 1


@pytest.mark.parametrize('options', [{'minimum_files': 8}, {'chart_groups': 99}, {'nodes': 8}, {'related': 20}])
def test_infeasible_profile_cannot_publish_partial_case(tmp_path, options):
    p = replace(PROFILES['low'], **options)
    result = office.build(None, None, None, tmp_path, p.config(), profile=p, attempts=1, max_revision_worlds=1)
    assert not result['passed'] and result['rejected_proposals']
    assert not (tmp_path / 'case').exists()


def test_upper_bound_is_not_an_equality():
    p = PROFILES['high']
    p.accept({**asdict(p), 'max_out': 2})
    for name in asdict(p):
        with pytest.raises(ValueError, match=name):
            p.accept({**asdict(p), name: getattr(p, name) + 1})
    with pytest.raises(ValueError):
        replace(p, related=-1)
    with pytest.raises(ValueError):
        replace(p, unrelated=True)


def test_blind_scores_do_not_turn_missing_or_technical_outcomes_into_agent_failures():
    from .controlled_profile_suite import tier_scores

    plan = {str(i): {'tier': tier} for i, tier in enumerate(('low', 'low', 'medium', 'high', 'high', 'high'))}
    results = {'0': {'status': 'COMPLETED', 'native_pass': True},
               '1': {'status': 'COMPLETED', 'native_pass': False},
               '2': {'status': 'PREFLIGHT_PASSED', 'native_pass': True},
               '3': {'status': 'HARNESS_ERROR', 'native_pass': False},
               '4': {'status': 'SOURCE_CHANGED', 'native_pass': False}}
    score = tier_scores(plan, results)
    assert score['low']['full_pass_rate'] == .5
    assert score['medium']['full_pass_rate'] is None
    assert score['high']['full_pass_rate'] is None and score['high']['unscored'] == 3


def test_changed_frozen_suite_rejected_before_trial(tmp_path):
    from .controlled_profile_suite import freeze_suite

    plan = {'tiers': {k: asdict(p) for k, p in PROFILES.items()}, 'first_seed': 1, 'per_tier': 1}
    (tmp_path / 'plan.json').write_text(json.dumps(plan))
    rows = [{'case': f'{tier}_1', 'tier': tier, 'seed': 1, 'passed': True, 'measured': asdict(p)}
            for tier, p in PROFILES.items()]
    (tmp_path / 'rows.json').write_text(json.dumps(rows[:2]))
    with pytest.raises(ValueError, match='Missing'):
        freeze_suite(tmp_path)
    rows[0]['case'] = '../private'
    (tmp_path / 'rows.json').write_text(json.dumps(rows))
    with pytest.raises(ValueError, match='Invalid'):
        freeze_suite(tmp_path)


@pytest.mark.parametrize('tier', ['medium', 'high'])
def test_narrow_business_rules_when_outdegree_is_capped_at_two(tier):
    from .controlled_program import generate

    profile = replace(PROFILES[tier], max_out=2)
    data, inv, _, level = warehouse(profile, 8128)
    _, _, _, d = generate(*compile_objects(data), inv, level, profile.config(rollouts=1),
                          validation_worlds=2, minimum_valid_worlds=2)
    assert d['metrics']['max_out'] == 2
    assert d['metrics']['nodes'] == profile.nodes and d['metrics']['depth'] == profile.depth
