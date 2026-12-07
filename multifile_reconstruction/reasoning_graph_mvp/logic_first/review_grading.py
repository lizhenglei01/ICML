"""Adjudicate two confirmed presentation ambiguities alongside the frozen score."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
from shutil import copy2
from tempfile import TemporaryDirectory

from docx import Document
from docx.oxml.ns import qn

from .hotel_office import grade, same_category_note, TEXT_SEPARATOR
from .publication_policy import assess_conclusion


LIST_SEPARATOR = re.compile(r'\s*[,，、和与及]\s*')


def same_category_set(actual, expected):
    """Accept a reordered list only under the same business predicate."""
    if same_category_note(actual, expected):
        return True
    if not (isinstance(actual, str) and isinstance(expected, str) and actual.endswith('。')
            and expected.endswith('。')):
        return False
    phrase, separator, values = expected[:-1].rpartition('为')
    prefix = phrase + separator
    if not separator or not actual.startswith(prefix):
        return False
    categories = values.split('、')
    return (len(categories) > 1 and all(category and not LIST_SEPARATOR.search(category) for category in categories)
            and Counter(LIST_SEPARATOR.split(actual[len(prefix):-1])) == Counter(categories))


def _plain_paragraph(paragraph):
    """Only fold an extra native paragraph containing plain text."""
    return (
        all(child.tag in {qn('w:pPr'), qn('w:r')} for child in paragraph._p.iterchildren())
        and all(child.tag in {qn('w:rPr'), qn('w:t')} for run in paragraph.runs for child in run._r.iterchildren())
        and not paragraph._p.xpath('.//w:sectPr')
    )


def project_publication_paragraph(document, spec, roster_label):
    """Build an in-memory grading projection for a condition in the conclusion."""
    fields = document.paragraphs
    headings = [i for i, para in enumerate(fields) if para.style.name == 'Heading 1']
    starts = [i for i in headings if fields[i].text.partition(' / ')[0] == '复核结论']
    if len(starts) != 1:
        return None
    left = starts[0]
    right = next((i for i in headings if i > left), len(fields))
    scope = fields[left + 1:right]
    rosters = [para for para in scope if para.text.startswith(roster_label + TEXT_SEPARATOR)]
    if len(rosters) != 1:
        return None
    roster = rosters[0]
    _, _, content = roster.text.partition(TEXT_SEPARATOR)
    if (not roster.runs or
            assess_conclusion(content, spec['names'], spec['policy']) != {'roster': True, 'prerequisite': 'omitted'}):
        return None

    candidates = []
    for paragraph in scope:
        if paragraph is roster or paragraph.style.name != roster.style.name or not _plain_paragraph(paragraph):
            continue
        lead, separator, sentence = paragraph.text.partition(TEXT_SEPARATOR)
        text = sentence if separator and lead in {'后续办理条件', '后续办理要求'} else paragraph.text
        joined = content.rstrip('。') + '。' + text
        if assess_conclusion(joined, spec['names'], spec['policy']) == {'roster': True, 'prerequisite': 'present'}:
            candidates.append((paragraph, joined[len(content.rstrip('。')):]))
    if len(candidates) != 1:
        return None

    paragraph, suffix = candidates[0]
    position = left + 2 + scope.index(paragraph)
    if content.endswith('。'):
        suffix = suffix.removeprefix('。')
    roster.runs[-1].add_text(suffix)
    paragraph._p.getparent().remove(paragraph._p)
    return {'section': '复核结论', 'original_condition_paragraph': position}


def grade_review(directory, oracle):
    """Return original scoring and a separate review score; preserve submitted bytes."""
    directory = Path(directory)
    strict = grade(directory, oracle)
    if strict['pass']:
        return {'strict': strict, 'review': strict, 'publication_projection': None}
    projection = None
    if (spec := oracle.get('publication_conclusion')) and not any(
            row['object'] == 'native_parse' for row in strict['checks']):
        word_name = spec['object'].split(':', 1)[0]
        path = directory / word_name
        if path.is_file() and not path.is_symlink():
            document = Document(path)
            roster_object, = (row for row in oracle['checks'] if row['object'] == spec['object'])
            label = roster_object['expected']['text'].partition(TEXT_SEPARATOR)[0]
            projection = project_publication_paragraph(document, spec, label)
    if projection:
        with TemporaryDirectory(prefix='office_review_') as scratch:
            staging = Path(scratch)
            names = [*oracle['files'], 'attribution.json']
            for name in names:
                asset = directory / name
                if name != word_name and asset.is_file() and not asset.is_symlink():
                    copy2(asset, staging / name)
            document.save(staging / word_name)
            review = grade(staging, oracle, category_note_comparison=same_category_set)
    else:
        review = grade(directory, oracle, category_note_comparison=same_category_set)
    return {'strict': strict, 'review': review, 'publication_projection': projection}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--oracle', type=Path, required=True)
    parser.add_argument('--submission', type=Path, required=True)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    result = grade_review(args.submission, json.loads(args.oracle.read_text(encoding='utf-8')))
    if args.report:
        args.report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: result[key]['pass'] for key in ('strict', 'review')}, ensure_ascii=False))
    if not result['review']['pass']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
