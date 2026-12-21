#!/usr/bin/python3
import sys, json, os, uuid
from pathlib import Path as P

d = P.home() / ".gemini/antigravity-cli/conversations"
if sys.argv[1] == "conversations":
    os.execv("/opt/bin/list-agy", ["agy", *sys.argv[1:]])
assert not P("/datasets").exists() and not os.access("input/model.xlsx", os.W_OK)
assert not os.environ.get("GEMINI_API_KEY")
if "--resume" not in sys.argv:
    i = str(uuid.uuid4())
    (d / (i + ".pb")).write_text("simulated")
    P("scratch.py").write_text(i)
    P("output/partial").write_text(i)
    print(json.dumps(dict(status="ERROR", conversation_id=i)))
    print("RESOURCE_EXHAUSTED", file=sys.stderr)
    sys.exit(3)
i = sys.argv[sys.argv.index("--resume") + 1]
assert (d / (i + ".pb")).read_text() == "simulated"
assert P("scratch.py").read_text() == P("output/partial").read_text() == i
P("output/model.xlsx").write_bytes(P("input/model.xlsx").read_bytes())
print(json.dumps(dict(status="SUCCESS", conversation_id=i)))
