# Historical offline adapter only

Live configuration excluded. Do not invoke the launch scripts.

## 移植说明


原件来自 namkoong-lab/MBABench-2.0 提交 d3fc95f7964260759632d2a1a9d729092f26c9bb，Apache-2.0，见 LICENSE。wire.py 直接复用 coding-agents/docker/traj_relay.py 的 responses_to_chat、ChatStream、_text、_user_content 和单会话内存映射。去掉上游日志、批处理、厂商分支和 HTTP 入口。保留工具扩展在内存中回放。carbon.json 取自同版目录结构，更换标识、上下文预算和工具开关。未使用原部署的 Forge 路由和审批参数。relay.py 固定 Google 路径，拒绝重定向，验证签名和工具顺序，每轮限单工具。bridge.py 在断网 bwrap 中以独立回环端口连接仅该实例的 Unix socket。宿主密钥不进入工作区。launch.py 沿用项目现有原生启动器，并仅向新路由挂载合成输入和临时目录。禁止将全局配置复制到工作区。
