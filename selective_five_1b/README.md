# 五主题选择性执行 1b

全程离线。没有作答客户端。原版由 bd8340988ab8f93db7904afc511241fcdc6fa7c9 和前版私有清单固定。复用原五主题程序、裁决制度、可写位置、原生适配器和分轨评分。构造阶段禁用留出模块。公开目录只有题面和三份 Office 原稿。

## 两次封存

- 第一次封存记录候选序列、40 个公开目录、真值与审计。其 inventory.json 和 protocol.json 永久保持原样。
- 只有该清单进入 Git 后才能导入留出程序。在另一个研究归档中写入复核结果和第一次封存的报告副本。第二次归档的根清单只核验复核包。桌面 inventory.json 始终是第一次封存清单。
- 输出指标为业务裁决匹配率。对象主键、状态、执行数与凭据号都要匹配，整题还要合计正确。分母为 40 题、20 对、240 对象次。另给出剔除已结行的 200 对象次口径。

## 复核顺序

以下为一次性复现实验的顺序。需独立工作树、原历史库副本、全新输出目录，使用 selective_five 记录的原生依赖和 Linux inotify。禁止在现有封存目录上重复构造。预登记会核对 HEAD 为原版，留出要求新清单为原版的直接后继提交。

1. 依次运行 python -m selective_five_1b.config 和 python -m selective_five_1b.candidates。每对采用固定独立伪随机流，按候选顺序停在第一个符合登记条件的位置。序列哈希对应两版公开读回数据的规范 JSON。
2. 依次运行 python -m selective_five_1b.build build、python -m selective_five_1b.build audit、python -m selective_five_1b.build render。核验唯一字段变化、分组与图结构不变、置换和三件套。
3. 依次运行 python -m selective_five_1b.regression、python -m selective_five_1b.comparison、python -m selective_five_1b.freeze。完整首写监测针对隔离后的真实文件落盘。每次写入后显式排空 inotify 队列，以日志关闭时可读的具体文件条目为准。不推及同一文件内部的编辑先后。
4. 将冻结清单、源码和协议摘要提交后，仅运行一次 python -m selective_five_1b.verify。此后不得调参或改题。
