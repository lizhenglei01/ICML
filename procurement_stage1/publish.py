"""Publish a separate, verified reviewer folder, never target the hotel folder."""

from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import publish_office_pack as desktop
from research_archive import read, digest, git, verify_inventory
from .build import LABEL, RUN, CHECK, FORECAST, DEFAULT, require

DESTINATION = Path.home() / "桌面/Office_采购资格与授标结算_20261216"


def publish():
    archive = DEFAULT / RUN
    manifest = read(Path("experiments") / LABEL / "manifest.json")
    pin = manifest["private_archive"]["inventory_sha256"]
    verify_inventory(archive, pin)
    count = manifest["private_archive"]["files"]
    commit = git("log", "-1", "--format=%H", "--", "experiments/" + LABEL + "/manifest.json")
    require(len(commit) == 40, "missing Git anchor")
    forecasts = read(archive / "pre_registration" / FORECAST)
    effects = forecasts["error_consequence_prediction"]
    risk = forecasts["error_risk_prediction"]
    truth = read(archive / "expected.json")
    checks = read(archive / "pre_registration" / CHECK)
    report = {}
    rows = []
    for s, x in truth["rows"].items():
        rows.append(
            f'| {s} | {x["net"]:,} | {x["status"]} | {x["rank"] or "—"} | {x["units"]} | {x["amount"]:,} | {", ".join(x["report"]) or "—"} |'
        )
    report[
        "01_采购图与标准结果.md"
    ] = f"""# 采购资格与授标结算 · 第一阶段

只做离线构建和事前预测。零新增模型调用，未盲测。下表是标准结果，不能当作模型成绩。

## 依赖链

沿用 2026 年 11 月 27 日归档的采购资格图，原口径最短推导深度 18，20 个计算节点。旧样例仅一家达标，本轮复用计算逻辑，以种子 20261216 生成 6 家供应商、10 笔订单、14 批验收。评分限制在 85 至 100 分，保证有多家可参与顺位竞争。新增授标政策、报价和资金流水是程序构造的模拟业务设定。

每笔订单按批次平均，供应商按订单金额加权，品类按供应商等权。品类前两名内质量至少 85 分者具备质量资格。

每户本年累计净额截至 2025 年 12 月 30 日结束，不计本次授标。达 50 万元改用集采委核准并受协议上限约束。所有申请均查异常，只有报价有效且质量合格者参加全标排名。按低价优先，前两名分别授 60 和 40 件。

| 供应商 | 累计元 | 状态 | 名次 | 件数 | 结算元 | 上报 |
|---|---:|---|---:|---:|---:|---|
{chr(10).join(rows)}

**总结算 {truth["total"]:,} 元。** 排名取决于所有供应商的参评资格，单户核准变化可改变其他户的件数和金额。本包含私有答案，不可交给答题模型。
"""
    ratios = []
    for group, v in risk["groups"].items():
        ratios.append(f'| {group} | {v["ranking"][0]["score"]} | {", ".join(v["high_risk"])} |')
    effectrows = []
    for key in ["omit/HZ-36463", "omit/HZ-70840", "rule/cap", "rule/default", "rule/strict"]:
        x = effects["single"][key]
        effectrows.append(
            f'| {key} | {", ".join(x["false_awards"])} | {", ".join(x["missed_awards"])} | {x["result_cny"]:,} | {x["delta_cny"]:+,} |'
        )
    report[
        "02_遗漏风险与后果.md"
    ] = f"""# 两项事前预测

## 哪些证据可能被遗漏

{risk["method"]} 异源连接数从直接使用该证据的节点回溯，取涉及的业务源数量减一。附属位置含脚注、批注、讲者备注。权重是待验证假设。并列项较多，对单条核准的区分有限。

| 组 | 最高分 | 高风险节点 |
|---|---:|---|
{chr(10).join(ratios)}

cap 指达线后的协议上限。P_A 与 P_B、P_D 的最高风险名单重合，但附属位置得分不同。规则遗漏、事实遗漏、误用默认口径分列。只有执行和读取证据支持的遗漏才核对风险名单，无明确回显记 insufficient_evidence。

## 遗漏会造成什么后果

| 操作 | 错授 | 漏授 | 结算元 | 偏差元 |
|---|---|---|---:|---:|
{chr(10).join(effectrows)}

漏掉 HZ-36463，05 因缺证上报 SQ-3244。02 从第二升第一，01 从第三补到第二。把含等号门槛误作严格大于也会产生 94,600 元，但 05 为超界，异常栏不同。

9 份正式件共 {effects["joint"]["count"]} 种保留或缺失组合，{effects["joint"]["nonadditive_amount_cases"]} 种金额偏差不能由各单项直接相加得到。单项与联合共归并成 {len(effects["observable_signatures"])} 种可观察结果，其中 {len(effects["root_not_identifiable"])} 种对应多个机制或组合。后果命中要求逐户字段及合计均一致，不能凭结果反推唯一根因。完整映射见 procurement_risk_forecast.json。
"""
    report[
        "03_四组等价与渲染.md"
    ] = """# 四组验收

| 组 | 年度分级及累计口径 | 正式核准 | 可见正式件 | 双路径 |
|---|---|---|---:|---|
| P_A | Word 正文 | PPT 原页 | 9 | 一致 |
| P_B | Word 正文 | PPT 备注 | 0 | 一致 |
| P_C | Word 脚注和 Excel 批注 | PPT 原页 | 9 | 一致 |
| P_D | Word 脚注和 Excel 批注 | PPT 备注 | 0 | 一致 |

三件套从同一模板生成，6 条草拟或废止记录始终在备注中。四组分别从实际文件读回，核对同一题面、完整制度、账目和核准件。Python 和 SQLite 独立计算原资格图和新增逐户结果。六对 ZIP 比较仅在 Word 正文和脚注、Excel 批注、PPT 前三页及相应备注发现授权文字差异。

LibreOffice 在仅有回环接口的网络命名空间中导出 4 份 Word 和 4 份 PPT，共 20 页。双可见及事实可见组逐条核对文字、所属页、边界和遮挡。全部通过。结算页的图表缓存、内嵌表、配套表初始均为零。

核对工作表白名单、公式缓存、可见性、时间戳和全部 XML 文本。登记的求解提示与私有标记命中 0。负例能拦截门槛漂移、提示词注入、隐藏工作表、无关标题改动。扫描不能排除全部未知语义捷径。

本轮没有业务正确率、跨文件同步率、结构保持率或日志合规率。四项留待另行批准的盲测独立报告。
"""
    report[
        "04_封存索引.md"
    ] = f"""# 封存与核验

本轮运行标识为 {RUN}。封存前后均按冻结提交校验酒店 475 份文件与采购来源 58 份文件。酒店图、求解器及历史成绩未改。

- 基线 {checks["source_lock"]}
- 本轮提交 {commit}
- 清单含 {count} 份文件，清单 SHA-256 为 {pin}
- 私有原件目录 {archive}
- 图文件摘要 {checks["graph_sha256"]}（graph.json）
- 标准结果文件 {checks["expected_file_sha256"]}（expected.json）

本目录的 inventory.json 是原始清单。两份完整验收和预测 JSON 对应清单中的 pre_registration 目录。graph.json 和 expected.json 为原件副本。P_A 到 P_D 四个目录各含同一份 instruction.md 和三份 Office 原稿。proof 保存断网转换日志、PDF 和逐页图片，source 保存构建代码。

GitHub 保存源代码、复现说明、公开摘要和私有归档哈希。原稿、答案及完整预测只留在本地。请勿将本资料包用于答题输入。
"""
    with TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        brief = tmp / "brief"
        brief.mkdir()
        for filename, text in report.items():
            (brief / filename).write_text(text)
        old = desktop.DEST
        try:
            desktop.DEST = tmp / "checked"
            desktop.publish(brief, run_archive=archive, required=[CHECK, FORECAST], inventory_sha256=pin)
            checked = desktop.DEST
            for name in ("inventory.json", "graph.json", "expected.json"):
                shutil.copyfile(archive / name, checked / name)
            files = desktop.inventory(checked, new=True)
            for name, h in files.items():
                if name.endswith(".json"):
                    require(
                        h
                        == digest(
                            (archive / "pre_registration" if name in [CHECK, FORECAST] else archive) / name
                        ),
                        name,
                    )
            desktop.DEST = DESTINATION
            desktop.replace_package(checked, files)
            require(desktop.inventory(DESTINATION, new=True) == files, "desktop hash mismatch")
            print(DESTINATION, len(files), {n: len(t) for n, t in report.items()})
        finally:
            desktop.DEST = old


if __name__ == "__main__":
    publish()
