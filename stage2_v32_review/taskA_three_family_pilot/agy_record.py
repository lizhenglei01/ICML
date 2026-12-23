from common import *
from check import secret
diag=get('agy_diagnostics.json');login=get('agy_login_status.json')
assert len(diag)==4 and all(x['isolated'] and x['exit']==1 and not x['reported'] and 'authentication failed or timed out' in x['stderr'] for x in diag)
assert login['host']['exit']==0 and login['host_bus_observed'] and 'keyring' in login['host_without_bus']['stderr']
assert all(login[k]['exit']==1 for k in ['isolated','isolated_extra','host_without_bus'])
assert not (A/'runner/runs/gemini').exists()
systems=get('systems.json')
systems['gemini']['diagnostic']=dict(host_login=login,synthetic_runs=diag,formal_slots=0,model_verified=False,filesystem_canaries_hidden=True,model_session_isolation_verified=False,reason='Host login depends on the session bus keyring. With the bus unavailable, file fallback failed. No host bus or shared server was exposed. No permissions bypass was attempted because login failed before tool execution.')
s=Path('taskA_three_family_pilot_report.md').read_text().split('\n## Gemini 隔离鉴权复核')[0].rstrip()
s+='''

## Gemini 隔离鉴权复核

宿主机 `agy login --status` 退出码为 0，连接跟踪确认访问会话总线。仅在独立子进程中将 D-Bus 地址改为不存在的套接字，退出码即变为 1，日志明确显示系统密钥环读取失败，回退到文件也没有找到可用登录态。未改动宿主登录配置。

```text
Failed to load stored token from keyring, falling back to file: dial unix /nonexistent/icml-no-bus: connect: no such file or directory
Error: not signed in; run 'agy login' to sign in
```

在独立空工作目录放置合成工作簿和测试提示，使用外层 bwrap 和嵌入式服务。原挂载以及额外只读挂载 `oauth_creds.json`、`google_accounts.json`、`antigravity-cli/settings.json` 两种情况下，登录状态检查都返回上述未登录错误。四次非题面探针分别使用原挂载、补挂后 accept-edits、补挂后 auto、补挂后 accept-edits 加内置 --sandbox。四次均在工具执行前等待交互登录并超时。以下为首个探针的 stderr，登录网址及授权提示中的敏感字段已遮蔽，各次记录见 agy_diagnostics.json。

```text
'''+diag[0]['stderr']+'''```

同一隔离配置的本地进程无法看到外部模拟私有答案、历史记录或宿主项目目录。合成模型会话未完成，无法核验实际型号及模型端隔离，两项开跑条件均未同时满足。未共享宿主 D-Bus、历史服务或密钥环，未使用跳过工具权限的选项。Gemini 正式槽 0/24，无成绩，原 48 槽与 108 份传统结果保持不变。
'''
assert not secret(s.encode()) and not secret(json.dumps(systems).encode())
save('systems.json',systems);Path('taskA_three_family_pilot_report.md').write_text(s)
