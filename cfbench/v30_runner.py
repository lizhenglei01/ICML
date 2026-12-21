"""Offline-safe runner template sanitization helpers; preserves trace identity."""
from __future__ import annotations
import argparse, json, re
from pathlib import Path

_SECRET=re.compile(r"(credential|api[_-]?key|access[_-]?token|refresh[_-]?token|password|secret)",re.I)

def sanitize_payload(value):
    if isinstance(value,dict):
        return {k:sanitize_payload(v) for k,v in value.items() if not _SECRET.search(str(k))}
    if isinstance(value,list): return [sanitize_payload(v) for v in value]
    return value

def sanitize_jsonl(source:Path,destination:Path):
    source=Path(source);destination=Path(destination);destination.parent.mkdir(parents=True,exist_ok=True)
    rows=[]
    for line in source.read_text(encoding='utf-8').splitlines():
        if line.strip(): rows.append(json.dumps(sanitize_payload(json.loads(line)),ensure_ascii=False,separators=(',',':')))
    destination.write_text('\n'.join(rows)+'\n' if rows else '',encoding='utf-8')
    return len(rows)

def should_terminate_agent(event):
    """Ordinary agent_message events never terminate; only confirmed subagent tool calls do."""
    if not isinstance(event,dict): return False
    return event.get('type')=='tool_call' and event.get('tool') in {'spawn_agent','subagent'} and event.get('confirmed') is True

def main(argv=None):
    parser=argparse.ArgumentParser();parser.add_argument('sanitize');parser.add_argument('source');parser.add_argument('destination');args=parser.parse_args(argv)
    n=sanitize_jsonl(Path(args.source),Path(args.destination));print(json.dumps({'rows':n,'credentials_removed':True}))

if __name__=='__main__': main()
