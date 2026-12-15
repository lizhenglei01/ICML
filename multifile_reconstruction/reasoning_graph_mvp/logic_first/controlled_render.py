"""Editable native Office templates for variable numbers of views and evidence books."""
from io import BytesIO

from docx import Document
from docx.shared import Pt as WordPt
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE
from pptx.util import Inches, Pt

from .hotel_office import TEXT_SEPARATOR, chart_groups, chart_heading, display, excel_value, serial


def workbook_bytes(title, rows, *, editable=False):
    book = Workbook()
    sheet = book.active
    sheet.title = '复核底稿' if editable else '来源数据'
    sheet.column_dimensions['A'].width = 68
    sheet.column_dimensions['B'].width = 32
    sheet.freeze_panes = 'A2'
    sheet.append([title, '本期记录'])
    for name, value in rows:
        sheet.append([name, value])
    for i, row in enumerate(sheet, 1):
        sheet.row_dimensions[i].height = 25
        for cell in row:
            if isinstance(cell.value, str):
                cell.data_type = 's'
            cell.font = Font(name='Microsoft YaHei', size=11, bold=i == 1, color='FFFFFF' if i == 1 else '173351')
            cell.fill = PatternFill('solid', fgColor='173351' if i == 1 else ('EAF3F4' if i % 2 == 0 else 'FFFFFF'))
            cell.alignment = Alignment(vertical='center', horizontal='left', indent=1)
    if editable:
        sheet.append(['记录条数核对', f'=COUNTA(A2:A{sheet.max_row})'])
    data = BytesIO()
    book.save(data)
    return data.getvalue()


def render(directory, slots, values, *, ppt_size, files, title):
    directory.mkdir(parents=True, exist_ok=True)
    active = {kind: [s for s in slots if s['file'] == kind] for kind in files}
    rows = [(s['label'], excel_value(s, values[s['node_id']])) for s in active['excel']]
    (directory / files['excel']).write_bytes(workbook_bytes(title, rows, editable=True))

    doc = Document()
    doc.styles['Normal'].font.size = WordPt(11)
    doc.add_heading(title, 0)
    for role, heading in [('output', '本期复核结论'), ('context', '历史发布记录'), ('policy', '本期执行口径')]:
        section = [s for s in active['word'] if s['role'] == role]
        if section:
            doc.add_heading(heading, 1)
        for s in section:
            paragraph = doc.add_paragraph()
            paragraph.add_run(s['label'] + TEXT_SEPARATOR).bold = True
            paragraph.add_run(display(values[s['node_id']]))
    doc.save(directory / files['word'])

    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)
    navy, teal, white = [RGBColor.from_string(value) for value in ('183954', '127B77', 'FFFFFF')]

    def table_slide(heading, headers, data, width):
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        for top, size, color, text in ((0.27, 13, teal, title), (0.63, 21, navy, heading)):
            box = slide.shapes.add_textbox(Inches(.48), Inches(top), Inches(12.45), Inches(.55))
            p = box.text_frame.paragraphs[0]
            p.text = text
            p.font.size, p.font.bold, p.font.color.rgb = Pt(size), True, color
        h = min(5.55, .48 * (1 + len(data)))
        table = slide.shapes.add_table(len(data) + 1, 2, Inches(.55), Inches(1.5),
                                       Inches(width), Inches(h)).table
        table.columns[0].width = Inches(width * .70)
        table.columns[1].width = Inches(width * .30)
        for i, row in enumerate([headers, *data]):
            for j, item in enumerate(row):
                cell = table.cell(i, j)
                cell.text = display(item)
                cell.fill.solid()
                cell.fill.fore_color.rgb = navy if not i else RGBColor.from_string('E6F2F2' if i % 2 else 'F4F7FB')
                p = cell.text_frame.paragraphs[0]
                p.font.size, p.font.bold = Pt(11 if len(cell.text) >= 13 else 13), i == 0
                p.font.color.rgb = white if i == 0 else navy
        return slide

    evidence = [(s['label'], values[s['node_id']]) for s in active['ppt'] if not s.get('chart')]
    table_slide('本期复核依据', ('审核摘要 · Review summary', '记录'), evidence, 11.9)
    for name, members in chart_groups(active['ppt']).items():
        rows = [(s['category'], serial(values[s['node_id']])) for s in members]
        slide = table_slide(chart_heading(name, 'output'), (name, '值'), rows, 4.9)
        data = CategoryChartData()
        data.categories = [name for name, _ in rows]
        data.add_series(members[0]['series'], [value for _, value in rows])
        chart = slide.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(5.7), Inches(1.48),
                                       Inches(7.05), Inches(5.58), data).chart
        chart.has_legend = False
        chart.category_axis.tick_labels.font.size = Pt(11)
        chart.value_axis.tick_labels.font.size = Pt(10)
        chart.series[0].format.fill.solid()
        chart.series[0].format.fill.fore_color.rgb = teal
    deck.save(directory / files['ppt'])
