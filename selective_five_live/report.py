from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from publish_office_pack import publish, DEST as DESK
from .archive import DEST, INDEX, verify_inventory
from .env import read, git, digest, check, RUN
from .stats import STATES, TRACKS, HOLD


def fmt(c):
    return (
        f"{c['passed']}/{c['n']}"
        if not c["undetermined"]
        else f"{c['passed']}过 {c['failed']}错 {c['undetermined']}未决"
    )


def doc(commit):
    x = read(DEST / "post/results.json")
    groups = x["groups"]["reviewed"]
    a = groups["all"]
    checks = read(DEST / "post/controls.json")
    direct = read(DEST / "post/timing_evidence.json")
    rows = x["rows"]
    edges = read(DEST / "post/four_stages.json")
    coverage = sum(
        all(v != "insufficient_evidence" for v in r["echo"].values())
        for r in edges.values()
    )
    paired = "\n".join(
        "|" + g + "|" + "|".join(fmt(v["pairs"][k]) for k in TRACKS) + "|"
        for g, v in groups.items()
    )
    matrix = "\n".join(
        "|"
        + s
        + "|"
        + "|".join(str(a["actual_rows_predicted_columns"][s][p]) for p in STATES)
        + "|"
        for s in STATES
    )
    protected = a["protected_error_rate"]
    equal = sum(r["raw_root"] == r["reviewed"] for r in rows)
    h = a["metrics"][HOLD]
    g4 = a["g4_reachable_excluding_direct"]
    raw = x["groups"]["raw_root"]["all"]
    extra = a["supplementary_journal"]
    issues = "\n".join(
        f"- {k} {v['supplement'].get('reason','日志内容未通过，见逐项记录')}"
        for k, v in direct.items()
        if v["supplement"]["diagnostic"] is not True
    )
    diffs = "\n".join(
        f"- {r['task']} {r['key']} {r['reviewed']['tracks']}"
        for r in rows
        if any(r["reviewed"]["tracks"][k] is not True for k in TRACKS[:3])
    )
    return {
        "01_盲测与配对成绩.md": f"""# 五主题首交结果

5 个主题、20 对、40 次独立会话。模型 gpt-6.2-sol，客户端 low 核验 {x['client_verified']}/40，服务端实际档位无法核实。5 批每批 8 题，客户端进程峰值 {x['peak_client_processes']}，耗时 {x['duration_seconds']:.1f} 秒。完成 {x['completed']} 次，重试 0 次。

|同一对两版均通过|业务|同步|结构|日志原判|
|---|---:|---:|---:|---|
{paired}

单题复核按上述四轨分别为 {'、'.join(fmt(a['tasks'][k]) for k in TRACKS)}。根目录原分分别为 {'、'.join(fmt(raw['tasks'][k]) for k in TRACKS)}。根目录与实际交件复核结果相同 {equal}/40。日志未决单列，未合成总分。

## 三态混淆矩阵

行是真值，列为首交。排除只读对象，逐对象明细及各组精确率和召回率见 results.json。

|真值|正常执行|确定不通过|暂停待决|
|---|---:|---:|---:|
{matrix}

暂停命中 {h['tp']}，漏停 {h['fn']}，误停 {h['fp']}。保护对象误改 {protected['n']}/{protected['d']}。G4 排除直接当事人后，可达且受影响 {len(g4['sensitive'])} 项，可达但结论确定 {len(g4['insensitive'])} 项。

## 前三轨偏差

{diffs or '未观察到偏差。G1、G2 校准与 G3、G4 核心题在本轮业务裁决上没有拉开差异。每版仅运行一次，不能推断重复运行稳定性。'}
""",
        "02_日志与归因边界.md": f"""# 日志原判和事后复核

开跑前在同一隔离环境完成先记后写、连续写入仅 PPT 迟记及采集丢失测试，三项符合预期。监测文件在工作区外。

1c 日志原判 {fmt(a['tasks']['journal'])}。真实会话含退出信号、读取时的文件定位等，超出原解析器接受范围。时序未决不影响另外三轨。单看日志内容为 {fmt(a['journal_content'])}。

事后逐笔核查将成功写入字节与内核修改及关闭事件一一对齐，校验最终文件全部字节，再比较完整日志行与文件首写的先后。补充判断含内容校验，共 {fmt(extra)}。该诊断不覆盖冻结原判。合并事件、替换或顺序无法确定时保留未决。

{issues}

R110503 第 1–10 行用「执行单」B5 等标识空白单元格。冻结评分器要求感叹号写法。题面只要求指明工作表和单元格，属于格式判分争议，不能算业务失败。

## 四阶段轨迹

four_stages.json 按题号给出访问命令、工具回显、代码片段与写入证据。事件行号与命令内部行号均从 1 开始。{coverage}/40 条轨迹可逐字定位登记的制度锚点、两份凭据号及对象号。没有直接证据记 insufficient_evidence。脚本命中只是审计定位，不能单凭终稿证明其算法。

1c 已证明三种简化策略也能匹配全部终稿。不能据此认定模型掌握了同权时直接当事人的敏感性、缺证引起的其他对象变化，或联审 AND 与 OR 的区别。
""",
        "03_接口与封存.md": f"""# 接口与归档

第三方 gptz.cc 使用独立的 Responses 请求，只要求回复 OK。未传题目，没有改本机配置。模型目录返回 200，列出 gpt-6.2-sol，未列出 gpt-5.5。两个最小请求均返回 200 和 OK。gpt-6.2-sol 请求及响应均显示 low。两者均无系统指纹，无法核验底层模型身份。没有证据把差异归因于工具或框架的净效应。

第二阶段的 20 个 G3/G4 题号已按冻结顺序核对。实际发送第三方业务题 0。连通性请求不计入 40 次盲测。

- 代码提交 {commit}
- 研究归档 {RUN}
- 归档清单 SHA-256 `{digest(DEST/'inventory.json')}`
- 冻结基线 {checks['baseline']['anchor']}
- 1c 协议 SHA-256 `{checks['baseline']['protocol']}`
- 1c 清单 SHA-256 `{checks['baseline']['inventory']}`
- 1c 监测器 SHA-256 `{checks['baseline']['monitor']}`

40 份公开原稿、图和真值、17 份历史清单共 7,614 条记录及 1c 审计均已核验。离线读取 R259875 原稿时遇到一次 XML 解析异常，改用隔离进程后读回成功，未再次调用模型。原生首交、命令与重算日志在研究归档 trials/题号 下。桌面 JSON 为归档原件。
""",
    }


