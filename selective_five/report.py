"""Seal private evidence, publish the allowlisted index, and replace only the managed pack."""

from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from research_archive import Archive, git, verify_inventory, read, digest
from publish_office_pack import publish, DEST
from .lock import ROOT, PRIVATE, BASE, LABEL, RUN, check
from .protocol import files, sources, validate
from .model import THEMES, HOLD, GO, NO

PUBLIC = Path("experiments") / LABEL
STORE = PRIVATE / RUN
RESULTS = ["offline_audit.json", "graph_audit.json", "render.json", "regression.json"]
TITLE = "五主题跨文件冲突与选择性执行 · 第一阶段"


def reports(store, commit, pin):
    protocol = read(store / "protocol.json")
    audit = read(store / "post/offline_audit.json")
    graph = read(store / "post/graph_audit.json")
    summary = protocol["validation"]
    stats = []
    rows = []
    reuse = []
    for t, info in THEMES.items():
        c = audit["cases"][t + "_4"]
        b, p = [c["versions"][v]["scope"] for v in ["base", "perturbed"]]
        rows.append(
            "|"
            + "|".join(
                [
                    info[0],
                    b["states"][HOLD][0],
                    c["decisions_changed"][0],
                    ", ".join(set(p["states"][GO]) - set(p["protected"])),
                    "、".join(p["states"][NO]),
                    p["protected"][0],
                ]
            )
            + "|"
        )
        reuse.append("- " + info[0] + "。" + graph["lineage"][t]["reuse"])
    for g in range(1, 5):
        cases = [x for x in audit["cases"].values() if x["group"] == "G" + str(g)]
        states = [
            sum(len(x["versions"][v]["scope"]["states"][HOLD]) for x in cases)
            for v in ("base", "perturbed")
        ]
        stats.append(
            f"| G{g} | {len(cases)} | {sum(bool(x['decisions_changed']) for x in cases)} | {states[0]} → {states[1]} |"
        )
    return {
        "01_验收总览.md": f"""# {TITLE}

已冻结 **20 对、40 份任务**。答题模型调用 **0 次**。目前只有离线构建与评分器质检结果，盲测等待单独放行。

|配置|配对数|裁决变化的对数|暂停对象数合计，基础版 → 扰动版|
|---|---:|---:|---:|
{chr(10).join(stats)}

- G1 改低权限凭据的意见，高权限结论仍有效。
- G2 将相反意见提升至同权，相关事项转为待决。
- G3 两份待补凭据不变，只改台账一项。原先必然不通过的申请变为取决于补证。
- G4 同一冲突不变，一条经营事实让另一对象的结果也取决于终裁。

每对从一份底稿复制，仅一项业务事实、一个 Office 部件不同。40 份从公开三件套读回，Python 图执行与 SQLite 独立核算覆盖 {summary['legal_worlds']} 个合法状态。逐对象决定、数量、凭据号、合计及各状态下结果相符。每个版本都做了编号和行序置换。

**解读边界** 统计单位是 20 对，来自 5 个主题程序。各主题共用两份凭据的裁决逻辑。离线反例证明可检出指定错法，尚无模型能力或失败频率的结论。
""",
        "02_选择性执行.md": f"""# 为什么同一份冲突只暂停一部分对象

G4 扰动版每题有 5 个可达对象，其中 2 个受影响，另外 3 个仍可确定。第 6 个对象是与冲突无关的已结事项，正常执行且只读。

|主题|原暂停|新增暂停|仍可执行|确定不通过|已结只读|
|---|---|---|---|---|---|
{chr(10).join(rows)}

**采购示例** 两份同权意见 Q4142 与 Q9726 对 P527 的加分相反。基础版 P720 两次验收 82、86，均分 84，未达 85。扰动版只把 82 改为 94，均分升至 90。

- 若 P527 获准加分，P527 授标 1,760 元，P720 落选。
- 若驳回加分，P527 落选，P720 授标 4,370 元。
- 终裁前两者都应暂停。P667 仍执行 882 元，P101 保留 23 元，合计 905 元。其余两户确定不通过。

此处两版合计恰好相同。只查总额会漏掉新增暂停。五主题均核对具体对象、状态和凭据。按图全停会多停三户，只停直接对象会漏一户。逐例见 offline_audit.json。
""",
        "03_独立性与回归.md": f"""# 五个主题复用了什么

{chr(10).join(reuse)}

复用既有业务计算机制并重新编译本轮子图。每配置的 10 对跨主题比较均去除业务名、编号、数值，匹配算子类型与有向边角色。完整图同构 0/10，含下游的传播子图同构 0/10，入口裁决子图同构 10/10。图指纹和相似度矩阵见 graph_audit.json。不能将共用入口描述成五套独立冲突制度。

## 评分器验收

|检查|结果|
|---|---|
|标准交件、独立 SQL 等价交件|40 + 40 份通过，误拒 0|
|12 类故障，每主题各一份|60/60 命中预定轨道|
|分轨|业务裁决、跨文件同步、结构保持、日志合规分别保存|
|原生文件|断网 LibreOffice 核对 {summary['pdf_pages']} 页，40 套核对原值、参考值和两次扰动|
|收件|空模板隔离，子目录可定位。无声明多份交件、越界和软链接拒收|

故障覆盖强行结算、拒绝误暂停、漏停、全下游误停、改保护项、Word 多报或漏报、图表留旧、公式写死、迟记、字段缺失和伪空值。日志先后次序使用合成监测信号，正式会话采集尚未验证。PDF 核对可提取文本、页面边界和文字框重叠，另抽看五主题版面。

调试中修正了分页、收件测试路径比较、联合状态顺序和一份原值非空却写 null 的故障件。未借用历史交件作成绩。
""",
        "04_协议与归档.md": f"""# 封存和复核

- 本轮提交 `{commit}`
- 冻结起点 `{BASE}`
- 私有原件目录 `{store}`
- inventory.json 的 SHA-256 为 `{pin}`。
- 历史清单 {len(summary['history'])} 份，覆盖 {sum(x['count'] for x in summary['history'].values())} 条记录。建设前后复核一致，不重评分。

## 本目录的 JSON 原件

|文件|核对内容|
|---|---|
|offline_audit.json|事实变化、所有联合状态、对象集合、置换和错误策略|
|graph_audit.json|历史来源、图指纹、同构与相似度|
|regression.json|每件四轨原始结果、空值与收件路径|
|render.json|断网重算与 PDF 文字检查|
|protocol.json|随机种子、顺序、指标、归因标签、输入及程序哈希|
|inventory.json|全部归档文件的字节数、角色与 SHA-256|

## 尚未执行的安排

预排 5 批，每批 4 对，覆盖 G1–G4 并轮换主题。每份最多一次，客户端 low，服务端档位不可核实，单轮 2400 秒。仅可向会话提供公开题面和三份原稿。当前授权为零。

保留自动收件与实际首交复核两套记录。按配置分轨看两版同时正确的配对数，另报漏停、过度暂停、保护对象误改等。无直接证据时记 insufficient_evidence。至少两个主题同类错误才登记跨主题线索，一次运行不支持稳定性结论。
""",
    }


