from codex_adapter import sandbox,subprocess,Path,os,json
def execute(w,cli,a):
 env=dict(HOME='/home/worker',PATH='/tmp:/usr/bin:/bin',LANG='C.UTF-8')
 env.update({k:v for k,v in os.environ.items() if k.lower() in ('http_proxy','https_proxy','all_proxy','no_proxy')})
 cmd=sandbox(w)+['--ro-bind','./local-bin/agy','/tmp/agy']
 for p in ['.config/antigravity/credential-user-scope','.gemini/antigravity-cli/jetski_state.pbtxt','.gemini/antigravity-cli/installation_id']:
  if (Path.home()/p).is_file():cmd+=['--ro-bind',str(Path.home()/p),'/home/worker/'+p]
 cmd+=['/tmp/agy','--no-server','--disable-slash-commands','--mode','accept-edits','--model',a.model,'--effort','medium','--output-format','stream-json','-p','Read prompt.txt and complete the task using workbook.xlsx in this directory.']
 p=subprocess.run(cmd,env=env,capture_output=True,timeout=a.timeout,stdin=subprocess.DEVNULL)
 if p.returncode:
  msg=(p.stderr+p.stdout).lower()
  raise RuntimeError('auth' if any(s in msg for s in [b'login',b'auth',b'sign in',b'credential']) else 'cli_exit_'+str(p.returncode))
 events=[json.loads(x) for x in p.stdout.splitlines()]
 models={x.get('model') for x in events if x.get('model')}
 if models!={a.model}:raise RuntimeError('runtime_model_unverified')
 return dict(actual_model=a.model,usage=events[-1].get('usage'),tool_calls=sum(x.get('type')=='tool_use' for x in events))
