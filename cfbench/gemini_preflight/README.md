# Gemini Carbon 独立预检

本目录默认关闭。仅预检，禁止正式派发。运行位置为 ICM2027 仓库根目录。本机离线复查用一个全新临时目录。

```bash
run=artifacts_research_archive/phase3_mechanism_local/gemini_preflight_20261221_1448
bash "$run/check.sh" "$(mktemp -d)"
```

首轮离线证据位于该目录的 evidence/mock。模拟器直接知道测试数字，验证的是传图和本机执行能力。P4 比较当前代码与 HEAD 的命令、路由、挂载参数和源码，不执行 GPT 或 DeepSeek。P2 使用真实 CLI 和 HTTP 环回，Google 端由内存 HTTP 模拟替代。测试记录与真实启动锁分开。

需要负责人重新确认后，由受信宿主单独注入新 Google 官方 GEMINI_API_KEY。不要在 shell 命令、聊天、仓库或日志中填写值。确认本地证据门禁未变，再显式选择一次真实预检。

```bash
/home/lzl/anaconda3/bin/python -m cfbench.gemini_preflight.launch gemini_preflight
```

上面命令尚未在线验证。只允许合成输入。使用公共固定目录 carbon_d3fc95f_once 锁定一次启动和至多八次生成转发。任何失败均保留标记，禁止清锁重试。首次正式接通后仍须人工核验 observation.json、工具顺序、真实图片读回、签名匹配、模型回显、文件保护和重算。客户端的 32768 是保守本地窗口，不表示服务端容量。Carbon 的接口可用性和档位回显未证实。回退时停止调用该模块，原有 provider 和配置未切换。

## 移植说明

原件来自 namkoong-lab/MBABench-2.0 提交 d3fc95f7964260759632d2a1a9d729092f26c9bb，Apache-2.0，见 LICENSE。wire.py 直接复用 coding-agents/docker/traj_relay.py 的 responses_to_chat、ChatStream、_text、_user_content 和单会话内存映射。去掉上游日志、批处理、厂商分支和 HTTP 入口。保留工具扩展在内存中回放。carbon.json 取自同版目录结构，更换标识、上下文预算和工具开关。未使用原部署的 Forge 路由和审批参数。relay.py 固定 Google 路径，拒绝重定向，验证签名和工具顺序，每轮限单工具。bridge.py 在断网 bwrap 中以独立回环端口连接仅该实例的 Unix socket。宿主密钥不进入工作区。launch.py 沿用项目现有原生启动器，并仅向新路由挂载合成输入和临时目录。禁止将全局配置复制到工作区。
