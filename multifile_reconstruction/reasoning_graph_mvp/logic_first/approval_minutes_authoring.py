"""Author domain-specific matching language without exposing amendment truth."""

import re
from string import Formatter

from .attribution_materials import call_stage
from .program_operators import require


AUTHOR_SYSTEM = '为合成业务题拟定自然的登记与决定表述。只返回指定 JSON，不调用工具，不编写审批事实。'
CUE_FIELDS = ('first_label', 'first_value', 'second_label', 'second_value')
FORMS = ('registration', 'decision')
CONNECTIVES = (
    '登记时', '登记中', '登记', '来件中', '送审时', '送审材料中', '决定中',
    '本次', '本件', '这笔', '记录', '材料', '信息', '核对', '标记', '标明', '记作',
    '记为', '写作', '列为', '注明', '显示', '标注', '归在', '归入', '所列', '所记',
    '上的', '中的', '上的值', '中的值', '一栏', '一项', '分别', '同时', '又', '另',
    '还', '均', '按', '取', '为', '在', '是', '有', '用', '跟', '与', '和', '及', '的',
)
GLUE = re.compile(r'(?:[，。、“”「」（） ]|' + '|'.join(CONNECTIVES) + r')*')
TERM = re.compile(r'[\u3400-\u9fff]{2,14}')
CLAIM = re.compile(r'未|不|无需|取消|改为|改成|须|审批|批准|生效|替换|增加|减少')
ROW = r'承办对象为 (?P<owner>[^，\r\n]+)，原记录编号为 (?P<row>[^\r\n]+)。'
DECISION = r'来件 (?P<ticket>Q\d{5})。(?P<statement>.+)'


def author_request(topic, goal, graph):
    return {
        '业务主题': topic,
        '业务目标': goal,
        '业务标题': graph['title'],
        '有关字段': {obj['label']: [field['label'] for field in obj['fields']] for obj in graph['objects'].values()},
        'output': {
            'clues': [{'label': '业务字段称呼', 'values': ['自然取值甲', '自然取值乙']},
                      {'label': '另一独立字段称呼', 'values': ['自然取值丙', '自然取值丁']}],
            'registration': '使用四个占位符写一条登记摘录',
            'decision': '用另一种写法使用四个占位符写一条来件摘录',
        },
        'instruction': (
            '挑选符合本业务的两种可以共同定位来件的具体属性，例如实验区域、材料类型、操作类别，'
            '避免抽象代号、数字、对象姓名、原记录编号或批准信息。每种属性各有两个互不包含的自然中文取值。'
            '字段称呼和取值各用 2–14 个汉字。registration 和 decision 只写这两项属性，'
            '各用且仅用一次 {first_label}、{first_value}、{second_label}、{second_value}。'
            '每个字段称呼先于自己的值出现，顺序和句式可以变化，不能交叉配对。'
            '只用下列中性连接词、空格和逗号句号，可例如写「登记中{first_label}为{first_value}，'
            '另注明{second_label}为{second_value}。」。'
            '两处写法应不同，不增写结论、对象、数值更正、期限、地名或后续办理条件。'
        ),
        '可用连接词': CONNECTIVES,
    }


def _format_parts(text):
    require(isinstance(text, str) and 1 <= len(text) <= 150, 'Invalid approval clue wording')
    try:
        parts = list(Formatter().parse(text))
    except ValueError as exc:
        raise ValueError('Invalid placeholders in approval clue wording') from exc
    names = [name for _, name, _, _ in parts if name is not None]
    require(tuple(names) in (CUE_FIELDS, CUE_FIELDS[2:] + CUE_FIELDS[:2]),
            'Approval wording must use each label and value once as adjacent pairs')
    require(all(GLUE.fullmatch(literal) and not spec and conversion is None
                for literal, _, spec, conversion in parts), 'Unvalidated facts in approval clue wording')
    return parts


def validate_blueprint(proposal):
    require(isinstance(proposal, dict) and set(proposal) == {'clues', *FORMS},
            'Invalid authored approval minutes proposal')
    clues = proposal['clues']
    require(isinstance(clues, list) and len(clues) == 2, 'Expected two independent approval clues')
    tokens = []
    for row in clues:
        require(isinstance(row, dict) and set(row) == {'label', 'values'}
                and isinstance(row['values'], list) and len(row['values']) == 2,
                'Each approval clue needs a label and two values')
        tokens.extend((row['label'], *row['values']))
    require(all(isinstance(term, str) and TERM.fullmatch(term) and not CLAIM.search(term) for term in tokens),
            'Approval clues contain identifiers or business decisions')
    require(all(left not in right and right not in left for i, left in enumerate(tokens) for right in tokens[i + 1:]),
            'Approval clue labels and values must be distinguishable')
    for name in FORMS:
        _format_parts(proposal[name])
    require(proposal['registration'] != proposal['decision'], 'Registration and decision wording are identical')
    return proposal


def propose_minutes(topic, goal, graph, directory, effort, reuse):
    proposal = call_stage(AUTHOR_SYSTEM, author_request(topic, goal, graph), directory, effort, reuse)
    return validate_blueprint(proposal)


def render_clues(blueprint, form, pair):
    first, second = blueprint['clues']
    return blueprint[form].format(first_label=first['label'], first_value=first['values'][pair[0]],
                                  second_label=second['label'], second_value=second['values'][pair[1]]).removesuffix('。') + '。'


def _pattern(blueprint, form):
    substitutions = {}
    for component, clue in zip(('first', 'second'), blueprint['clues'], strict=True):
        substitutions[component + '_label'] = re.escape(clue['label'])
        alternatives = '|'.join(re.escape(value) for value in clue['values'])
        substitutions[component + '_value'] = f'(?P<{component}>{alternatives})'
    pattern = ''.join(re.escape(literal) + (substitutions[name] if name else '')
                      for literal, name, _, _ in _format_parts(blueprint[form]))
    return pattern.removesuffix('。') + '。'


def resolve_authored_minutes(records, blueprint):
    """Resolve the owner using only observable fields in the rendered minutes."""
    anchors, decisions = {}, {}
    registration = re.compile(_pattern(blueprint, 'registration') + ROW)
    decision = re.compile(_pattern(blueprint, 'decision') + DECISION)
    for record in records:
        text, rid = record['text'], record['public_id']
        if record['section'] == '概述':
            match = registration.fullmatch(text)
            require(match, 'Public registration lost a clue or changed a factual field')
            pair = match.group('first', 'second')
            require(pair not in anchors, 'Authored clue pair matches multiple registrations')
            anchors[pair] = (*match.group('owner', 'row'), rid)
        else:
            match = decision.fullmatch(text) if record['section'] == '决定' else None
            require(match, 'Public decision lost a clue or contains an unexpected section')
            ticket, statement = match.group('ticket', 'statement')
            require(ticket not in decisions, 'Public decisions repeat a ticket')
            decisions[ticket] = match.group('first', 'second'), statement, rid
    require(len(anchors) == len(decisions) == 3
            and anchors.keys() == {clue for clue, _, _ in decisions.values()},
            'Public authored records do not provide a unique registration per decision')
    resolved = {}
    for ticket, (clue, statement, rid) in decisions.items():
        owner, row, source = anchors[clue]
        resolved[ticket] = {'owner': owner, 'link': row, 'note': statement, 'evidence': [rid, source], 'clue': clue}
    return resolved