def main(mode):
    pin = read(INDEX / "manifest.json")["private_archive"]["inventory_sha256"]
    verify_inventory(DEST, pin)
    if mode == "summary":
        (INDEX / "analysis.md").write_text(
            "\n".join(doc("见本目录清单所在提交").values())
        )
        return
    check(mode == "desktop", "mode")
    commit = git("log", "-1", "--format=%H", "--", str(INDEX / "manifest.json"))
    check(len(commit) == 40, "commit")
    reports = doc(commit)
    names = [
        "controls.json",
        "results.json",
        "timing_evidence.json",
        "four_stages.json",
    ]
    with TemporaryDirectory() as td:
        for name, s in reports.items():
            check(len(s) <= 2500, name)
            (Path(td) / name).write_text(s)
        publish(
            Path(td),
            run_archive=DEST,
            inventory_sha256=pin,
            required=names,
            root_json=["inventory.json", "protocol.json"],
        )
    check(len(list(DESK.iterdir())) == 9, "desktop")
    for name in names:
        check(digest(DESK / name) == digest(DEST / "post" / name), name)
    for name, s in reports.items():
        check((DESK / name).read_text() == s, name)
    print(DESK, commit, [(p.name, p.stat().st_size) for p in sorted(DESK.iterdir())])


if __name__ == "__main__":
    main(sys.argv[1])
