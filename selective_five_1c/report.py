"""Read sealed outputs and publish a compact report with exact audit files."""

import sys
from tempfile import TemporaryDirectory
from publish_office_pack import DEST, publish
from .anchor import STORE, PUBLIC, git, read, check, digest, verify_inventory, Path


def reports(commit):
    audit = read(STORE / "post/identifiability_audit.json")
    io = read(STORE / "post/journal_regression.json")
    kinds = {
        "early": "正确先记",
        "late": "仅 PPT 迟记",
        "atomic": "先记后原子替换",
        "all_late": "全部迟记",
        "missing": "日志缺失",
    }
    table = []
    for c, title in kinds.items():
        b = io["comparison"]["burst"][c]
        s = io["comparison"]["step"][c]
        table.append(
            f"|{title}|{'通过' if b['expected_pass'] else '拦截'}|{b['old']['accurate']}/5|{b['new']['accurate']}/5|{s['new']['accurate']}/5|"
        )
    controls = io["controls"]
    check(
        controls["equivalent"]["passed"] == 40
        and sum(r["passed"] for r in controls.values()) == 85,
        "counts",
    )
    checks = read(STORE / "post/freeze_check.json")
    prev = audit["prior_comparators"]
    methods = {
        "no_rank": "不排名",
        "individual_rank": "按个体排名",
        "reserve_slot": "机械预留",
        "reserve_slot_proper_rank": "正确排名后机械预留",
        "prefer_grant": "优先核定",
        "one_missing_at_once": "逐证单独补齐",
        "qualifiers_only_mean": "只用合格对象算均值",
        "frozen_competitors": "固定竞争对象",
    }
    lines = [
        f"|{title}|{prev[m]['tasks']}/40|{prev[m]['pairs']}/20|"
        for m, title in methods.items()
    ]
    hashes = [
        f"- {f.name}  \n  `{digest(f)}`"
        for f in [
            STORE / "inventory.json",
            STORE / "protocol.json",
            STORE / "source/selective_five_1c/monitor.py",
            *sorted((STORE / "post").glob("*.json")),
        ]
    ]
    return {
        "01_日志竞态与回归.md": f"""# 五主题 Stage 1c · 日志时序

本轮只做离线回归，答题调用 0 次。修复连续写入时 PPT 迟记被放过的问题。20 对题原稿与真值冻结，盲测未启动。

表内为判定正确次数，分母是五个主题各一次。两个监测器观察同一批写入。连续模式在写入全部结束后才读取事件队列。

|写入方式|应判|连续原版|连续新版|逐次新版|
|---|---|---:|---:|---:|
{chr(10).join(table)}

旧版逐次采集 25/25。连续模式下旧版 20/25，新版 25/25。全迟记时旧版虽拦住整份，却把后两份文件的迟记算作及时。新版还核验了全部 150 个文件级判断。

旧版消费早期事件时能读到后追加的文字。新版只跟踪日志路径，将实际写入字节、偏移、前缀哈希及关闭事件绑定，按队列顺序与各文件首次改写或原子迁入比较。终态文件只用于核验重建结果。

## 只回归日志轨

- 原生故障件 60/60 判定符合预期。15 份日志有错，迟记、缺字段、非空处虚报空值各 5 份。其余 45 份故障在其他轨，日志放行。
- 等价交件 40/40 放行，误拒 0。重放的交件和日志均与原件逐字节一致。
- 6 项证据缺失或不完整控制均返回 timing_undetermined，日志总判定留空，其余三轨原样保留。完整监测下确实没有日志则判缺失。

适用范围为 Linux 下可追踪的独占写入进程树及已知交件目录。若日志被替换、采集丢失或跨首写缓冲无法定序，保留未决。真实答题环境尚未验证。

详见 [完整日志回归](journal_regression.json)。
""",
        "02_可识别性边界.md": f"""# 哪些错误能从终稿看出来

本次事后复核比较逐对象三态、数值、上报编号及总额。每一条新策略均匹配 40/40 题、20/20 对、240/240 个对象（含保护对象）。未触发策略的题按原规则计算。匹配数不代表模型成绩。

## 两个分支缺少反例

- 同权互斥就暂停当事人。15 题触发，15 题的当事人确实都需暂停。缺少互斥存在但当事人结论确定的情形。
- 缺证只重算当事人，其他对象固定在双驳回状态。10 题触发，其他对象均未翻转。G4 的同权冲突没有覆盖该缺证分支。

## 已验证内部差异，终稿仍相同

双人联审错用 OR。在 10 道缺证题的 40 种联合状态中，有 20 种核定结果不同，其中 5 题共 10 种状态的业务数值发生改变。

|酒店 G3 扰动版 H819|00|01|10|11|终稿|
|---|---:|---:|---:|---:|---|
|两份均核定|0|0|0|51|暂停|
|任一份核定|0|51|51|51|暂停|

两种算法可达的结果集合均为 0 和 51，终稿均上报 Q3657、Q7319。不能凭满分推断模型掌握了以上三条内部规则。

## 终稿能识别的错误实现

下表沿用 1b 已封存的离线对照，展示错误实现仍能匹配的数量。每种至少有一题暴露差异。

|错误策略|题目匹配|配对匹配|
|---|---:|---:|
{chr(10).join(lines)}

详见 [逐题逐状态审计](identifiability_audit.json)。
""",
        "03_封存与校验.md": f"""# Stage 1c 封存记录

- 提交 {commit}
- 题库锚点 {checks['stage_1b']}
- 初版 {checks['original_commit']}
- 40 份原稿共 160 个公开文件、40 份图和 40 份真值均未改动。双路径核算一致。
- 初版 1,673 条、1b 版 1,941 条及复核清单 7 条全部验过。另核 17 份历史清单共 7,614 条，前后一致。原协议、评分器及成绩只读。
- 新版独立归档 {STORE}
- 本轮没有答题会话。协议继承的分批顺序仅供待审，未获放行不得启动。

## SHA-256

{chr(10).join(hashes)}

[冻结核验](freeze_check.json) · [协议](protocol.json) · [清单](inventory.json)
""",
    }


