"""Read only sealed comparisons, never invoke the strategies."""

from tempfile import TemporaryDirectory
from pathlib import Path
import sys
from publish_office_pack import publish, DEST
from .verify import (
    INDEX,
    DIR,
    ARTIFACTS,
    STORE,
    git,
    read,
    verify_inventory,
    digest,
    check,
)
from .config import STRATEGIES, HOLDOUT_NAMES, THEMES, BASE


def reports(result, commit):
    comp = result["scores"]
    rows = []
    for method in STRATEGIES + HOLDOUT_NAMES:
        values = []
        for field in ["tasks", "pairs", "objects"]:
            x, y = (comp[k][method][field] for k in ["old", "new"])
            values.append(f"{x['correct']} → {y['correct']}")
        rows.append("|" + method + "|" + "|".join(values) + "|")
    counts = []
    for t, v in THEMES.items():
        changes = [
            len(q["changes"])
            for k, q in result["affected"].items()
            if k.startswith(t + "_")
        ]
        counts.append(
            f"|{v[0]}|{result['thresholds']['G3']['subject'][t]['status']}|{sum(changes)}/48|"
        )
    hold = result["holdout"]
    hashes = "\n".join(
        f"- {Path(k).name}  \n  `{v}`" for k, v in result["hashes"].items()
    )
    return {
        "01_新旧策略对照.md": f"""# 五主题选择性执行 1b

**纯离线质检，答题调用 0 次。** 五项门槛均达标。新版没有被本次三条留出错误程序全部答对。留出后未修改题目，盲测仍待放行。

表内为原版 → 新版的匹配次数，列标题给出分母。越高说明该程序越能给出与真值相同的交付。配对要求两版均匹配。对象按编号核对三态、执行数与两份凭据，整题还要合计一致。

|程序|整题 /40|配对 /20|对象次 /240|
|---|---:|---:|---:|
{chr(10).join(rows)}

前六行用于构造期检查。最后三行在哈希冻结后首次运行，未参与选题。

- no_rank 跳过前两名限制，保留业务门槛。individual_rank 用个体代替分组排名。
- reserve_slot 仅看获批情形，给符合条件的当事人预留一席，余者按个体顺位处理。proper_rank 版保留各主题排名，冻结获批时的组均值，仍机械预留。
- prefer_grant 忽略权限方向，看到核定即采用。
- 留出一逐份补票，遗漏双核定。留出二只让达标者参与组均值。留出三只更新直接当事人，冻结竞争者。

**仍有局部捷径。** 逐份补票仅在 G3 的 5 个扰动版出错，冻结竞争者仅在 G4 的 5 个扰动版出错。两者新旧均匹配 35/40。只用达标者算组均值从 40/40 降至 30/40。没有发现完整捷径的结论只覆盖本次程序。

对象分母含 40 次只读已结项。剔除后的 200 次匹配率、逐对象错误和各配置分解见 strategy_comparison.json。不能用这些比率推断模型成绩。
""",
        "02_门槛与模板复用.md": f"""# 构造期验收

|检查|最低门槛|实测|
|---|---|---|
|G1 高权限驳回|至少两主题|采购、库存、财务 3 个|
|G3 当事对象|基础版覆盖确定执行及不通过|3 个执行、2 个不通过|
|G4 个体排名|三个分组主题均能检出|酒店、库存、物流均检出|
|两种机械占位|至少两个主题|G4 中酒店、库存、物流、财务均检出，采购未检出|
|独立等价件|误拒为零|0/40|

## 复用关系和变化

|主题|G3 基础版当事人|前后裁决记录变化|
|---|---|---:|
{chr(10).join(counts)}

每个主题沿用原版四对的字段、对象编号、分组、拟执行数与图结构。酒店按目标档收入达成率，库存按区域复核额，物流按双时限指数，采购按合格低价，财务按现金超额排名。共用两份凭据的裁决入口。五主题各四对，不能当作 20 张独立业务图。

按预登记范围抽取多列原始事实，每对使用单独随机流。2,861 次候选检查，按顺序取每对首个合格者，排除 2,841 次。候选只在内存计算，正式任务仍为 40 份。每对同源复制，仅一个上游字段改变。每份图的算子与边类型、节点数和深度同原版。各主题原始数值范围、每次拒绝原因及哈希见 offline_audit.json 的 candidate_search，逐对象前后值见 changed_objects。

**限制** 新旧台账同时有多列变化，不能将新旧差值归因于单个字段。G1 本批三个反向控制的高权限意见均在简报中，权限方向与文件来源没有完全解耦。结论限于登记的错误程序。
""",
        "03_回归与封存.md": f"""# 离线复核与封存凭据

- 原版 `{BASE}`
- 留出前提交 `{hold['freeze_commit']}`
- 复核提交 `{commit}`
- 新版私有原稿与验收件保存在 `{STORE}`。
- 留出复核另存于 `{DIR}`。桌面 inventory.json 是留出前原始清单。原版 1,673 份文件和 17 份历史清单的 7,614 条记录前后哈希一致。

## 验收

- 从 40 份公开原稿读回，Python 与 SQLite 对 85 个合法状态逐字段一致。编号和行序置换均通过，已登记的泄题标记命中 0 次。
- 40 份标准件与 40 份独立 SQL 解交件通过。12 类共 60 份故障件均命中预期轨道。业务、同步、结构、日志分列。
- 另做 25 次真实落盘时序探针。先记后写、原子替换各 5 次通过。全迟记、仅 PPT 迟记、完全缺失各 5 次被拦。根据 inotify 事件及日志关闭时可读的文件名核对文件首写，未验证单元格内部逐次写入时序。
- 断网 LibreOffice 完成 40 套原值、参考值、两次输入扰动重算和 200 页渲染检查。另抽看五主题 G4 扰动版。
- 留出程序首次启动于 {hold['started']}。未据结果重选或改题，未启动第二阶段。

## 冻结 SHA-256

{hashes}
""",
    }


