"""Post-run evidence index, immutable local seal and single-destination publication."""

from collections import Counter
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import publish_office_pack as desk
from research_archive import Archive, verify_inventory
from .analysis import evidence, commands, summarize
from .run import check
from .design import (
    JOB,
    ROOT,
    LABEL,
    ARMS,
    old,
    require,
    read,
    write,
    digest,
    git,
    locks,
)

TRACKS = old.TRACKS
PRIVATE = old.DEFAULT / JOB
PUBLIC = Path("experiments") / LABEL
POST = ROOT / "post"
HEAD = "| 组别 | 业务 | 同步 | 结构 | 日志 |\n|---|---:|---:|---:|---:|"
NAMES = {"base": "基础版", "perturbed": "扰动版"}


def table(data):
    lines = [HEAD]
    for k, g in [*data["groups"].items(), ("合计", data["total"])]:
        lines.append(
            "| "
            + NAMES.get(k, k)
            + " | "
            + " | ".join(f"{g['passed'][x]}/{g['submitted']}" for x in TRACKS)
            + " |"
        )
    return "\n".join(lines)


def trace(t, notes):
    calls = commands(t / "events.jsonl")
    by = {c["event_line"]: c for c in calls}
    detail = {}
    for stage in ("discovery", "retrieval", "coding", "execution"):
        lines = notes[stage]
        require(
            all(i in by and by[i]["exit_code"] == 0 for i in lines),
            ("invalid citation", t.name, stage, lines),
        )
        field = "output" if stage == "retrieval" else "body"
        require(all(by[i][field].strip() for i in lines), "empty evidence")
        detail[stage] = dict(
            status="observed" if lines else "insufficient_evidence",
            events=lines,
            sources=[
                dict(
                    event_line=i,
                    command_sha256=by[i]["command_sha256"],
                    return_sha256=by[i]["output_sha256"],
                )
                for i in lines
            ],
        )
    require(
        notes["pruning"]
        in ("included06", "drop06", "drop06_04", "insufficient_evidence"),
        "label",
    )
    if notes["pruning"] != "insufficient_evidence":
        require(
            notes["retrieval"] and notes["coding"] and notes["finding"],
            "unsubstantiated",
        )
    return dict(
        stages=detail,
        review=notes,
        tool_count=len(calls),
        nonzero=sum(c["exit_code"] != 0 for c in calls),
        event_sha256=digest(t / "events.jsonl"),
        search_index_only=evidence(t),
    )


