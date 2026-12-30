"""Stream one immutable workbook pair per candidate through P146's isolated LO."""

import sys, os, json, io
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import lo_worker_v2 as worker

stdin = sys.stdin
execute = worker.execute


class Borrow:
    def __init__(self, doc):
        self.workbook_doc = doc

    def __getattr__(self, k):
        return getattr(self.workbook_doc, k)

    def close(self, *a):
        pass


def stream(desktop, request):
    docs = {}

    class Pool:
        def loadComponentFromURL(self, path, *a):
            if path not in docs:
                docs[path] = Borrow(desktop.loadComponentFromURL(path, *a))
            return docs[path]

    try:
        for line in stdin:
            req = json.loads(line)
            if req is None:
                break
            if req == "clear":
                for d in docs.values():
                    d.workbook_doc.close(True)
                docs.clear()
                print("true", flush=True)
                continue
            if "open" in req:
                for path in req["open"]:
                    d = Pool().loadComponentFromURL(
                        Path(path).as_uri(),
                        "_blank",
                        0,
                        tuple(
                            worker.prop(k, v)
                            for k, v in dict(
                                Hidden=True, MacroExecutionMode=0, UpdateDocMode=0
                            ).items()
                        ),
                    )
                    d.enableAutomaticCalculation(False)
                print("true", flush=True)
                continue
            try:
                rows = execute(Pool(), req)
            except Exception as e:
                if "cellsuno.cxx:4969" not in str(e):
                    raise
                # UNO rejected the write. Drop partially modified documents and charge the attempt.
                for d in docs.values():
                    d.workbook_doc.close(True)
                docs.clear()
                rows = [[{}, {"write_rejected": True}, None, None] for _ in req["jobs"]]
            print(json.dumps(rows, allow_nan=False), flush=True)
    finally:
        for d in docs.values():
            d.workbook_doc.close(True)
    return []


sys.stdin = io.StringIO("{}")
worker.execute = stream
worker.main()