def main(mode):
    pin = read(PUBLIC / "manifest.json")["private_archive"]["inventory_sha256"]
    verify_inventory(STORE, pin)
    if mode == "summary":
        md = reports("见本目录 manifest.json 对应的 Git 记录")
        (PUBLIC / "analysis.md").write_text(
            "\n".join(md.values())
            .replace(
                "详见 [完整日志回归](journal_regression.json)。",
                "详见本地封存的 journal_regression.json。",
            )
            .replace(
                "详见 [逐题逐状态审计](identifiability_audit.json)。",
                "详见本地封存的 identifiability_audit.json。",
            )
            .split("[冻结核验]")[0]
            .replace(str(STORE), STORE.name)
            .rstrip()
            + "\n"
        )
        return
    check(mode == "desktop", "mode")
    commit = git("log", "-1", "--format=%H", "--", str(PUBLIC / "manifest.json"))
    check(len(commit) == 40, "commit")
    docs = reports(commit)
    names = [
        "identifiability_audit.json",
        "journal_regression.json",
        "freeze_check.json",
    ]
    roots = ["inventory.json", "protocol.json"]
    with TemporaryDirectory() as tmp:
        for k, s in docs.items():
            check(len(s) <= 2500, k)
            (Path(tmp) / k).write_text(s)
        publish(
            Path(tmp),
            run_archive=STORE,
            required=names,
            root_json=roots,
            inventory_sha256=pin,
        )
    check(
        {p.name for p in DEST.iterdir()} == set(docs) | set(names) | set(roots), "flat"
    )
    for k in names + roots:
        check(
            digest(DEST / k) == digest((STORE if k in roots else STORE / "post") / k), k
        )
    for k, s in docs.items():
        check((DEST / k).read_text() == s, k)
    print(DEST, commit, [(p.name, p.stat().st_size) for p in sorted(DEST.iterdir())])


if __name__ == "__main__":
    main(sys.argv[1])
