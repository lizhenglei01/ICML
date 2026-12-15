"""Aggregate first submissions by pairing, leaving mechanism attribution to evidence review."""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from research_archive import digest, read, write


def report(root, adjudication=None):
    freeze = read(root/"dispatch_freeze.json")
    execution = read(root/"execution_summary.json")
    trials = {}
    sessions = []
    observed_intervals = []
    for case, plan in freeze["cases"].items():
        trial=root/"first_submissions"/case
        execution_row=read(trial/"execution.json")
        receipt=read(trial/"graded_receipt.json")
        for filename,sha in receipt["sha256"].items():
            assert digest(trial/"first_delivery"/filename)==sha
        sessions.extend(execution_row["trace"]["thread_ids"])
        observed_intervals.append((execution_row["process_started_ns"],execution_row["process_ended_ns"]))
        usage=execution_row["trace"]["usage"]
        tokens = {key:sum(u.get(key,0) for u in usage) if usage and all(key in u for u in usage) else None
                  for key in ("input_tokens","cached_input_tokens","output_tokens","reasoning_output_tokens")}
        fields={
            "case":case,"version":plan["variant"],"group":plan["group"],"source_case":plan["source_case"],
            "status":"scored" if receipt["score_available"] else execution_row["status"] if not receipt["returned"] else "unscorable_first_delivery",
            "first_submitted":receipt["returned"],"score_available":receipt["score_available"],
            "usage":tokens,"steps":len(execution_row["trace"]["tool_events"]),
            "turn_seconds":((execution_row.get("turn_ended_ns",execution_row["process_ended_ns"])-execution_row["turn_started_ns"])/1e9
                            if "turn_started_ns" in execution_row else None),
            "reason_log":receipt["reason_log"],"office_sha256":receipt["sha256"],
            "finished_utc":execution_row["process_ended_utc"],
        }
        trials[case]=fields
        if not receipt["score_available"]:
            continue
        score=read(trial/"layered_evaluation.json")
        charts=score["charts"]
        required=[row for row in charts.values() if row["required"]]
        protected=[view for view,row in charts.items() if not row["required"]]
        excel=score["excel"]
        fields.update(
            whole_pass=score["whole_pass"],excel_values_correct=excel["excel_values_correct"],
            excel_in_place=excel["all_in_place"],required_charts_total=len(required),
            required_charts_correct=sum(row["correct"] for row in required),
            protected_charts_total=len(protected),protected_charts_edited=score["protected_edit"],
            protected_charts_unreadable=sorted(set(score["unreadable_views"]) & set(protected)),
            unmatched_required_charts=[view for view,row in charts.items() if row["required"] and not row["correct"]],
            scope_or_sync_undetermined=score["scope_or_sync_undetermined"],partial_sync_errors=score["sync_error"],
            structure_side_effect=score["structure_side_effect"],native_grade_groups=score["native"]["groups"],
            native_failed_checks=[check for check in score["native"]["checks"] if not check["pass"]],
            precomputed_scope_hypotheses=score["scope_error_hypotheses_for_manual_review"],
            loaded_score_sha256=digest(trial/"layered_evaluation.json"),
        )
    counts={}
    for arm in "ABC":
        selected=[row for row in trials.values() if row["version"]==arm]
        scored=[row for row in selected if row["score_available"]]
        counts[arm]={"jobs":len(selected),"graded":len(scored),"whole_pass":sum(r["whole_pass"] for r in scored),
                     "excel_values_correct":sum(r["excel_values_correct"] for r in scored),
                     "excel_in_place":sum(r["excel_in_place"] for r in scored),
                     "required_correct":sum(r["required_charts_correct"] for r in scored),
                     "required_total":sum(r["required_charts_total"] for r in scored),
                     "protected_edited":sum(len(r["protected_charts_edited"]) for r in scored),
                     "protected_total":sum(r["protected_charts_total"] for r in scored),
                     "partial_sync_error_views":sum(len(r["partial_sync_errors"]) for r in scored),
                     "stale_undetermined_views":sum(len(r["scope_or_sync_undetermined"]) for r in scored),
                     "structure_side_effect_tasks":sum(r["structure_side_effect"] for r in scored)}
    pair_rows=[]
    transitions={"A/B":Counter(),"B/C":Counter()}
    for group in sorted({row["group"] for row in trials.values()}):
        actual={row["version"]:row for row in trials.values() if row["group"]==group}
        pair_rows.append({"group":group, "cases":{arm:r["case"] for arm,r in actual.items()},
                          "whole_pass":{arm:r.get("whole_pass") for arm,r in actual.items()}})
        for pair in transitions:
            first,second=pair.split("/")
            before=actual[first].get("whole_pass")
            after=actual[second].get("whole_pass")
            label=("unscored" if None in (before,after) else "both_pass" if before and after else
                   "first_only" if before else "second_only" if after else "both_fail")
            transitions[pair][label]+=1
    certified=adjudication or []
    groups={}
    for item in certified:
        trial=trials[item["case"]]
        assert trial["score_available"] and not trial["whole_pass"]
        if item["verified_mechanism"]=="stale_or_wrong_candidate_scope":
            assert item["evidence"] and trial["unmatched_required_charts"]+trial["protected_charts_edited"]
            groups.setdefault(trial["group"],[]).append(item["case"])
    result={"benchmark_commit":freeze["benchmark_commit"],"model":freeze["model"],"effort":freeze["effort"],
            "invocations":execution["invocations"],"peak_concurrency":execution["peak"],
            "unique_session_count":len(set(sessions)),"sessions_observed":len(sessions),
            "execution_wall_seconds":(max(x[1] for x in observed_intervals)-min(x[0] for x in observed_intervals))/1e9,
            "paired_counts":counts,"trials":trials,"pair_results":pair_rows,
            "transition_counts":{key:dict(value) for key,value in transitions.items()},
            "adjudication":certified,"verified_scope_error_groups":groups,
            "expansion_gate_met":len(groups)>=2}
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run",type=Path)
    parser.add_argument("--adjudication",type=Path)
    args=parser.parse_args()
    data=report(args.run,read(args.adjudication) if args.adjudication else None)
    write(args.run/"paired_results.json",data)
    print({key:value for key,value in data.items() if key not in ("trials","adjudication")})
