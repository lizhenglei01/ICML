"""Join a previously isolated public reconstruction to the archived T3 first delivery.

Do not mutate the frozen rubric, receipts or any score. Publish a separate instruction
revision while keeping the three actual incoming Office documents byte-identical.
"""
from copy import deepcopy
from pathlib import Path
from difflib import unified_diff
import re
import shutil
import sys

from openpyxl import load_workbook

from office_t3_public_audit import FILES, audit
from office_selective_diagnosis import file_evidence
from research_archive import digest, read, write, verify_inventory

SOURCE = "office_selective_blind_20261215"
RUN = "office_t3_order_audit_20261215"
OLD = "新单仅授权原条件合格且承办工时不超过 {cap} 小时的路径。"
NEW = ("确定承办路径时，先按适用的签批优先级在有效签批中选定路径，不得按最低复核数或工时上限预筛。"
       "选定后，仅当名单状态有变化的酒店数达到该路径回执的最低复核数，且承办工时不超过 {cap} 小时，才发布该视图。"
       "任一条件不满足，保留原图表、配套表、凭单和可用工时，不得改用其他签批。")


def check(ok,why):
    if not ok:
        raise ValueError(why)


def clarify(text,cap):
    needle=OLD.format(cap=cap)
    check(text.count(needle)==1,"expected a single original instruction clause")
    return text.replace(needle, NEW.format(cap=cap))


def revision(source, dest, result):
    check({p.name:digest(p) for p in source.iterdir()}==result["files"],"different inputs")
    text=(source/"instruction.md").read_text()
    fixed=clarify(text,result["cap"])
    dest.mkdir(parents=True,exist_ok=False)
    for n in FILES-{"instruction.md"}:
        shutil.copyfile(source/n,dest/n)
    (dest/"instruction.md").write_text(fixed)
    revised=audit(dest)
    check([n for n in FILES if result["files"][n]!=revised["files"][n]]==["instruction.md"],"file drift")
    check(all(result[k]==revised[k] for k in result if k not in ("files","source_text")),"business drift")
    patch="".join(unified_diff(text.splitlines(True),fixed.splitlines(True),"v1/instruction.md","v2/instruction.md"))
    (dest.parent/"instruction.diff").write_text(patch)
    return revised["files"]


def authorize_alternative(public, observations, sheets):
    """Transform only the changed public business values in the archived expected checks.

    Check every native difference including label, package and chart geometry using the
    original comparator's stored observations. No blanket exemptions by file or object.
    """
    sheets=[s for s in sheets if s.title.startswith("复核报表")]
    sheet,=sheets
    filled=[row for row in sheet.values if any(x is not None for x in row)]
    errors={r["object"]:r for r in observations if not r["pass"]}
    explained={}
    def expect(key,convert,view):
        row=errors[key]
        prediction=convert(deepcopy(row["expected"]))
        check(prediction==row["observed"],"unexplained change "+key)
        explained[key]=view

    for view,v in public["views"].items():
        if v["pre"]["publish"]==v["post"]["publish"]:
            continue
        selected=set(v["pre"]["roster"])
        before=set(v["post"]["roster"])
        hotels=sorted(public["corrected"]["totals"])
        bits=[int(h in selected) for h in hotels]
        for field,label in (("balance","可用复核工时"),("mandate","现行发布凭单")):
            index,=[i for i,row in enumerate(filled) if row[0]==label+" "+v["ticket"]]
            value=v["pre"][field]
            expect(f"review.xlsx:sheet:{sheet.title}:logical_row:{index}:column:2",
                   lambda x:dict(x,value=value),view)
            expect(f"evidence:excel:e.{field}.{view}:cell",lambda x:value,view)

        def update_table(x):
            for row in x[1:]:
                row[1]=str(int(row[0] in selected)) if isinstance(row[1],str) else int(row[0] in selected)
            return x

        def update_chart(x):
            series,=x["series"]
            series["values"]=[float(h in selected) for h in x["categories"]]
            return x

        def update_xml(xml):
            def values(match):
                return re.sub(r'(<c:pt idx="(\d+)"><c:v>)\d+(</c:v>)',
                              lambda x:x[1]+str(bits[int(x[2])])+x[3],match[0])
            return re.sub(r"<c:numCache>.*?</c:numCache>",values,xml,flags=re.S)

        def prefix(page):
            return f"briefing.pptx:slide:{page-1}:shape:2:"
        expect(prefix(v["page"]-1)+"table",update_table,view)
        expect(prefix(v["page"])+"chart",update_chart,view)
        expect(prefix(v["page"])+"embedded_data",update_table,view)
        expect(prefix(v["page"])+"chart_definition",update_xml,view)
        for i,h in enumerate(hotels):
            if h in selected ^ before:
                for part in ("table","chart_cache","chart_workbook"):
                    expect(f"evidence:ppt:conflict.view.{view}.{i}:{part}",lambda x:h in selected,view)
    check(set(explained)==set(errors),"there are additional, unrelated failures")
    return explained


