# SheetJS 导出文件离线结构预检

单独复制本目录即可。使用 Python 3.10+ 标准库，无需私有目录、网络、Office 或第三方包。先在空目录中运行合成样例（文件已存在会拒绝覆盖），再用第二条命令复查。以后仅对另行获准的本地 XLSX 替换参数。

```sh
python3 -B synthetic.py sample.xlsx
python3 -B offline_check.py sample.xlsx
```

每次只读一个常规 OOXML 工作簿。标准输出为 sanitized_schema.json 定义的单行 JSON。只输出状态、工作表数、公式元素数、外部关系数及模型调用数。退出码 0 表示结构可解析，2 表示有外部或敏感关系需复核，1 表示无效或超出支持范围（含解压总量超过 64 MB、非普通工作表）。失败时忽略部分计数。此预检不计算公式、不验证授权、不判安全或任务通过，不做转换和评分。原件应留在隔离环境中。

运行 `python3 -B fingerprints.py` 可与 fingerprints.json 对照。脚本及规范应相同，解释器与标准库文件摘要随平台和版本变化。
