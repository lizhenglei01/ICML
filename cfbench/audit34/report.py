from .common import *
from research_archive import Archive, verify_inventory


def report():
    a = read(O / "ablation.json")
    rv = read(O / "review.json")
    pl = read(O / "plan.json")
    build = {f: read(O / (f + ".build.json")) for f in F}
    assert all(x[m]["technical"] for x in build.values() for m in ("auto", "manual"))
    seen = pl["seen"]
    lines = [
        """# audit34 · 开发集离线复核与待审计划

**建议暂不替换判分器，也不宣称依赖图方法更强。** 所有结果来自本地离线复核，无新答题、网络调用、Carbon 重试或留出派发。路径以本目录为准，敏感工作簿与答案只留私有归档。

## 证据与判分

隔离运行下载的探针，快照 edeea4d 的 153 个清单项、4 项公开测试通过。probes.json 重现共享文本和隐藏漏检、旧 B4 豁免漏检、等价重编号误拒、字符串碰撞、图边际 4/0/0/0/0、训练增益 3/3/0/0/0，以及反向构造的 10.515 对 10。旧 package.py 对象 005c8b3afe00085e856328ae52d56402e9ca44bc 在私有模块名字空间直接调用 fingerprints 和 normalized_part，仅换单 XLSX 包装和逐题可编辑格，H 无豁免。公式分词后只改范围标识符，保留字符串大小写、空白与美元号，未解析即保留原文。禁止据此自动重判。

leaks.json 的 18 个公开包仅有题面和输入，每份仅一个业务单元格偏离金标，题面同哈希，未发现已列私有标记、公式缓存或可疑包部件。90 个实际输入及首交哈希一致，逐份核实提示差别。未证明没有统计线索，公开公式模式、残留企业元数据和 H 首句暗示存在错误仍可能影响结果。tri.json 18/18 原件命中相应主码，金标通过。

labelled36.json 每族保留原样、等价重存、文字、隐藏、按行名核对的收入或现金额、非目标公式断链六件。samples.json 初版 amount 实为上游输入，单列敏感性，不计作金额。六族各自现行检查报文字、金额和断链，旧动态指纹另报隐藏和合法重存。联合复核每族新增 1 个真实属性变化、丢失 0、合法误拒 0/2。旧指纹单独硬拒会错拒每族 1/2。原合同未明列文字、金额、可见性，因此每族 3 项只作告警，新增**明确合同违规**为 0。单一修复范围内断链按越界候选，H 明文要求不更改公式。

|族|旧指纹报警/15|原严格误拒|现行检查误拒|复核后待定|原通过丢失|
|---|---:|---:|---:|---:|---:|"""
    ]
    for f, x in rv["cases"].items():
        lines.append(
            f"|{f}|{x['fp_alerts']}|{x['strict_false_reject']}|{x['current_false_reject']}|{x['pending']}|{len(x['lost_prior_pass'])}|"
        )
    lines.append(
        """
review.json 按首交记录路径、SHA、原判、两层报警、逐格公式、基准值和争议。36 A、18 B、24 C、12 H，共 90 份（含 7 补位，原 7 环境中断与 Carbon 中断没有可评分文件）。严格 63、历史复核 65。原严格误拒 fm12 两件引号或绝对地址，直接套 v33 则误拒 dbg02 两件前导正号。指纹报 85 份，含 60 份历史复核通过，多为序列化元数据。非目标改写 19，简单归一后 18，G16 数值乘法换号再排 1。I15 新中间引用、AB49 两件加空格引用列为待定，未判真实损伤。清缓存后 14 份非目标基准数值偏离，含 H 的 Luna 4/6 和 Astra 2/6；fm01 F27/F5 等有题源疑点，不能推定业务损失。按目标未修与非目标基准偏离四分，均无 65、仅目标 11、仅非目标 6、两者 8。仅目标中含上述 3 件待定。不能据交件推断定位意图。history.json 的初筛 violation 字段只是未通过简单归一的非目标公式，合同解释以 review.json 为准。

## 独立算法对照

仅在原六开发族做事后对照。registration.json 初稿的训练 IF 在等值时错误返回零，试算前另存 registration_v2.json，保留测试清单不变。每族先冻结训练选点 SHA，才读取测试结果。沿用 v33 白名单、每轴 ±1%、保号、率不越界。旧 candidates.screen/generate 的单格差异、分族种子和首合格停止，freeze 的哈希绑定及 program_graph.search_revision 的合法离散端点与跨界筛选均为逻辑迁移，未执行旧业务求值器。原件摘录在 legacy/。base 为原单点和同向，opposite 交替加入正反对，event 优先共用路径长且跨两个训练 IF 边界的组合，blind 从相同许可坐标直接抽非零三值向量，不访问图。每池最多 14 个候选，候选不足不补重；上游白名单仍经历史人工挑选。transfer.json 重放训练分支，diagnostics.json 显示原生分支只找到 dbg02 两个 CHOOSE，选择开关不可动。没有证明自然分支切换优势。

每题基准外只取已选前 1/3/5 项。随机为 34000–34099 共 100 个嵌套抽样。离线为多策略共享计算完整候选并集，物理试算总量高于单方法部署预算。原位植入独立阈值、折线、成对差与平方等 125 个错式和 12 个等价式，清除缓存后用独立 Calc 进程重算，所有错式基准值相同。响应层 84 例另用原生响应在 Python 回放历史数学定义。真实交件只评指定目标，H 监测同址，不代替全表保护。静态已检出全部 19 个真实未修目标，59 个已修和 12 个 H 目标均无误拒，所有方法新增真实检出 0。fixed 仅一次旧直接前驱干预，未进入同预算胜负比较。

|方法|植入 k1/125|k3|k5|k5 族均值|响应 k5/84|等价误拒/12|k5 重算秒|
|---|---:|---:|---:|---:|---:|---:|---:|"""
    )
    for m, v in a["methods"].items():
        b = v[5]
        lines.append(
            f"|{m}|{v[1]['test']:.2f}|{v[3]['test']:.2f}|{b['test']:.2f}|{b['macro']:.1%}|{b['sim']:.2f}|{b['equivalent']}|{b['inference_seconds']:.2f}|"
        )
    lines.append(
        """
无图覆盖选择 114/125 高于 event 覆盖 70/125，后者族均差约 −29.6 个百分点，六族双侧符号翻转 p=0.0625，探索性未校正。随机密集向量同时改动更多输入，与稀疏图法干预强度不同。不能推断图普遍有害。固定训练集等代价最大覆盖贪心保证不外推。ablation.json 逐族 records 含 k=0…5 边际、paired_rate_deltas、历史响应回放及 costs；transfer.json 含候选生成重放耗时及训练逐步增益。重算秒为 227 份植入、等价及真实副本对应选中步的累计引擎时间，含基准，不含复制加载，fixed 的追加干预含独立加载。原始 *.search/test/fixed.json 分列复制、加载、计算和总耗时，进程并行时间不可直接相加为墙钟。

## 自动构建

同 6 份已知可行源，每族最多 100 候选、120 秒，人工方案重放原坐标，自动方案选百分比公式与其他工作表独立常量，按比值、邻近硬编码、三臂差异和全表 LO 检查。两组通过的是技术检查。自动配对业务含义尚未经独立人工盲审。

|族|人工重放秒|自动秒|自动尝试|比例|人工复核秒|
|---|---:|---:|---:|---:|---|
""".rstrip()
    )
    for f, x in build.items():
        b = x["auto"]
        lines.append(
            f"|{f}|{x['manual']['seconds']:.2f}|{b['seconds']:.2f}|{len(b['trials'])}|{b['trials'][-1]['ratio']:.3f}|未记录|"
        )
    lines.append(
        """
手选 6/6，自动 6/6 技术通过，自动 6/8 候选合格，fm01 两次比值拒绝。*.build.json 包含逐次拒因和上下文。fm02 原跨表源是比率表达式，初次按地址读取失败，已改读实际公式。自动候选如 dbg11 收入占比对杠杆率、fm15 标签不充分，不能仅凭百分号视为业务可比。历史人工计时缺失，新人工盲审没有实施，无法声称节约人工或构建产率优势。没有用自动入选结果筛掉任何算法样本。

## 独立实验准备

plan.json 仅草案，合同未批准，派发 0。每配置首轮 45 盲、45 给格、15 健康，共 105。相同中性提示与权限，只给格臂追加坐标。预抽 fm13、fm14、dbg07、dbg10、fm18、dbg08 再各 2 轮，共 189 槽。9 路上限、同族互斥、1 GiB 预案。diagnostics.json 仅在临时目录验证排程恢复、189 个重复预约拒绝，不代表真实 CLI 可续跑。主效应按族对三机制取均值，族内配对、族级精确翻转和 bootstrap 区间，重复仅作稳定性。dbg03/04/05/09 已对旧算法可见，其他 11 族未测，均未用于本轮调参。历史 4 族 38/47 对随机 40.44/47 仅引审计资料，不能混入开发结果。

## 复核入口

日志见 logs/，初次指纹包装索引、无响应输入断言和比值地址异常均保留并修正。未对历史评分、公开快照或留出资产写回。私有数据请勿上传。"""
    )
    (O / "report.md").write_text("\n".join(lines) + "\n")
    dump(
        O / "report.json",
        dict(
            run="audit34",
            models=0,
            summary=a["methods"],
            counts=a["totals"],
            paired=a["paired"],
            cases=rv["cases"],
            attribution=dict(
                collections.Counter(i["adjudication"] for i in rv["history"])
            ),
            schedule=sha(O / "plan.json"),
            build=build,
            artifacts={
                p.name: sha(p)
                for p in O.glob("*.json")
                if p.name not in ("report.json", "inventory.json")
            },
        ),
    )


def seal():
    arc = Archive("audit34", "audit34", public_root=O / "index", private_root=D)
    for p in sorted(O.rglob("*")):
        if (
            p.is_file()
            and p != O / "inventory.json"
            and "index" not in p.relative_to(O).parts
        ):
            arc.add(p, p.relative_to(O), "offline")
    arc.seal(
        "Offline audit and paired protocol draft", "development", {"formal_calls": 0}
    )
    path = arc.public / "manifest.json"
    x = read(path)
    x["private_archive"][
        "location"
    ] = "artifacts_research_archive/phase3_mechanism_local/audit34/"
    dump(path, x)
    verify_inventory(O)
    print(len(arc.files), sha(O / "inventory.json"))


if __name__ == "__main__":
    report()
    seal()
