原比较器升级前运行随包 audit/check_local19.py，按四列主键和 SHA256 回查。Luna 4、DeepSeek 8、v4 7 全部与各自输入无编辑另存的有序差异相同，均仅 Approval_Ledger!E2:F26 的 50 个 None/inlineStr → None/n。n 是 openpyxl 读回默认类型，XML 可直接省略空格节点。目标另判。openpyxl 将空字符串写成无内容 inlineStr 后会丢失原始意图，无法区分此类旧空格与已丢失的空串。新增 inlineStr 及可读为字符串的空串仍拦截。

另逐份直接检查 worksheet XML，950 个输入节点均为 inlineStr，交件中 950 个节点均已省略，并无显式 n 节点。19 份均通过重判。
