# V2.8 24 槽离线验收

全部通过。真实模型调用 0 次。冻结 B 线核心四家 16 槽、A 线半导体四布局 8 槽，留出组 0 槽。清单 SHA-256 为 `7bddf3a755f16d0733749404b8713b201b81774ea089964dfed03451f1f8e09c`。

| mock 交件 | 常规通过 | M1 增量检出 | M3 增量检出 | 重跑跳过 |
|---|---:|---:|---:|---:|
| noop | 12/24 | 0 | 0 | 24 |
| gold | 24/24 | 0 | 0 | 24 |
| collateral | 0/24 | 0 | 0 | 24 |
| cap | 24/24 | 0 | 12 | 24 |

原样交件仅 APPR_OK 和 healthy 通过。误伤均被严格比较器拦截。上限错公式在基准重算时与金标一致，M3 检出 B 线 8/8、A 线 4/4。金标动态槽误报 0/12，全部 24 槽无误报。以上均为人工构造联调结果，不能推断真实检出率。

- 每对交件与金标用独立临时 LibreOffice 7.3.7.2 配置，分别打开重算。J1 检查非目标修改、目标类型、基准值及公式错误，纯空存储差异另列。
- 仅有修复目标的 12 槽适用动态探针。M1 以种子 280731 从全簿数值常量随机取样，M3 从金标按 A1 引用和区域逐层追踪数值叶子。各最多 4 格，双向扰动，按候选外层 MIN/MAX 数字阈值与基准的相对距离设置幅度。动态检出仅计 J1 通过且公式扰动不一致者，原始 mismatch 和有效探针数单列。命名区域和间接引用未展开。
- 证据在 `offline-jegckgio/<fixture>/`，含 slots.sqlite、credential_scan.json、three_judges.json 和分槽 work、cli。四组凭据模式命中均为 0。重跑和评分前后原件哈希及修改时间一致。
- 运行 `python prepare_24slot_manifest.py` 复核冻结清单，`python test_24slot_pipeline_offline.py` 重做离线验收。默认 mock 为 gold，可加 `--fixture noop|gold|collateral|cap`。
- 仅在另行放行后使用 `python run_24slot_pilot.py --mode live --confirm-live --model gpt-6-luna --concurrency 4`。需要已有 Codex 登录态、bwrap 和 Codex CLI。完成后运行 `python eval_24slot_three_judges.py --run-dir runs/live`。保留首次原始交件，未完成尝试归档至 previous。隔离挂载及确认门已离线测试，真实鉴权、联网和真实模型行为未测。