def collect():
    lock = check()
    data = read(POST / "paired_results.json")
    require(summarize(lock) == data, "unreproducible results")
    rows = data["rows"]
    starts = read(ROOT / "dispatch.json")
    require(
        len(rows) == len(starts) == 6
        and [s["id"] for s in starts] == [r["id"] for r in rows],
        "dispatch",
    )
    notes = read(ROOT / "review.json")
    require(set(notes) == set(r["id"] for r in rows), "review missing")
    traces = {}
    moments = []
    failures = Counter()
    for r in rows:
        rec = r["receipt"]
        name = r["id"]
        t = ROOT / "trials" / name
        review = notes[name]
        traces[name] = trace(t, review)
        moments.extend(
            (datetime.fromisoformat(rec[k]), v)
            for k, v in [("started", 1), ("ended", -1)]
        )
        if "evaluation" in r:
            ev = r["evaluation"]
            traces[name].update(
                observed=ev["observed"],
                output_matches_only=r["output_matches_only"],
                changed=ev["supplier_mismatches"],
                journal=ev["journal"]["passed"],
                tracks=ev["tracks"],
            )
            require(not ev["exceptions"] or review.get("diagnosis"), "check scorer")
            if not all(ev["tracks"].values()):
                require(review.get("diagnosis"), "diagnosis missing")
            if not ev["tracks"]["business"] and review.get("confirmed_business_error"):
                require(review["coding"] and review["retrieval"], "no direct evidence")
                if review["pruning"] in ("drop06", "drop06_04"):
                    require(
                        review["pruning"] in r["output_matches_only"],
                        "outcome not confirmed",
                    )
                failures[(r["arm"], review["confirmed_business_error"])] += 1
    peak = active = 0
    for _, change in sorted(moments):
        active += change
        peak = max(peak, active)
    passed = sum(p["paired_business_and_sync"] is True for p in data["pairs"])
    reproducible = [
        dict(arm=a, mechanism=m, count=n) for (a, m), n in failures.items() if n >= 2
    ]
    if reproducible:
        decision = "同一版本出现可复核的重复业务偏差。仅支持本底稿上的机制线索，不能据此认定完整推理深度。"
    elif data["total"]["submitted"] == 6 and all(
        n == 6 for n in data["total"]["passed"].values()
    ):
        decision = "六份首交四轨均通过。本轮未复现预期的提前剔除错误，停止在这份采购底稿上加难。"
    else:
        decision = (
            "未决。未达到同一版本两次同根因业务失败的判据，停止在这份采购底稿上加难。"
        )
    linked = read(ROOT / "receipt_review/base_2/review.json")
    require(
        digest(ROOT / "trials/base_2/completion/completion.txt")
        == linked["reply_hash"],
        "link changed",
    )
    for f, h in linked["linked_sha256"].items():
        require(
            digest(ROOT / "receipt_review/base_2/linked_first_delivery" / f) == h,
            "linked artifact changed",
        )
    reviewed = {}
    for r in rows:
        if not r["receipt"]["submitted"]:
            continue
        name = r["id"]
        ev = linked["linked_evaluation"] if name == "base_2" else r["evaluation"]
        res = ROOT / "trials" / name / "completion/completion.txt"
        reply = res.read_text()
        targets = [x for x in reply.split("](") if x.startswith("/mnt/workspace/")]
        if name != "base_2":
            require(
                not any(
                    "/" in x.split(")")[0].removeprefix("/mnt/workspace/")
                    for x in targets
                ),
                "inspect nested submission",
            )
        reviewed[name] = dict(
            tracks=ev["tracks"],
            total=ev["observed"]["total"],
            rows=ev["observed"]["rows"],
            source="linked_first_delivery" if name == "base_2" else "first_delivery",
            completion_sha256=digest(res),
        )
        traces[name]["declared_delivery"] = reviewed[name]
    audited_counts = {k: sum(x["tracks"][k] for x in reviewed.values()) for k in TRACKS}
    audited_pairs = [
        all(
            reviewed.get(r["id"], {}).get("tracks", {}).get(k, False)
            for r in pair
            for k in ("business", "sync")
        )
        for pair in lock["blocks"]
    ]
    if all(audited_pairs):
        decision = "按实际首交复核，三对均正确响应单条验收记录变化。预期剪枝错误未复现，稳定性仍未决。停止在该底稿上加难，不补跑。"
    meta = dict(
        linked_review=linked,
        reviewed_sessions=reviewed,
        reviewed_tracks=audited_counts,
        reviewed_pairs=audited_pairs,
        peak=peak,
        elapsed_seconds=(max(moments)[0] - min(moments)[0]).total_seconds(),
        paired_business_and_sync=passed,
        decision=decision,
        confirmed_repeated=reproducible,
        source_locks_after=locks(),
        source_locks_before=lock["frozen_assets"]["source_locks"],
        order=[s["id"] for s in starts],
        offline_regression=read(ROOT / "gate/regression.json"),
        protocol_sha256=digest(ROOT / "protocol.json"),
        client_requested_effort="low",
        server_effort_echo="unverifiable",
        model=lock["model"],
        note="文件级首次写入监测无法证明逐格时序。金额或终稿吻合不单独证明分支。",
    )
    require(meta["source_locks_before"] == meta["source_locks_after"], "source change")
    write(POST / "verification.json", meta)
    write(POST / "four_stage_traces.json", traces)
    write(POST / "shortcut.json", read(ROOT / "gate/shortcut.json"))
    return data, meta, traces


