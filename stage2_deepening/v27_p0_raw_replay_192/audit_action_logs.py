#!/usr/bin/env python3
"""Audit comment reads from paired, observed tool invocation/result events."""
import ast,json,re
from pathlib import Path
ROOT=Path('/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening')
BATCHES=['v25_p0_astra_24','v25_p0_deepseek_48','v25_6ind_evidence_2x2','v25_p0_v4_confirm72']

def tool_args(name,args):
    if isinstance(args,str):
        try: args=json.loads(args)
        except Exception: return args
    if isinstance(args,dict):
        return args.get('command',args.get('code',json.dumps(args,ensure_ascii=False)))
    return str(args)

def python_comment_read(code):
    """Recognize executed Python access to cell comments or comments XML reads."""
    try: tree=ast.parse(code)
    except Exception: return False,False
    read=False; printed_content=False
    for n in ast.walk(tree):
        if isinstance(n,ast.Attribute) and n.attr=='comment' and isinstance(n.ctx,ast.Load):
            read=True
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr in ('read','readall'):
            for a in list(n.args)+[kw.value for kw in n.keywords]:
                if isinstance(a,ast.Constant) and isinstance(a.value,str) and re.search(r'(?:^|/)comments?[^/]*\.xml$',a.value,re.I): read=True
    for n in ast.walk(tree):
        if not isinstance(n,ast.Call) or not isinstance(n.func,ast.Name) or n.func.id!='print': continue
        src=ast.get_source_segment(code,n) or ''
        if re.search(r'\.comment\s*\.\s*text\b|\.comment\b',src): printed_content=True
        if re.search(r'comments?[^\n]*\.xml',src,re.I): printed_content=True
    return read,printed_content

def shell_comment_read(command):
    # Only shell file-reading/extraction operations count; incidental prose does not.
    pattern=r'(?:\.comment\b|(?:xl/)?comments[^\s"\']*\.xml)'
    if not re.search(pattern,command,re.I): return False
    return bool(re.search(r'\b(?:cat|less|more|head|tail|sed|awk|grep|unzip|7z|tar|python|perl|xmllint)\b|<',command,re.I))

def actual_read(name,args):
    src=tool_args(name,args)
    if name in ('run_python','python','python_repl','exec_python'):
        return python_comment_read(src)
    if name in ('run_shell','shell','exec_command','bash','terminal'):
        return shell_comment_read(src),bool(re.search(r'\b(?:cat|unzip|python|perl|xmllint)\b',src,re.I))
    return False,False

def parse_result(x):
    """DeepSeek runner stores result JSON inside top-level tool.content."""
    content=x.get('content')
    if isinstance(content,str):
        try:
            obj=json.loads(content)
            if isinstance(obj,dict):
                code=obj.get('exit_code',obj.get('returncode'))
                out=obj.get('stdout','')
                err=obj.get('stderr','')
                return (code if isinstance(code,int) and not isinstance(code,bool) else None), str(out or ''), str(err or '')
        except Exception: pass
        return None,content,''
    return None,'',''

def deepseek_events(path):
    events=[]
    for i,line in enumerate(path.read_text(errors='replace').splitlines(),1):
        try:x=json.loads(line)
        except Exception:continue
        if x.get('role')=='assistant' and isinstance(x.get('message'),dict):
            m=x['message']
            for call in m.get('tool_calls',[]) or []:
                fn=call.get('function',{}); events.append({'line':i,'turn':x.get('turn'),'kind':'call','name':fn.get('name'),'arguments':fn.get('arguments'),'id':call.get('id'),'narrative':m.get('content','')})
        elif x.get('role')=='tool':
            rc,out,err=parse_result(x)
            events.append({'line':i,'turn':x.get('turn'),'kind':'result','name':x.get('tool_name'),'exit_code':rc,'output':out,'stderr':err})
    # The observed schema has ordered calls/results by turn, with matching tool name.
    pending={}; calls=[]
    for e in events:
        key=(e.get('turn'),e.get('name'))
        if e['kind']=='call': pending.setdefault(key,[]).append(e)
        else:
            q=pending.get(key,[])
            call=q.pop(0) if q else None
            calls.append({'call_line':call['line'] if call else None,'result_line':e['line'],'name':e['name'],'arguments':call['arguments'] if call else None,'exit_code':e['exit_code'],'output':e['output'],'stderr':e['stderr'],'paired':call is not None,'narrative':call.get('narrative','') if call else ''})
    for q in pending.values():
        for call in q: calls.append({'call_line':call['line'],'result_line':None,'name':call['name'],'arguments':call['arguments'],'exit_code':None,'output':'','stderr':'','paired':False,'narrative':call.get('narrative','')})
    return calls

