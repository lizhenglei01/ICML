"""Offline scoring of immutable files only. Select the path before evaluating content."""

import re, json, traceback
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from urllib.parse import unquote
from selective_five.grade import score, TRACKS
from selective_five.office import readback
from selective_five.model import scope, GO, HOLD, NO
from selective_five_1c.monitor import overlay, UNKNOWN
from repeat_evidence import commands
from .env import (
    ROOT,
    FROZEN,
    PLAN,
    read,
    write,
    digest,
    check,
    FILES,
    LOG,
    XLS,
    load_workbook,
)
from .run import hashes


def select(t, r):
    first = t / "first_delivery"
    options = {}
    for f in first.rglob(XLS):
        p = f.parent
        if p.is_symlink() or any(
            (p / k).is_symlink() or not (p / k).is_file() for k in FILES
        ):
            continue
        options[str(p.relative_to(first))] = [
            k for k in FILES if digest(p / k) != r["public_sha256"][k]
        ]
    answer = t / "completion/completion.txt"
    text = unquote(answer.read_text(errors="replace")) if answer.exists() else ""
    paths = [
        k
        for k in options
        if all(
            ("/mnt/workspace/" + ("" if k == "." else k + "/") + f) in text
            for f in FILES
        )
    ]
    modified = [p for p, v in options.items() if v]
    choice = (
        paths[0]
        if len(paths) == 1
        else modified[0] if not paths and len(modified) == 1 else None
    )
    return dict(
        options=options,
        explicit_links=paths,
        selected=choice,
        method=(
            "linked" if len(paths) == 1 else "unique_changed" if choice else "pending"
        ),
        reply_sha256=digest(answer) if answer.exists() else None,
    )


def evaluate(t, r, choice, truth):
    root = t / "first_delivery"
    src = FROZEN / "cases" / r["private_key"] / "public"
    if choice is None:
        return dict(status="pending_path", tracks={k: None for k in TRACKS})
    p = root / choice
    if not all(
        (p / k).is_file() and not (p / k).is_symlink() for k in FILES
    ) or not any(digest(p / k) != r["public_sha256"][k] for k in FILES):
        return dict(status="missing_or_template", tracks={k: None for k in TRACKS})
    timing = read(t / "timing.json")
    if choice != ".":
        timing = dict(
            status=UNKNOWN,
            log_before_first_write=dict.fromkeys(FILES),
            queue_overflow=False,
            reason="unwatched subdirectory",
        )
    try:
        g = score(
            src,
            root,
            truth,
            timing,
            choice,
            proof=t / ("recalc_root" if choice == "." else "recalc_declared"),
        )
        log = p / LOG if (p / LOG).exists() else root / LOG
        g = overlay(
            g,
            log,
            load_workbook(src / XLS).active,
            load_workbook(p / XLS).active,
            timing,
        )
        return dict(
            status="graded", tracks={k: g[k]["passed"] for k in TRACKS}, detail=g
        )
    except Exception:
        return dict(
            status="review_needed",
            traceback=traceback.format_exc(),
            tracks={k: None for k in TRACKS},
        )


def proof(t, d, review, sel):
    calls = commands(t / "events.jsonl")
    ids = [r[0] for r in d["rows"]]
    codes = [r[0] for r in d["claims"]]

    def cite(field, pattern, allow_failed=False):
        refs = []
        for c in calls:
            if c["exit_code"] != 0 and not allow_failed:
                continue
            for i, s in enumerate(c[field].splitlines(), 1):
                m = re.search(pattern, s, re.I)
                if not m:
                    continue
                refs.append(
                    dict(
                        event_line=c["event_line"],
                        field=field,
                        line=i,
                        quote=s[max(0, m.start() - 80) : m.end() + 100],
                        exit_code=c["exit_code"],
                    )
                )
        return refs or "insufficient_evidence"

    discovery = {f: cite("body", re.escape(f), True) for f in FILES}
    # Literal business clauses and independent identifiers in tool OUTPUT only.
    echo = {
        k: cite("output", pattern)
        for k, pattern in dict(
            priority="权限数字较大者优先",
            pending="仅双核定认可调整",
            sensitivity="执行资格或执行数无法确定",
            rank="名次为严格领先者数量加一",
            **{x: x for x in codes + ids}
        ).items()
    }
    coding = dict(
        decision_lines=cite("body", r"正常执行|暂停待决|确定不通过|核定|驳回|待补"),
        arithmetic_candidates=cite(
            "body",
            r"\b(?:sorted|sum|mean|rank|product|Fraction|combinations)\s*\(|>=\s*(?:85|30000)|\b(?:grant|approved|scores|qualif\w*|worlds)\s*=",
        ),
        policy_interpretation="insufficient_evidence",
    )
    execution = dict(
        write_commands=cite(
            "body",
            r"\.save\(|\.write_bytes\(|\.writestr\(|os\.replace\(|\.replace\(.*(?:xlsx|docx|pptx)|shutil\.copy",
        ),
        script_launch=cite("body", r"\bpython[\d.]*\s+[^;\s]*\.py"),
        selected=sel["selected"],
        reported=review.get("detail", {}).get("business", {}).get("rows"),
    )
    if sel["selected"] is not None:
        log = t / "first_delivery" / sel["selected"] / LOG
        if not log.exists():
            log = t / "first_delivery" / LOG
        if log.is_file() and not log.is_symlink():
            execution["journal_lines"] = [
                dict(line=n, quote=s[:350])
                for n, s in enumerate(log.read_text(errors="replace").splitlines(), 1)
            ]
    return dict(
        discovery=discovery,
        echo=echo,
        coding=coding,
        execution=execution,
        rule="Line numbers are 1-based within events.jsonl, then shell body or returned output. Command matches are locators only, not proof of execution of a branch. No inference of a unique algorithm.",
        cause="insufficient_evidence",
    )


def grade(r):
    t = ROOT / "trials" / r["task"]
    if not (t / "timing.json").exists() or (t / "evaluation.json").exists():
        return
    receipt = read(t / "receipt.json")
    check(hashes(t / "first_delivery") == receipt["files"], "receipt")
    case = FROZEN / "cases" / r["private_key"]
    truth = read(case / "private/expected.json")
    d = readback(case / "public")
    sel = select(t, r)
    if not receipt["completed"]:
        raw = review = dict(status="interrupted", tracks={k: None for k in TRACKS})
    else:
        raw = evaluate(t, r, ".", truth)
        review = (
            raw if sel["selected"] == "." else evaluate(t, r, sel["selected"], truth)
        )
    evidence = proof(t, d, review, sel)
    write(t / "evidence.json", evidence)
    protected = [x[0] for x in d["rows"] if x[1] == "已结"]
    ev = dict(
        task=r["task"],
        configuration=r["configuration"],
        key=r["private_key"],
        selection=sel,
        raw_root=raw,
        reviewed=review,
        truth=truth["rows"],
        direct=d["claims"][0][1],
        scope=scope(d, truth),
        protected=protected,
        evidence_sha256=digest(t / "evidence.json"),
    )
    check(hashes(t / "first_delivery") == receipt["files"], "drift")
    write(t / "evaluation.json", ev)
    print(r["task"], sel["selected"], review["status"], review["tracks"], flush=True)


def run():
    with ProcessPoolExecutor(3) as pool:
        list(pool.map(grade, [r for b in PLAN for r in b]))


if __name__ == "__main__":
    run()