def compare(root, output):
    base=root/SOURCE
    anchor=read(Path("experiments/office_selective_blind/manifest.json"))["private_archive"]["inventory_sha256"]
    verify_inventory(base,anchor)
    e=base/"evidence"
    ids=read(e/"dispatch_freeze.json")["cases"]
    folder=e/"tasks"/ids["reissue"]
    src=folder/"public"
    p=read(output/"public_only.json")
    check(p==audit(src),"public-only reconstruction differs")
    check(p["files"]==read(folder/"input_receipt.json")["input_sha256"],"not the dispatched variant")
    run=e/"first_submissions"/ids["reissue"]
    submitted=run/"first_delivery"
    old=read(run/"layered_evaluation.json")
    original=read(e/"execution_summary.json")
    check(all(original["cases"][k]["task_pass"] for k in ids if k!="reissue"),"other errors")
    check(not old["task_pass"] and not old["office"]["structure_side_effect"],"unexpected original score")
    check(not old["mechanism"]["retired_order_in_use"],"retired order used")
    expected=read(folder/"private/difficulty_manifest.json")
    check(sorted(expected["required"])==p["scopes"]["post"],"frozen answer differs")
    check(p["scopes"]["post"]!=p["scopes"]["pre"],"interpretations do not differ")
    native=old["raw_evaluation"]["native"]["checks"]
    explained=authorize_alternative(p,native,load_workbook(src/"review.xlsx").worksheets)
    actual={}
    for view,v in p["views"].items():
        obs=file_evidence(submitted,v["page"],v["ticket"])
        check(all(sorted(k for k,val in obs[part].items() if val)==v["pre"]["roster"]
                  for part in ("table","cache","embedded")),view+" chart mismatch")
        for mode in ("pre","post"):
            acct={k:v[mode][k] for k in ("mandate","balance")}
            if mode=="post":
                check(acct==expected["accounts"][view],"frozen account mismatch")
            else:
                check(acct==old["mechanism"]["accounts"][view] and
                      set(obs["accounts"].values())==set(acct.values()),"alternate account mismatch")
        actual[view]=obs
    files=revision(src,output/"v2/public",p)
    result={"id":RUN,"source":SOURCE,"original_inventory_sha256":anchor,"original_first_submissions":4,
            "frozen_passes":sum(t["task_pass"] for t in original["cases"].values()),"model_calls":0,
            "human_adjudication":"ambiguous_minimum_count_order","ability_failure_count":0,
            "compatible_with_either_reading":4,"unambiguous_only":{"passed":3,"total":3},
            "frozen_checks":len(native),"explained_by_screening_before_ranking":explained,
            "view_readback":actual,"scopes":p["scopes"],"v2_files":files,"v2_tested_by_agent":False,
            "v2_rule":"post","v2_new_cases":0,"newly_scored_submissions":0}
    verify_inventory(base,anchor)
    write(output/"adjudication.json",result)
    print("pre/post",p["scopes"],"deltas accounted for",len(explained),"of",len(native))


if __name__=="__main__":
    compare(Path(sys.argv[1]),Path(sys.argv[2]))
