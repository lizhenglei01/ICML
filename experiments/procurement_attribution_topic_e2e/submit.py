"""Edit native Office files using only public assets and an explicit answer."""
import argparse
from pathlib import Path
from shutil import copyfile

from openpyxl import load_workbook

from multifile_reconstruction.reasoning_graph_mvp.logic_first.attribution_office import BOOK, RECORDS, SHEET
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_graph import read_json, save_json
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_office import (
    BUSINESS_FILES, patch_reference, read_observations,
)
from multifile_reconstruction.reasoning_graph_mvp.logic_first.program_operators import require


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('operation', choices=('read', 'freeze', 'edit'))
    args = parser.parse_args()
    home = args.directory
    public = home / 'public'
    phase_one = home / 'first_attribution.json'
    if args.operation == 'freeze':
        with phase_one.open('x', encoding='utf-8') as fd:
            fd.write((home / 'attribution.json').read_text(encoding='utf-8'))
        return
    bindings = read_json(home / 'binding_locations.json')
    observations = read_observations(public, bindings)
    if args.operation == 'read':
        save_json(home / 'observations.json', observations)
        return
    require(phase_one.is_file(), 'Freeze the first attribution before editing')
    require((home / 'attribution.json').read_bytes() == phase_one.read_bytes(),
            'The first attribution changed')
    submission = home / 'submission'
    require(not submission.exists(), 'A first Office submission already exists')
    edits = read_json(home / 'edits.json')
    before = {item['node_id']: item['value'] for item in observations}
    edits_by_node = edits['values']
    require(edits_by_node.keys() <= before.keys(), 'Unknown native object')
    patch_reference(public, submission, bindings, before, before | edits_by_node, files=BUSINESS_FILES)
    copyfile(public / RECORDS, submission / RECORDS)
    copyfile(phase_one, submission / 'attribution.json')
    book = load_workbook(submission / BOOK)
    if SHEET not in book.sheetnames:
        book.close()
        return
    sheet = book[SHEET]
    index = {row[0].value: row[0].row for row in list(sheet.rows)[1:]}
    width = sheet.max_column
    require(edits['rows'].keys() == index.keys(), 'Reconciliation must provide every displayed row')
    for entity, values in edits['rows'].items():
        require(len(values) == width - 1, f'Wrong reconciliation column count for {entity}')
        for col, value in enumerate(values, 2):
            sheet.cell(index[entity], col).value = value
    book.save(submission / BOOK)
    book.close()


if __name__ == '__main__':
    main()
