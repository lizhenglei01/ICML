"""Structural difficulty profiles for native Office revision tasks."""

from dataclasses import dataclass

from .program_operators import require


@dataclass(frozen=True)
class DifficultyProfile:
    level: int
    minimum_depth: int
    maximum_depth: int | None
    current_views: int
    guidance_layout: str
    publication_prerequisite: bool
    decision: str

    def author_context(self, stage, context):
        if stage not in {'observations', 'forward', 'policy'}:
            return context
        depth = (f'{self.minimum_depth}–{self.maximum_depth}' if self.maximum_depth is not None
                 else f'at least {self.minimum_depth}')
        return {**context, 'difficulty_requirements': {
            'decision': self.decision,
            'target_depth': f'{depth} meaningful operator layers from observations through published results. '
                            'Count independent operations in the same layer and include the reporting operations.',
        }}

    def check_depth(self, depth):
        require(depth >= self.minimum_depth and (self.maximum_depth is None or depth <= self.maximum_depth),
                f'Proved depth {depth} is outside the requested range '
                f'{self.minimum_depth} to {self.maximum_depth if self.maximum_depth is not None else "unbounded"}')


PROFILES = {
    'easy': DifficultyProfile(1, 3, 5, 1, 'adjacent', False,
        'Use one directly amended decision object per record. Use local arithmetic and a threshold; '
        'a correction should affect only that object.'),
    'medium': DifficultyProfile(3, 6, 9, 2, 'adjacent', False,
        'Join separate evidence tables, aggregate by a business group, and apply a group threshold. '
        'Do not use a ranked cutoff. A changed group should affect members beyond the corrected record.'),
    'hard': DifficultyProfile(4, 10, None, 3, 'separate', True,
        'Join evidence, aggregate by group, and rank groups against a real cutoff. '
        'One correction should move groups across the cutoff, add and remove members, and change a '
        'published numeric summary such as the approved total for selected groups.'),
}


def build_tier(topic, goal, tier, root, *, publication_policy=None, **options):
    from .unified_office import build

    profile = PROFILES[tier]
    return build(topic, goal, profile.level, root, **options, difficulty_tier=tier,
                 ppt_review_guidance=True, ppt_current_views=profile.current_views,
                 publication_revision=profile.publication_prerequisite or publication_policy is not None,
                 publication_policy=publication_policy)


def summarize(graph, oracle, result):
    """Measure the actual graph and Office object bindings after rendering."""
    layers = []
    depths = {key: 0 for key in graph['objects']}
    for rule in graph['productions']:
        layer = max(depths[key] for key in rule['inputs']) + 1
        depths[rule['output']] = layer
        while len(layers) < layer:
            layers.append(0)
        layers[layer - 1] += 1

    required = {row['evidence_id'] for row in oracle['evidence_checks'] if row['group'] == 'required'}
    locations = {'chart_cache': set(), 'table': set()}
    for row in oracle['bindings']:
        loc = row['location']
        if row.get('chart') and row['evidence_id'] in required and loc['kind'] in locations:
            locations[loc['kind']].add((loc['slide'], loc['shape']))
    return {
        'proved_depth': result['minimum_depth'],
        'operator_width_by_layer': layers,
        'minimum_evidence_files': result['minimum_files'],
        'current_charts_to_update': len(locations['chart_cache']),
        'current_tables_to_update': len(locations['table']),
        'gains': len(result['search']['gains']),
        'losses': len(result['search']['losses']),
        'affected_other_entities': len(result['search']['affected_other_entities']),
        'changed_numeric_reports': sum(row['evidence_id'] in required and row['node_id'].startswith('issued.report.')
                                       for row in oracle['bindings']),
        'publication_prerequisite': 'publication_conclusion' in oracle,
    }
