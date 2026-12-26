# V3.8 确认性泛化研究内部审稿包

先读 V38_CLOSING_REPORT_FOR_GPT.md，再用 global_audit 中的矩阵核对论断与证据。主检验未达显著。新 13 族为确认样本，合并 26 族仅供探索。历史真机锁定 591/593，OpenAI 身份仍为 unverified。盲重评总数 1,419 包括历史 828 项。

在本目录运行 `python3 -B audit_stage2_v38_review.py`，也可从任意目录传入脚本绝对路径。只需标准库。审计校验清单、协议、治理、三系统总账与图表，再在临时副本内执行双目录复算。复算范围及历史汇总的限制见 repro_kit/README_REPRO.md。

p0a_freeze 保留原始协议及锁值。协议中的源文件摘要对应冻结时的原件，脱敏后的独立性清单移除了来源路径、作者与比对索引。p0f_context3 仅保留条件、差异统计及哈希。当前包的字节摘要以 MANIFEST_SHA256.json 为准。live_ledgers 内调用数是历史运行记录。

本次离线审计 model_calls=0，approved=false，public_release=hold，external_model_input=hold。human_audit_status=pending 0/104，C-26 与 UH-26 均为 0/52。仅供内部审核。
