from io import BytesIO
from zipfile import ZipFile, ZipInfo

from lxml import etree
import pytest

from chart_applicability_leak_audit import audit_public
from chart_applicability_metadata import (
    CORE, CORE_PART, DATE_TAGS, DCTERMS, FIXED_DATES, ZIP_EMBEDDED, ZIP_OUTER,
    normalized_office_bytes, package_metadata,
)

VIEWS = [f"V{i}" for i in range(1,13)]
SCOPE = {"V2","V4","V6","V8"}
NESTED = "ppt/embeddings/Microsoft_Excel_Worksheet1.xlsx"
WRONG_DATE = "2026-12-15T08:55:23Z"


def office(dates, *, embedded=None, time=ZIP_OUTER, content=b"<source>unmodified</source>"):
    root = etree.Element(f"{{{CORE}}}coreProperties",nsmap={"cp":CORE,"dcterms":DCTERMS})
    for name,value in dates.items():
        etree.SubElement(root,DATE_TAGS[name]).text=value
    payload=BytesIO()
    with ZipFile(payload,"w") as archive:
        archive.writestr(ZipInfo(CORE_PART,time),etree.tostring(root))
        archive.writestr(ZipInfo("source.xml",time),content)
        if embedded is not None:
            archive.writestr(ZipInfo(NESTED,time),embedded)
    return payload.getvalue()


@pytest.fixture
def public(tmp_path):
    (tmp_path/"instruction.md").write_text("按已登记的业务口径完成更正。")
    for file in ("review.xlsx","policy.docx","briefing.pptx"):
        (tmp_path/file).write_bytes(office(FIXED_DATES))
    return tmp_path


@pytest.mark.parametrize("name", ["created","modified","lastPrinted"])
def test_public_rejects_each_noncanonical_core_date(public,name):
    (public/"review.xlsx").write_bytes(office({**FIXED_DATES,name:WRONG_DATE}))
    result=audit_public(public,SCOPE,VIEWS,{})
    assert not result["pass"] and not result["fixed_metadata_pass"]
    assert result["metadata"]["review.xlsx"]["document_dates"][name]==WRONG_DATE


def test_public_requires_last_printed_and_the_canonical_zip_stamp(public):
    assert audit_public(public,SCOPE,VIEWS,{})["pass"]
    (public/"review.xlsx").write_bytes(office({key:date for key,date in FIXED_DATES.items() if key!="lastPrinted"}))
    result=audit_public(public,SCOPE,VIEWS,{})
    assert not result["pass"] and result["metadata"]["review.xlsx"]["document_date_occurrences"]["lastPrinted"]==0
    (public/"review.xlsx").write_bytes(office(FIXED_DATES,time=ZIP_EMBEDDED))
    assert not audit_public(public,SCOPE,VIEWS,{})["pass"]


def test_public_rejects_embedded_noncanonical_metadata(public):
    nested=office({**FIXED_DATES,"modified":WRONG_DATE},time=ZIP_EMBEDDED)
    (public/"briefing.pptx").write_bytes(office(FIXED_DATES,embedded=nested))
    result=audit_public(public,SCOPE,VIEWS,{})
    assert not result["pass"] and not result["metadata"]["briefing.pptx"]["embedded_office"][NESTED]["pass"]


def test_public_rejects_private_file_fields_and_ids(public):
    private=b"<source>winning_versions graph_source.path case-9737</source>"
    nested=office(FIXED_DATES,time=ZIP_EMBEDDED,content=private)
    (public/"briefing.pptx").write_bytes(office(FIXED_DATES,embedded=nested))
    report=audit_public(public,SCOPE,VIEWS,{},forbidden_values=("case-9737",))
    assert not report["pass"] and not report["private_boundary_pass"]
    assert report["private_marker_locations"]==[f"briefing.pptx/{NESTED}/source.xml"]
    (public/"briefing.pptx").write_bytes(office(FIXED_DATES))
    (public/"instruction.md").write_text("case-9737")
    assert not audit_public(public,SCOPE,VIEWS,{},forbidden_values=("case-9737",))["pass"]


def test_normalizes_all_dates_without_rewriting_business_content():
    payload=office({"modified":WRONG_DATE},embedded=office({"created":WRONG_DATE},time=ZIP_EMBEDDED))
    normalized=normalized_office_bytes(payload)
    assert normalized_office_bytes(normalized)==normalized
    with ZipFile(BytesIO(normalized)) as archive:
        assert package_metadata(archive)["pass"]
        assert archive.read("source.xml")==b"<source>unmodified</source>"
        with ZipFile(BytesIO(archive.read(NESTED))) as workbook:
            assert package_metadata(workbook,embedded=True)["pass"]
            assert workbook.read("source.xml")==b"<source>unmodified</source>"