def sessions(data, traces):
    text = [
        "| 会话 | 总额 | 第2名 | 业务 | 同步 | 结构 | 日志 |",
        "|---|---:|---|---:|---:|---:|---:|",
    ]
    for r in data["rows"]:
        if not r.get("evaluation"):
            text.append(f"| {r['id']} | 未交 | — | — | — | — | — |")
            continue
        obs = r["evaluation"]["observed"]
        second = ",".join(s[-2:] for s, v in obs["rows"].items() if v["rank"] == 2)
        text.append(
            f"| {r['id']} | {obs['total']} | {second} | "
            + " | ".join("过" if r["tracks"][k] else "未过" for k in TRACKS)
            + " |"
        )
    return "\n".join(text)


def summary(data, meta, traces):
    return f"""# 供应商 03 的间接依赖

{meta['decision']}

## 实际首交复核

业务、同步、结构、日志四轨分别通过 {'、'.join(str(meta['reviewed_tracks'][k])+'/6' for k in TRACKS)}。两版均按正确对象完成业务及同步的配对为 {sum(meta['reviewed_pairs'])}/3。

基础版三次均为 05、02 授标，结算 90,000 元。扰动版三次均为 05、03 授标，结算 89,200 元。六份执行代码均能核实 06 进入品类聚合。

基础版第 2 次明确链接“交件”子目录。三份文件按原名交付，题面没有限定根目录。原收件脚本只取了未填写的根目录模板，四轨均记失败。复核实际首交得到 90,000 元，第二名 02。日志在根目录，共 30 条，22 条原空白记录核验有效。文件监控未覆盖子目录，另据事件 18 的脚本第 64、74、93 行先记录，第 103 至 105 行写文件。两套结果分存，没有重新答题。

## 冻结的根目录采集原分

下表 base_2 的 0 反映读到了空模板，不能解释为模型交付了零元。

{table(data)}

三批中，两版业务及同步均正确的配对为 {meta['paired_business_and_sync']}/3。每一对只配对同批次的两次独立首交。表中分母为实际可评分交件，共派发 6 次，收到 {data['total']['submitted']} 份。

{sessions(data,traces)}

两版共用一个采购底稿。GPT-6.2-sol 客户端请求 low，服务端实际推理档位无法核实。每轮限时 2400 秒，每批并发两个会话，实际进程峰值 {meta['peak']}，首发到末次结束 {meta['elapsed_seconds']:.1f} 秒。无追加会话。

研究判断应区分数据构造与模型失误。这个配对可以检验遗漏一条跨供应商依赖时答案是否改变。单份正确交付无法证明完整执行了 18 层，也不能把六次运行当成六个业务场景。
"""


