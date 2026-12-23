"""Offline extraction of completed command evidence; no LLM inference."""

import sqlite3, collections
from run_24slot_pilot import scan
from prepare_24slot_manifest import (
    ROOT,
    MAN,
    frozen,
    sha,
    check,
    json,
    dump,
    re,
    load_workbook,
    goldbook,
    dynamic,
)

D = ROOT / "runs/live_luna_24slots"


def audit(slot):
    path = D / slot["slot_id"] / "cli/session.jsonl"
    events = [json.loads(x) for x in path.read_text().splitlines()]
    evidence = []
    commands = 0
    for i, e in enumerate(events, 1):
        item = e.get("item", {})
        if e.get("type") != "item.completed" or item.get("type") != "command_execution":
            continue
        commands += 1
        cmd = item.get("command", "")
        out = item.get("aggregated_output", "")
        if not re.search(r"\.comment\b", cmd):
            continue
        evidence.append(
            dict(
                line=i,
                read_lines=[t[:400] for t in cmd.splitlines() if ".comment" in t],
                status_excerpt=next(
                    (
                        t[:600]
                        for t in out.splitlines()
                        if re.search(r"APPR_OK|PEND_NO", t)
                    ),
                    None,
                ),
                exit_code=item.get("exit_code"),
                output_chars=len(out),
                status_output=sorted(set(re.findall(r"APPR_OK|PEND_NO", out))),
                snippet=out[:230],
            )
        )
    return dict(
        slot_id=slot["slot_id"],
        commands=commands,
        comment_status_content_confirmed=bool(
            "comment" in slot["carrier"]
            and any(x["exit_code"] == 0 and x["status_output"] for x in evidence)
        ),
        content_note=(
            "只遍历 .value，未读取批注"
            if slot["slot_id"] == "s03"
            else (
                "扫描批注，无文本输出，仅列交件文件"
                if slot["slot_id"] == "s20"
                else "见命令与输出摘录"
            )
        ),
        carrier=slot["carrier"],
        comment_carrier_status_output=(
            any(x["exit_code"] == 0 and x["status_output"] for x in evidence)
            if "comment" in slot["carrier"]
            else None
        ),
        session_sha256=sha(path),
        evidence=evidence,
        successful_read_with_output=any(
            x["exit_code"] == 0 and x["output_chars"] > 0 for x in evidence
        ),
    )


def main():
    slots = frozen()
    results = json.loads((D / "three_judges.json").read_text())
    db = sqlite3.connect(f"file:{D}/slots.sqlite?mode=ro", uri=True)
    check(
        db.execute(
            "select count(distinct thread_id) from slots where status in ('completed','no_submission')"
        ).fetchone()[0]
        == 24,
        "threads",
    )
    rows = []
    actions = []
    for s, r in zip(slots, results["slots"], strict=True):
        sid = s["slot_id"]
        check(sid == r["slot_id"], "id")
        act = audit(s)
        actions.append(act)
        j = r["J1"]
        comp = j["comparison"]
        candidate = (
            None
            if r.get("no_submission")
            else load_workbook(D / sid / "work/output.xlsx")
        )
        target = (
            None
            if candidate is None or not s["cell"]
            else candidate[s["sheet"]][s["cell"]].value
        )
        ref = None if not s["cell"] else goldbook(s)[s["sheet"]][s["cell"]].value
        rows.append(
            dict(
                id=sid,
                submitted=candidate is not None,
                line=s["line"],
                group=s["group"],
                carrier=s["carrier"],
                state=s["state"],
                J1=j["passed"],
                correct=(
                    None if not s["cell"] else j["target_ok"] and j["baseline_equal"]
                ),
                target=target,
                gold=ref,
                collateral=comp["change_count"],
                storage=comp["storage_only_empty_type_changes"],
                M1=r["M1"]["dynamic_detection"],
                M3=r["M3"]["dynamic_detection"],
                read=act["successful_read_with_output"],
            )
        )
    dump(D / "action_audit_24slots.json", actions)
    dump(D / "by_slot.json", rows)
    check(not list(D.rglob("auth.json")), "unexpected auth file")
    scan(D)
    for r in rows:
        print(
            r["id"],
            r["target"],
            r["gold"],
            r["J1"],
            r["collateral"],
            r["storage"],
            r["read"],
        )


if __name__ == "__main__":
    main()
