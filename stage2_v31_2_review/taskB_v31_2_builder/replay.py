from run import *
import os, uuid

BASE = Path(__file__).resolve().parent

out = BASE / "replay.json"
res = {}
for p in sorted(Path(BASE, "private").glob("dev*xlsx")):
    with tempfile.TemporaryDirectory() as d:
        q = Path(d) / (uuid.uuid4().hex + ".xlsx")
        q.write_bytes(p.read_bytes())
        prev = Path.cwd()
        os.chdir(d)
        for n in list(os.environ):
            if "MANIFEST" in n:
                os.environ.pop(n)
        r, products = discover_and_build(q, config, seed)
        os.chdir(prev)
        res[p.stem] = dict(
            target=r.get("target"),
            signatures=signatures(products),
            order=r.get("order"),
            seconds=r["seconds"],
            lo_calls=r["lo_calls"],
            reject=r.get("reject"),
        )
        save(out, res)