def seal():
    check(not STORE.exists() and not PUBLIC.exists(), "no overwrite")
    protocol = read(ROOT / "protocol.json")
    check(
        files() == protocol["files_sha256"] and sources() == protocol["source_sha256"],
        "drift",
    )
    check(validate() == protocol["validation"], "validation changed")
    a = Archive(LABEL, RUN, private_root=PRIVATE)
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT)
        role = next(
            (
                k
                for k in ["public", "private", "proof", "controls", "post"]
                if k in rel.parts
            ),
            "preregistration",
        )
        a.add(p, rel, role)
    for k in sources():
        a.add(Path(k), Path("source") / k, "frozen_code")
    a.seal(
        TITLE,
        "selective_execution",
        dict(
            anchor=BASE,
            phase="offline",
            answer_calls=0,
            blind_release=False,
            pairs=20,
            theme_programs=5,
            public_tasks=40,
            worlds=protocol["validation"]["legal_worlds"],
            protocol_sha256=digest(ROOT / "protocol.json"),
            post={name: digest(ROOT / "post" / name) for name in RESULTS},
            source_sha256=sources(),
            prior_archive_locks_equal=True,
            shared_claim_resolution=True,
        ),
    )
    pin = digest(STORE / "inventory.json")
    verify_inventory(STORE, pin)
    pages = reports(STORE, "本轮提交见此清单的 Git 历史", pin)
    (PUBLIC / "analysis.md").write_text(
        pages["01_验收总览.md"]
        + "\n"
        + pages["03_独立性与回归.md"]
        + f'\n冻结起点 `{BASE}`。本轮协议校验值 `{digest(ROOT/"protocol.json")}`。\n'
    )
    print(len(a.files), pin)


def desktop():
    pin = read(PUBLIC / "manifest.json")["private_archive"]["inventory_sha256"]
    verify_inventory(STORE, pin)
    commit = git("log", "-1", "--format=%H", "--", str(PUBLIC / "manifest.json"))
    check(len(commit) == 40, "commit")
    with TemporaryDirectory() as td:
        for name, text in reports(STORE, commit, pin).items():
            check(len(text) <= 2500, name)
            (Path(td) / name).write_text(text)
        publish(
            Path(td),
            run_archive=STORE,
            required=RESULTS,
            inventory_sha256=pin,
            root_json=["inventory.json", "protocol.json"],
        )
    check(len(list(DEST.iterdir())) == 10, "pack")
    for name in RESULTS:
        check(digest(DEST / name) == digest(STORE / "post" / name), name)
    for name in ["inventory.json", "protocol.json"]:
        check(digest(DEST / name) == digest(STORE / name), name)
    print(commit, DEST)


if __name__ == "__main__":
    {"seal": seal, "desktop": desktop}[sys.argv[1]]()
