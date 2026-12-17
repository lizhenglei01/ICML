# Stage 1c 离线复核

在有原始只读归档和 Linux inotify、strace 的项目环境中使用。全程不含答题调度。已封存的运行不重复生成。只读核对可用 `python -c "from selective_five_1c.anchor import verify; verify()"`。

在空输出区依次运行以下命令。

```sh
python -m selective_five_1c.anchor
python -m selective_five_1c.probes
python -m selective_five_1c.identifiability
python -m selective_five_1c.freeze
python -m selective_five_1c.report summary
```

提交后用 `python -m selective_five_1c.report desktop` 发布到固定目录。历史题包及旧监测器只作输入。旧、新监测器观察同一组真实写入。逐次模式有写后屏障，连续模式到写入结束才读队列。合规真值取自预设写入顺序。

评测接入顺序见 probes.execute。先在工作区与已知交件目录上创建 Watch，再用 trace_command 包裹独立写入进程树，只跟踪日志文件。结束后将事件、捕获文本和采集完整性传给 correlate，再用 overlay 单独更新 journal。首写指原生文件内容修改或原子迁入，按文件计。不使用采集端读队列的时间判序。每个写关闭边界按成功写入字节构造快照，终态文件仅作完整性核验。应保证工作区独占，采集失败须传 trace_complete=False。日志替换、队列丢失、不支持的系统调用、无法分清的跨首写缓冲等均保留未决。该回归未覆盖正式答题运行时的所有写入方式。
