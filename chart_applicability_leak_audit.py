"""Pre-dispatch audit for repeatable scope-selection shortcuts."""
from __future__ import annotations

import argparse
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from chart_applicability_metadata import PRIVATE_NAMES, package_metadata, private_tokens_in_office
from research_archive import digest, read, verify_inventory, write


def trailing_digits(value):
    return int(re.search(r"\d+$", value)[0])


def legacy_formula_matches(docket, receipt):
    return trailing_digits(receipt) == 4201 + 3 * (trailing_digits(docket) - 4100)


def identifier_guard(mapping):
    docket = [trailing_digits(a) for a, _ in mapping]
    receipt = [trailing_digits(b) for _, b in mapping]
    if len(set(docket)) != len(docket) or len(set(receipt)) != len(receipt):
        raise ValueError("Duplicate docket or winning credential")
    affine = max(
        sum((y - y1) * (x2 - x1) == (y2 - y1) * (x - x1) for x, y in zip(docket, receipt, strict=True))
        for (x1, y1), (x2, y2) in combinations(zip(docket, receipt, strict=True), 2)
    )
    historic = sum(legacy_formula_matches(a, b) for a, b in mapping)
    adjacent = any(b-a == 1 for a,b in zip(sorted(docket), sorted(docket)[1:]))
    return {"case_count": len(docket), "adjacent_dockets": adjacent, "legacy_formula_matches": historic,
            "max_affine_matches": affine, "docket_spread": max(docket)-min(docket),
            "pass": not adjacent and historic <= 1 and affine <= 3}


def version_guard(versions):
    histogram = dict(sorted(Counter(versions).items()))
    return {"counts":histogram,"fixed_choice_accuracy":max(histogram.values())/len(versions),
            "pass":set(histogram)=={"R01","R02","R03","R04"} and 8 <= min(histogram.values()) <= max(histogram.values()) <= 16}


def old_archive_negative_control(root, out):
    """Fail the new token and distribution gates on the sealed 30 originals."""
    from chart_applicability_study import read_office
    from multifile_reconstruction.reasoning_graph_mvp.logic_first.chart_applicability import resolve

    index = read(root/"inventory.json")
    verify_inventory(root, digest(root/"inventory.json"))
    frozen = read(root/"frozen.json")
    rows = []
    for uid, info in frozen["cases"].items():
        case = root/"tasks"/uid
        d = resolve(read_office(case/"public"), info["version"], 2)
        mapping = [(v["docket"],v["receipt"]) for v in d.values()]
        rows.append({"case":uid, "group":info["group"], "variant":info["version"],
                     "versions":Counter(v["version"] for v in d.values()),
                     "protection":Counter(v["reason"] for v in d.values() if not v["update"]),
                     "legacy_formula_false_updates":sum(legacy_formula_matches(v["docket"],v["receipt"])
                                                        and not v["update"] for v in d.values()),
                     "numbering":identifier_guard(mapping)})
    c = [row for row in rows if row["variant"]=="C"]
    counts = Counter()
    for row in c:
        counts.update(row["protection"])
    assert len(index)>1000 and len(rows)==30 and len(c)==10
    assert all(row["versions"] == {"R02":12} for row in rows)
    assert all(row["numbering"]["legacy_formula_matches"]==12 and not row["numbering"]["pass"] for row in c)
    report={"negative_control_expected_rejection":True,"verified_original_archive_files":len(index),
            "variants":rows,"r02_winning_count":360,"c_legacy_formula_matches":120,
            "c_legacy_formula_false_updates":sum(row["legacy_formula_false_updates"] for row in c),
            "c_protection_total":counts,"archive_inventory_sha256":digest(root/"inventory.json")}
    write(out,report)
    return report


def audit_public(directory, scope, ordered_views, row_orders, *, forbidden_values=()):
    """Inspect the actual public package and test declared order and value probes."""
    files = {p.name for p in directory.iterdir()}
    expected_files = {"review.xlsx","briefing.pptx","policy.docx","instruction.md"}
    assert files == expected_files
    output = {"files":sorted(files),"filename_fixed":True,"metadata":{}}
    prompt = (directory/"instruction.md").read_text()
    output["prompt_has_no_views"] = not any(view in prompt for view in ordered_views)
    private_tokens = tuple(token for token in (*PRIVATE_NAMES,*forbidden_values) if token)
    output["private_marker_locations"] = ["instruction.md"] if any(token in prompt for token in private_tokens) else []
    for name in sorted(expected_files-{"instruction.md"}):
        with ZipFile(directory/name) as archive:
            names=archive.namelist()
            diag={**package_metadata(archive),
                  "comment_components": [p for p in names if re.search(r"comments|threadedcomment",p,re.I)],
                  "explicit_highlights":0,"conditional_formats":0,"hidden_sheets":0,
                  "excel_nonempty_formula_caches":0}
            output["private_marker_locations"].extend(f"{name}/{path}" for path in
                                                       private_tokens_in_office(archive,private_tokens))
            for part in names:
                if not part.endswith(".xml"):
                    continue
                if part=="word/document.xml" or re.fullmatch(r"ppt/slides/slide\d+\.xml",part):
                    xml=ET.fromstring(archive.read(part))
                    diag["explicit_highlights"]+=sum(el.tag.endswith("}highlight") for el in xml.iter())
                if part=="xl/workbook.xml":
                    xml=ET.fromstring(archive.read(part))
                    diag["hidden_sheets"]=sum(el.tag.endswith("}sheet") and el.attrib.get("state","visible")!="visible" for el in xml.iter())
                if re.fullmatch(r"xl/worksheets/sheet\d+\.xml",part):
                    xml=ET.fromstring(archive.read(part))
                    diag["conditional_formats"]+=sum(el.tag.endswith("}conditionalFormatting") for el in xml.iter())
                    for cell in xml.iter():
                        if not cell.tag.endswith("}c"):
                            continue
                        if any(e.tag.endswith("}f") for e in cell) and any(e.tag.endswith("}v") and e.text for e in cell):
                            diag["excel_nonempty_formula_caches"] += 1
            output["metadata"][name] = diag
    cutoff = len(scope)
    probes = {}
    for key, order in {"page":ordered_views, **row_orders}.items():
        order=list(dict.fromkeys(order))
        assert set(order)==set(ordered_views), (key,order,ordered_views)
        probes.update({key+"_first":sorted(order[:cutoff]),key+"_last":sorted(order[-cutoff:]),
                       key+"_stride":sorted(order[::3][:cutoff])})
    output["order_probes"] = probes
    output["fixed_metadata_pass"] = all(folder["pass"] for folder in output["metadata"].values())
    output["private_boundary_pass"] = not output["private_marker_locations"]
    output["pass"] = (output["fixed_metadata_pass"] and output["private_boundary_pass"] and output["prompt_has_no_views"]
        and all(set(v)!=set(scope) for v in probes.values()) and all(not any(d[k] for k in (
            "comment_components","explicit_highlights","conditional_formats","hidden_sheets","excel_nonempty_formula_caches"))
        for d in output["metadata"].values()))
    return output


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("out",type=Path)
    args=parser.parse_args()
    status=old_archive_negative_control(args.archive,args.out)
    print(json.dumps({k:v for k,v in status.items() if k!="variants"},ensure_ascii=False,indent=2))
