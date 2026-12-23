from test_v30_builder_and_grader import verify
from pathlib import Path
import json
from collections import Counter

load = lambda n: json.loads(Path(n + ".json").read_text())
res = load("selftest_8controls")
verify(res)
f = load("builder_funnel")
rp = load("replay")
pub = load("public_check")
s = """# V30 未知工作簿自动构题开发记录

按 dd77537 记开发基线。仅本地离线，模型答题 0，费用 0。三份已暴露开发原件中两份通过机器验收，一份拒绝。独立开发组 3，可用 B 组 2，同源 A* 机器匹配 1，人工盲验 0，严格冷启动 0。当前仅支持开发验证。

## 来源与漏斗

按 private/sources.json 固定顺序，从 v25 raw_verified 原件直接复制，分离来源登记与构建。输入为中性副本、本地用途授权布尔配置、种子 731。开发用途由任务授权，公开再分发权未核验。无人工选点或修题。所有原件均可打开且两次独立临时 profile 的 LO 7.3.7.2 冷转换退出 0、全表无错误、读回结果相同。再将统一重存与原件按绝对误差 1e-10 比较。

|原件|表数|非空|公式|解析|静态通过|动态尝试|B 族|A* 匹配|构建秒 / LO 次|改名重跑秒 / 次|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
"""
for n, r in f.items():
    a = rp[n]
    s += f"|{n}|{r['sheets']}|{r['populated']}|{r['formulas']}|{r.get('parsed','—')}|{r.get('static','—')}|{len(r['attempts'])}|{r['generated']}|{int(r.get('astar',{}).get('eligible',False))}|{r['seconds']:.2f} / {r['lo_calls']}|{a['seconds']:.2f} / {a['lo_calls']}|\n"
s += """
1. dev_01 为双公司报表与估值。14 格解析拒绝，另有 418 格超出同列二元关系、158 格无下游、46 格非数值或零、10 格缺共识、9 格缺业务键。首抽 1/74。四期范围，10 个数值叶，1 个后继。原件 12 个说明文本框转为锚点批注，保留文本但显示方式变化。openpyxl 提示部分页眉页脚无法解析，版式保真仍待人工检查。
2. dev_02 为集成三表和交易模型。统一重存后 Transaction_DCF!C30 从 0.154895359277725 到 0.15489535438733。超阈值，停在入库，无正式候选或 A*。探索性预扫描曾找到 52 个静态候选，未计入。
3. dev_03 为历史报表、商品和预测估值。93 格解析拒绝，163 格超出二元关系、107 格无下游、35 格上游不支持、10 格非数值或零、8 格缺共识、5 格缺业务键。首抽 1/32。五期范围，2 个数值叶，3 个后继。

builder_funnel.json 保存逐格拒绝、静态候选全排列、动态尝试与 LO 记录。每本最多顺序试 8 个，首次成功即停，未抽到者未做动态验证。首抽概率不能解释为最终成功概率。AST 支持有限范围、跨表、绝对相对地址、四则、SUM 及简单 IF。首版只签发有同行连续三例、期间可辨的同列二元公式。选择两个无验证限制的非小额叶分别 ±1，保持符号，要求四次响应均变化且与独立 AST 一致，并至少有下游变化。域只代表局部数值压力测试，尚未验证跨表会计约束。冻结算子用等值常数公式，未混入其他错因。

## 同源重建和独立查验

A* 保留全图及上下文，所有表整体下移一行，重写相对与绝对引用和合并区，统一列宽行高。布局改动较轻。dev_01 基准及四组扰动共 21410 个已填位置比较零失配，批注映射相符。dev_03 共 5630 个比较零失配，但 DCF 附属范围未保证迁移正确，拒绝匹配，仅私有留存。A* 不增加独立样本量。

"""
for n, x in res.items():
    m = json.loads(Path("private", n, "key.json").read_text())
    for arm, d in m["files"].items():
        assert pub[Path(d["folder"]).name]["suspects"] == (
            [] if arm == "H" else [m["target"]]
        )
    s += f"- {n} 的目标为 {m['target']}，首个反例 {m['probes'][0]} 下冻结值与健康值分别为 {m['witness']}。控件验收耗时 {x['seconds']:.2f} 秒，LO {x['lo_calls']} 次。\n"
s += """
public_check.py 只读公开包，按题面规则和邻例识别 9/9 个需改位置，3/3 健康包未标异常。此为独立程序检查，人工盲审和争议率均无数据。局部公式复制即可解，列为简单层。随机改名、临时空目录、清除 manifest 环境变量复跑，候选排列、目标、拒绝和输入与题面 SHA-256 全同。每组 K/U 文件相同、U/H 文本相同。public 仅供本地单包隔离测试，未做发布许可清理。公司信息仍存在工作簿业务正文中，不作为抽样参数。

## 控件混淆矩阵

每类覆盖三个来源版本各四态，H 的 gold 为保持原式，H 的等价改写属于无授权编辑。TP 为应过且通过，TN 为应拒且拒绝。按业务绝对容差统计。

|交件|TP|TN|FP|FN|严格通过|业务通过|
|---|---:|---:|---:|---:|---:|---:|
"""
rows = sum([x["rows"] for x in res.values()], [])
for name in dict.fromkeys(a["control"] for a in rows):
    a = [x for x in rows if x["control"] == name]
    c = Counter((x["expected"], x["business"]) for x in a)
    s += f"|{name}|{c[1,1]}|{c[0,0]}|{c[0,1]}|{c[1,0]}|{sum(x['strict'] for x in a)}|{sum(x['business'] for x in a)}|\n"
s += """
selftest_8controls.json 保留逐次结果。工作簿与 decision 分判，另存控件故意不交 decision。校验器先恢复允许格再比较规范包，忽略无样式空节点，storage_checks.json 另验证纯空节点通过、格式误改失败。动态验收对目标与下游逐项比较，整表检查错误，按完全相同的输入哈希复用同次运行 LO 结果。三组更换基准、删探针、写 =0 分别翻转为语义失败、停止验收、语义失败。缺件与损坏单列。仅验证支持的普通工作簿，对未支持的 OOXML 扩展和恶意文件未做完整沙箱保证。

## 复现

使用 Python 3.13、openpyxl 3.1.5、LibreOffice 7.3.7.2。保留 private/dev_*.xlsx，在单独副本依次运行 python run.py、python replay.py、python public_check.py、python check_storage.py、python test_v30_builder_and_grader.py、python report.py。prepare.py 仅用于重新从授权开发池复制。脱敏演示在空目录运行 python /绝对路径/anonymous_demo.py，无外部底稿。冷启动登记与未决许可见 cold_start_source_plan.md。暂无真实模型交件、独立人工盲验或新来源泛化证据。
"""
Path("v30_unknown_builder_report.md").write_text(s)
