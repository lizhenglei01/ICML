# V34.1 P0-A2 离线验收

审阅包状态：public_release = hold，external_model_input = hold，human_audit_status = pending，approved = false。本次整理 model_calls = 0。原实验记录中的调用量与执行路径说明仅作历史记录，私有附件与运行日志不随包分发。

从 T5 与 T7A/T7B 同源的 19 对 GitHub MIT 题中，按每个独立家族的任务 ID 字典序取首项。未读取模型结果，未混入 Enron 或 EUSES。T2-A 3、T2-B 5、T2-C 0，因此不能从这批主目标推断 T2-C 表现。

|类型|家族|B|A*|
|---|---|---|---|
|B|B4_007|已隐去|已隐去|
|A|B4_015|已隐去|已隐去|
|A|B4_020|已隐去|已隐去|
|A|B4_022|已隐去|已隐去|
|B|B4_029|已隐去|已隐去|
|B|B5_003|已隐去|已隐去|
|B|F063|已隐去|已隐去|
|B|G015|已隐去|已隐去|

32 槽输入、题面、健康工作簿哈希已核对。16 个 K 输入与 U 逐字节相同，沿用 Tier-1 的 Inspect this location 坐标后缀。16 个 C 只清除 H 目标格公式与缓存，保留样式。

LO 7.3.7.2 每槽使用独立临时配置并清理。沿用 T5 基准点 0 和 10 个扰动情景（旧扰动 1–4、新探针 5–10），New_K6 检查基准与六个新探针。空格 16/16 FAIL，正确静态常数基准点全部正确、动态 16/16 FAIL，回填公式 16/16 PASS。金标与 H 及双布局之间逐点最大绝对误差均为 0。逐点记录见 私有验证记录。

|待批模型|C|K|新增调用预算|
|---|---:|---:|---:|
|gemini-4-neon-high|16|16|32|
|gpt-6-luna|16|16|32|
|总计|32|32|64|

冻结文件为 primary_target_selection_sanitized.json 和 frozen_tier2_ck_32slot_manifest_sanitized.json。model_calls=0，approved=false，public_release=hold，external_model_input=hold。未修改历史冻结文件。

从 / 和 临时目录 运行 python -B 加 test_p0a2_tier2_ck.py 绝对路径，均退出 0。LO 报 javaldx 启动警告，计算轨迹与 T5 冻结参考完全一致。