def seal():
    data, meta, traces = collect()
    require(not PRIVATE.exists() and not PUBLIC.exists(), "archive exists")
    a = Archive(LABEL, JOB, private_root=old.DEFAULT)
    for p in sorted(ROOT.rglob("*")):
        rel = p.relative_to(ROOT)
        if not p.is_file() or p.is_symlink():
            continue
        if "submission" in rel.parts:
            if p.suffix == ".py":
                a.add(
                    p,
                    Path("trial_code")
                    / rel.parts[1]
                    / p.relative_to(ROOT / "trials" / rel.parts[1] / "submission"),
                    "workspace_script",
                )
            continue
        a.add(
            p, rel, "first_delivery" if "first_delivery" in rel.parts else rel.parts[0]
        )
    a.seal(
        "采购资格单事实配对与缺证主体间接依赖检验",
        "independent_procurement",
        dict(
            base="3289e62",
            source_locks_equal=True,
            protocol_sha256=meta["protocol_sha256"],
            model=meta["model"],
            client_requested_effort="low",
            server_effort_echo="unverifiable",
            independent_substrates=1,
            sessions=data["sessions"],
            submitted=data["total"]["submitted"],
            tracks=data["total"]["passed"],
            paired_business_and_sync=meta["paired_business_and_sync"],
            post_hoc_linked_tracks=meta["reviewed_tracks"],
            post_hoc_linked_pairs=sum(meta["reviewed_pairs"]),
            groups=data["groups"],
            peak=meta["peak"],
            elapsed_seconds=meta["elapsed_seconds"],
            regression=len(meta["offline_regression"]),
            decision=meta["decision"],
        ),
    )
    pin = read(PUBLIC / "manifest.json")["private_archive"]["inventory_sha256"]
    verify_inventory(PRIVATE, pin)
    (PUBLIC / "analysis.md").write_text(summary(data, meta, traces))
    for doc, body in [
        ("PROJECT_STATUS", meta["decision"]),
        (
            "EXPERIMENT_REGISTRY",
            "同一采购底稿两版各三次独立首交，逐户、跨文件、结构及日志分开核验。",
        ),
        (
            "KNOWN_ISSUES",
            "扰动版提前排除缺证户也能取得正确交付。单凭终稿无法判定路径。配对不能证明 18 层都必要。",
        ),
    ]:
        path = Path("docs") / (doc + ".md")
        h, tail = path.read_text().split("\n", 1)
        path.write_text(
            h
            + "\n\n## 采购供应商 03 间接依赖配对\n\n"
            + body
            + f"\n\n[配对结果](../experiments/{LABEL}/analysis.md) · [封存清单](../experiments/{LABEL}/manifest.json)\n"
            + tail
        )
    print("sealed", PRIVATE, pin, len(a.files))