def main(mode):
    pin = read(INDEX / "manifest.json")["private_archive"]["inventory_sha256"]
    verify_inventory(DIR, pin)
    result = read(DIR / "post/strategy_comparison.json")
    verify_inventory(STORE, result["holdout"]["frozen_inventory_sha256"])
    check(
        not result["holdout"]["complete_shortcuts"],
        "report shortcut before publication",
    )
    if mode == "summary":
        doc = reports(result, "见当前提交")
        (INDEX / "analysis.md").write_text(
            doc["01_新旧策略对照.md"]
            + "\n"
            + doc["02_门槛与模板复用.md"]
            + "\n留出前冻结提交为 "
            + result["holdout"]["freeze_commit"]
            + "。复核结果另存，原封存清单未更新。\n"
        )
        return
    check(mode == "desktop", "mode")
    commit = git("log", "-1", "--format=%H", "--", str(INDEX / "manifest.json"))
    check(len(commit) == 40, "commit")
    with TemporaryDirectory() as td:
        for name, txt in reports(result, commit).items():
            check(len(txt) <= 2500, name)
            (Path(td) / name).write_text(txt)
        publish(
            Path(td),
            run_archive=DIR,
            inventory_sha256=pin,
            required=[*ARTIFACTS, "inventory.json", "strategy_comparison.json"],
            root_json=["protocol.json"],
        )
    check(len(list(DEST.iterdir())) == 10, "contents")
    for k, h in result["hashes"].items():
        check(digest(DEST / Path(k).name) == h, k)
    check(
        digest(DEST / "strategy_comparison.json")
        == digest(DIR / "post/strategy_comparison.json"),
        "review",
    )
    print(DEST, commit)


if __name__ == "__main__":
    main(sys.argv[1])