def codex_events(path):
    calls=[]; pending={}
    for i,line in enumerate(path.read_text(errors='replace').splitlines(),1):
        try:x=json.loads(line)
        except Exception:continue
        if x.get('type')=='item.started' and (x.get('item') or {}).get('type')=='command_execution':
            it=x['item'];pending[it.get('id')]={'line':i,'name':'exec_command','arguments':it.get('command')}
        if x.get('type')=='item.completed':
            it=x.get('item',{})
            if it.get('type')=='command_execution':
                q=pending.get(it.get('id'),{});calls.append({'call_line':q.get('line'),'result_line':i,'name':'exec_command','arguments':it.get('command',q.get('arguments')),'exit_code':it.get('exit_code'),'output':it.get('aggregated_output',''),'stderr':'','paired':True,'narrative':''})
    return calls

def main():
    out=[]
    for b in BATCHES:
        for p in sorted((ROOT/b).glob('*/session.jsonl')):
            raw=p.read_text(errors='replace')
            is_deep=b=='v25_p0_deepseek_48'
            calls=deepseek_events(p) if is_deep else codex_events(p)
            reads=[]; mentions=False
            for c in calls:
                read,prints=actual_read(c.get('name',''),c.get('arguments'))
                if not read: continue
                success=c.get('exit_code')==0
                # Content requires successful output from a print/read path, not a mention in prose.
                observed=success and bool(c.get('output','').strip()) and (prints or bool(re.search(r'<(?:commentList|comment|authors)\b',c.get('output',''),re.I)))
                reads.append({'call_line':c.get('call_line'),'result_line':c.get('result_line'),'tool':c.get('name'),'exit_code':c.get('exit_code'),'paired':c.get('paired'),'content_observed':observed,'output_preview':c.get('output','')[:500] if observed else ''})
            for line in raw.splitlines():
                try:x=json.loads(line)
                except Exception:continue
                m=x.get('message') if isinstance(x.get('message'),dict) else {}
                if re.search(r'\.comment\b|comments[^\s"\']*\.xml',str(m.get('content','')),re.I): mentions=True
            if any(x['content_observed'] for x in reads): cl='comment_read_and_content_observed'
            elif any(x['exit_code']==0 for x in reads): cl='succeeded_no_content'
            elif reads or any(not c.get('paired') or c.get('exit_code') is None for c in calls): cl='insufficient_evidence'
            else: cl='text_only_or_no_call'
            out.append({'batch':b,'run_id':p.parent.name,'session_jsonl':str(p),'tool_event_count':len(calls),'comment_read_calls':reads,'classification':cl,'text_only_mention_observed':mentions,'schema':'DeepSeek top-level role=assistant message.tool_calls paired with role=tool tool_name/content JSON exit_code/stdout' if is_deep else 'Codex item.started/item.completed command_execution'})
    dst=ROOT/'v27_p0_raw_replay_192/action_level_log_audit.json'
    dst.write_text(json.dumps({'slots':out,'count':len(out)},ensure_ascii=False,indent=2))
    from collections import Counter
    print('counts',Counter(x['batch']+' '+x['classification'] for x in out))
    print('DeepSeek tool events',sum(x['tool_event_count'] for x in out if x['batch']=='v25_p0_deepseek_48'),'read evidence',sum(len(x['comment_read_calls']) for x in out if x['batch']=='v25_p0_deepseek_48'))
if __name__=='__main__':main()