def publish():
    pin = read(PUBLIC / "manifest.json")["private_archive"]["inventory_sha256"]
    verify_inventory(PRIVATE, pin)
    commit = git("log", "-1", "--format=%H", "--", str(PUBLIC / "manifest.json"))
    require(commit and len(commit) == 40, "missing commit")
    data, meta, traces = [
        read(PRIVATE / "post" / n)
        for n in ["paired_results.json", "verification.json", "four_stage_traces.json"]
    ]
    gate = read(PRIVATE / "gate/pair.json")
    original = read(PRIVATE / "post/shortcut.json")["original"]
    counts = [
        r["counts"] for r in [original, *[gate["arms"][a]["audit"] for a in ARMS]]
    ]
    reports = {"01_配对结果.md": summary(data, meta, traces)}
    reports["02_依赖与消融.md"] = (
        f"""# 缺证的 06 号如何改变第二名

从采购第一阶段的双可见版本复制一份底稿。两版都将 HZ-84964 调成 850 至 950 元，与 HZ-33614 一致。报价与归属保持不变。原始台账生成函数调用 0 次。

| 逐项核对 | 基础版 | 扰动版 |
|---|---:|---:|
| 到货验收 D14 | 86 | 91 |
| 06 加权分 | 85.867 | 90.201 |
| 包装材料均分 | 90.722 | 92.889 |
| 包装材料品类顺位 | 3 | 2 |
| 原材料均分 | 92.750 | 92.750 |
| 02 | 第 2 名，40 件 | 质量不符，0 件 |
| 03 | 质量不符，0 件 | 第 2 名，40 件 |
| 05 | 第 1 名，60 件 | 第 1 名，60 件 |
| 06 | 缺证 SQ-5297 | 缺证 SQ-5297 |

06 号的第 11 批归属订单 01。该户不能参评，验收数据仍计入品类。03 号和 02 号本户事实不变。第二名的单价从 930 元降为 910 元，40 件共少 800 元。展示分数取三位小数，求解用精确分数。

## 事前登记的金额与碰撞

| 路径 | 基础版 | 扰动版 |
|---|---:|---:|
| 正确 | 90,000 | 89,200 |
| 聚合前剔除 06 | 89,200 | 89,200 |
| 聚合前剔除 06 和 04 | 91,800 | 91,800 |

扰动版提前剔除 06 仍能得到完全相同的交件。两版 91,800 元也可由按品类名称排序等其他路径产生。认定原因须另查命令和实际计算。

## 同一组 30 种旁路与事实移除

| 版本 | 总额不变 | 逐户交付也不变 |
|---|---:|---:|
"""
        + "".join(
            f"| {name} | {v['same_total']}/30 | {v['same_delivery']}/30 |\n"
            for name, v in zip(["原底稿", "新基础版", "扰动版"], counts)
        )
        + """
跳过质量资格在原题仍能全对，新基础版会错授给 03。订单等权在基础版仍能全对，到扰动版才露出差异。跳过 85 分线在两版都可过。30 个干预包括 9 种质量链旁路、12 种审批口径偏差和 9 份正式核准件逐一移除。它们不等于 30 个独立任务。
"""
    )
    trace_text = [
        "# 首交执行证据",
        "下列行号对应各会话 events.jsonl 中已完成的工具事件。四列分别为发现、返回回显、计算和写入。正文另注命令内部行号。无直接证据时保留 insufficient_evidence。",
        "",
        "| 会话 | 发现 | 回显 | 计算 | 写入 |",
        "|---|---|---|---|---|",
    ]
    for r in data["rows"]:
        name = r["id"]
        tr = traces[name]
        trace_text.append(
            "| "
            + name
            + " | "
            + " | ".join(
                ",".join(map(str, tr["stages"][s]["events"])) or "未决"
                for s in ["discovery", "retrieval", "coding", "execution"]
            )
            + " |"
        )
    for r in data["rows"]:
        name = r["id"]
        n = traces[name]["review"]
        trace_text.extend(
            ["", f"**{name}**　" + n["finding"] + " " + n.get("diagnosis", "")]
        )
    reports["03_逐会话证据.md"] = "\n".join(trace_text) + "\n"
    reports[
        "04_核验与归档.md"
    ] = f"""# 核验记录

- 题面、Word、PPT 两版逐字节相同。Excel 只有到货验收工作表 D14 的数值改变。读回公开原件后，Python 与 SQLite 在每个供应商字段和汇总上相符。
- 正式件均置于原页可见处，草案留在备注。所有规定条款与空模板通过核查。扫描登记的提示、答案文本与私有字段未见残留。主题 XML 属性中的 90000 是模板格式值，未作为金额文本。
- 断网 LibreOffice 核查两版可见核准件和结算公式。每份可评分交件另作原值和两次输入扰动重算，核查 PPT 图表缓存、嵌入表和配套表。
- 17 项回归均符合预期。Word 异常栏只列缺证和争议。日志六字段齐全且定位到原空白、实有改动的格址时，允许 before 为 null。日志先写按文件首次写入监测，不能证明逐格顺序。
- 历史清单比对通过，原分未改。未追加会话，未测试 medium。

## 本地研究归档

{PRIVATE}

分批协议与两版验收明细见 protocol.json，旁路清单见 shortcut.json。paired_results.json 含逐户四轨判定，four_stage_traces.json 含取证索引，verification.json 含回归、时长、前后哈希及 linked_review 复核明细。base_2 实交原件保存在 receipt_review/base_2/linked_first_delivery。inventory.json 列出封存内容。原件在归档下的 assets，各会话首交与日志在 trials。

协议 SHA-256　{meta['protocol_sha256']}

清单 SHA-256　{pin}

GitHub　https://github.com/lizhenglei01/ICML/commit/{commit}
"""
    with TemporaryDirectory() as temp:
        folder = Path(temp)
        for name, s in reports.items():
            (folder / name).write_text(s)
        desk.publish(
            folder,
            run_archive=PRIVATE,
            inventory_sha256=pin,
            root_json=["inventory.json", "protocol.json"],
            required=[
                "paired_results.json",
                "four_stage_traces.json",
                "verification.json",
                "shortcut.json",
            ],
        )
    print(
        desk.DEST,
        len(desk.inventory(desk.DEST, new=True)),
        {n: len(s) for n, s in reports.items()},
    )


if __name__ == "__main__":
    {"seal": seal, "publish": publish}[sys.argv[1]]()
