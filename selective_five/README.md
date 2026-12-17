# 五主题跨文件冲突与选择性执行

本目录只提供离线工具，没有答题客户端。历史业务程序和本轮原件保存在研究机，Git 仅收录代码和实验摘要。输入清单见 experiments/selective_five/manifest.json。

## 复核

在仓库根目录使用已有项目环境。依赖包括 Python、NetworkX、PyMuPDF、lxml、python-docx、python-pptx、openpyxl、Node 的 @oai/artifact-tool 和 LibreOffice。系统需允许 unshare -Urn。OFFICE_NODE_ROOT 可指向有 bin/node 和 node_modules 的运行时。

```sh
python -m unittest -v selective_five.test_offline
python - <<'PY'
from selective_five.report import STORE,PUBLIC,read,verify_inventory
verify_inventory(STORE,read(PUBLIC/'manifest.json')['private_archive']['inventory_sha256'])
PY
```

## 重建

在独立干净工作树用 fb3667e 作为 HEAD，复制本目录及当时已核验的本地历史库，用空的 artifacts 工作区。顺序如下。原件以已封存字节为准，重建时 Office 编写器和 PDF 元数据可能产生不同文件哈希。禁止对已封存目录再次执行 seal。

```sh
python -m selective_five.lock
python -m selective_five.office
python -m selective_five.audit
python -m selective_five.render
python -m selective_five.controls
python -m selective_five.protocol
```

model.py 由公开业务台账展开五类标量 DAG，并在合法联合状态下求值。sql.py 单独生成状态空间、分类排名与待决集合。Office 读回器校验制度全文与固定版本相符，制度以预编译代码解释，不执行自然语言解析。audit.py 对完整图、证据入口、下游传播分别执行带类型图同构检验。grade.py 以申明交件位置优先，禁止按成绩选文件。controls.py 产生的日志时序均为模拟数据。report.py 封存后由提交哈希定位本轮桌面资料包。
