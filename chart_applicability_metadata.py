"""Normalize native Office dates and verify metadata on the public side of the lock."""
from __future__ import annotations

from io import BytesIO
import re
from zipfile import ZipFile, ZipInfo

from lxml import etree

CORE_PART = "docProps/core.xml"
STAMP = "2026-01-01T00:00:00Z"
CORE = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
DCTERMS = "http://purl.org/dc/terms/"
DATE_TAGS = {"created": f"{{{DCTERMS}}}created", "modified": f"{{{DCTERMS}}}modified",
             "lastPrinted": f"{{{CORE}}}lastPrinted"}
FIXED_DATES = dict.fromkeys(DATE_TAGS, STAMP)
ZIP_OUTER = (2020, 1, 1, 0, 0, 0)
ZIP_EMBEDDED = (1980, 1, 1, 0, 0, 0)
EMBEDDED_OFFICE = re.compile(r"(?:xl|word|ppt)/embeddings/[^/]+\.(?:xlsx|docx|pptx)\Z", re.IGNORECASE)
PRIVATE_NAMES = ("actual_parameters", "actual_parameters.ids", "graph_source", "graph_source.path", "winning_versions")


def xml_root(content):
    return etree.fromstring(content, parser=etree.XMLParser(resolve_entities=False, no_network=True))


def fixed_core_xml(content):
    root = xml_root(content)
    for label, tag in DATE_TAGS.items():
        matches = root.findall(tag)
        node = matches[0] if matches else etree.SubElement(root, tag)
        for duplicate in matches[1:]:
            root.remove(duplicate)
        node.text = FIXED_DATES[label]
    return etree.tostring(root, encoding="UTF-8", xml_declaration=True, standalone=True)


def normalized_office_bytes(content, *, embedded=False):
    """Rewrite only Office core dates and ZIP entry headers, including embedded workbook dates."""
    result = BytesIO()
    with ZipFile(BytesIO(content)) as original, ZipFile(result,"w") as normalized:
        if original.namelist().count(CORE_PART)!=1:
            raise ValueError("Office package must contain exactly one core properties part")
        for member in original.infolist():
            info = ZipInfo(member.filename, ZIP_EMBEDDED if embedded else ZIP_OUTER)
            info.compress_type = member.compress_type
            info.external_attr = member.external_attr
            value = original.read(member)
            if member.filename == CORE_PART:
                value = fixed_core_xml(value)
            elif EMBEDDED_OFFICE.fullmatch(member.filename):
                value = normalized_office_bytes(value,embedded=True)
            normalized.writestr(info,value)
    return result.getvalue()


def normalize_office(path):
    staging = path.with_suffix(".normalized")
    staging.write_bytes(normalized_office_bytes(path.read_bytes()))
    staging.replace(path)


def package_metadata(archive, *, embedded=False):
    timestamps = sorted({entry.date_time for entry in archive.infolist()})
    date_values = {name:[] for name in DATE_TAGS}
    core_count = archive.namelist().count(CORE_PART)
    if core_count==1:
        root = xml_root(archive.read(CORE_PART))
        for name, tag in DATE_TAGS.items():
            date_values[name] = [node.text for node in root.findall(tag)]
    dates = {name: value[0] for name,value in date_values.items() if len(value)==1}
    expected_zip_time = ZIP_EMBEDDED if embedded else ZIP_OUTER
    nested = {}
    for name in archive.namelist():
        if EMBEDDED_OFFICE.fullmatch(name):
            with ZipFile(BytesIO(archive.read(name))) as workbook:
                nested[name] = package_metadata(workbook,embedded=True)
    fixed_dates = core_count==1 and dates==FIXED_DATES and all(len(items)==1 for items in date_values.values())
    fixed_zip = timestamps==[expected_zip_time]
    return {"timestamps":timestamps,"document_dates":dates,"document_date_occurrences":{
                name:len(values) for name,values in date_values.items()},
            "document_dates_fixed":fixed_dates,"zip_dates_fixed":fixed_zip,"embedded_office":nested,
            "pass":fixed_dates and fixed_zip and all(info["pass"] for info in nested.values())}


def private_tokens_in_office(archive, forbidden):
    """Return paths containing private field labels or actual benchmark IDs, without recording the values."""
    found = []
    for info in archive.infolist():
        name = info.filename
        if any(value in name for value in forbidden):
            found.append(name)
        if EMBEDDED_OFFICE.fullmatch(name):
            with ZipFile(BytesIO(archive.read(info))) as nested:
                found.extend(f"{name}/{item}" for item in private_tokens_in_office(nested,forbidden))
        elif name.lower().endswith((".xml",".rels",".vml",".txt",".json",".csv")):
            decoded = archive.read(info).decode("utf-8",errors="replace")
            if any(value in decoded for value in forbidden):
                found.append(name)
    return sorted(set(found))


def scoped_private_values(plan):
    return (*plan["ids"].values(),plan["graph_source"].get("path",plan["graph_source"].get("repository_fixture","")))
