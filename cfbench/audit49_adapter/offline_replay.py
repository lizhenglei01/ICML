"""Reproducible, credential-free adapter contract checks; does not invoke Codex."""
from pathlib import Path
import json, subprocess, tempfile, sys
from adapter import task_spec, documented_command, bind_session, resume_command, real_command, UnsafeConfiguration, UnknownSubmission, run_offline, integrate_fake

def main():
    checks=[]
    with tempfile.TemporaryDirectory(prefix="audit49-") as td:
        root=Path(td); work=root/'work'; drop=root/'drop'; work.mkdir(); drop.mkdir()
        spec=task_spec(work, drop)
        assert spec['input']==str(work/'input.xlsx') and spec['output']==str(work/'output.xlsx') and spec['drop']==str(drop/'output.xlsx')
        assert spec['timeout_seconds']==30 and spec['network']=='disabled' and spec['credentials']=='absent' and spec['tools']=='none'
        last=work/'last-message.txt'; argv=documented_command(work,last)
        assert ' --ephemeral' not in ' '.join(argv) and argv[1]=='exec'
        assert argv[argv.index('--output-last-message')+1]==str(last) and str(last)!=spec['output']
        assert argv[argv.index('--cd')+1]==str(work) and str(work/'output.xlsx')==spec['output']
        binding=root/'attempt_1'/'session.json'; hashes=('a'*64,'b'*64)
        bind_session(binding,task_key='fixture',task_sha256=hashes[0],prompt_sha256=hashes[1],thread_id='01a29724-71f1-75b1-85f7-c7b1d976cb04',state='interrupted')
        resumed=resume_command(binding,task_key='fixture',task_sha256=hashes[0],prompt_sha256=hashes[1],work=work,last_message=last)
        assert resumed[1:3]==['exec','resume'] and resumed[3]=='01a29724-71f1-75b1-85f7-c7b1d976cb04'
        try: resume_command(binding,task_key='other',task_sha256=hashes[0],prompt_sha256=hashes[1],work=work,last_message=last)
        except UnknownSubmission: pass
        else: raise AssertionError('mismatched task resumed')
        checks.append('persistent same-thread resume and task/prompt binding; last message separate from workbook')
        try: real_command(enabled=True)
        except UnsafeConfiguration: pass
        else: raise AssertionError('real call not fail-closed')
        checks.append('real invocation hard-disabled')
        seen=[]
        def fake(s):
            seen.append(s); (Path(s['output']).parent/'output.xlsx').write_bytes(b'offline fake')
            return subprocess.CompletedProcess(['offline-fake'], 0, b'fake-event', b'')
        out=run_offline(spec,fake,timeout=7)
        assert out.stdout==b'fake-event' and seen[0]['timeout_seconds']==7 and Path(spec['output']).is_file()
        checks.append('arguments, event, output path, timeout')
        for launcher in (lambda s: (_ for _ in ()).throw(subprocess.TimeoutExpired('fake',s['timeout_seconds'])),
                         lambda s: subprocess.CompletedProcess(['fake'], 42, b'', b'unknown')):
            try: run_offline(spec, launcher)
            except UnknownSubmission: pass
            else: raise AssertionError('ambiguous outcome accepted/retryable')
        checks.append('timeout and unknown exit quarantine without retry')
    # Exercise the existing audit48 durable ledger and unchanged private scorer using a local copy-only substitute.
    import sqlite3, shutil
    auditroot=Path(__file__).resolve().parents[1]/'audit48_unified'
    sys.path.insert(0,str(auditroot)); import unified
    with tempfile.TemporaryDirectory(prefix='audit49-ledger-') as td:
        tmp=Path(td); run=tmp/'run'; db=tmp/'ledger.sqlite'
        def copy_fake(spec):
            shutil.copyfile(spec['input'],spec['output'])
            return subprocess.CompletedProcess(['offline-copy-fake'],0,b'{"type":"thread.started","thread_id":"01a29724-71f1-75b1-85f7-c7b1d976cb04"}\n{"type":"turn.completed"}',b'')
        got=integrate_fake(run,db,copy_fake)
        assert got['status']=='finished' and got['grade']['status']=='graded'
        q=sqlite3.connect(db); row=q.execute('select state,dispatches from tasks where key=?',(got['task'],)).fetchone(); n=q.execute('select count(*) from receipts').fetchone()[0]; q.close()
        assert row==('done',1) and n==1
        session=json.loads((run/'attempt_1'/'session.json').read_text()); assert session['state']=='completed' and session['task_key']==got['task'] and session['thread_id']=='01a29724-71f1-75b1-85f7-c7b1d976cb04'
        checks.append('audit48 ledger + receipt + existing scorer (one dispatch)')
        db2=tmp/'unknown.sqlite'
        def timeout_fake(spec): raise subprocess.TimeoutExpired('offline-fake',spec['timeout_seconds'])
        unknown=integrate_fake(tmp/'unknown-run',db2,timeout_fake)
        assert unknown['status']=='unknown' and unknown['retry'] is False
        q=sqlite3.connect(db2); row=q.execute('select state,dispatches from tasks where key=?',(unknown['task'],)).fetchone(); q.close()
        assert row==('unknown',1)
        import dispatch
        assert dispatch.restart(db2)==1
        try: dispatch.claim(db2)
        except RuntimeError as exc: assert str(exc)=='gate-closed'
        else: raise AssertionError('unknown task was redispatched')
        checks.append('unknown ledger state blocks restart/redispatch')
    print(json.dumps({'result':'PASS','checks':checks,'real_model_calls':0,'network':0,'credentials_read':0},indent=2))
if __name__=='__main__': main()
