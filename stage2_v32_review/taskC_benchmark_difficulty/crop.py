from common import *
import auto_discover

auto_discover.Engine = Batch


def prepare(fid):
    path = ROOT / "private" / "crop" / fid
    path.mkdir(parents=True, exist_ok=True)
    src = path / "clean.xlsx"
    src.write_bytes(sanitize(fid))
    r, prod = discover_and_build(src, dict(local_development_authorized=True), 731)
    if not prod:
        print(r.get("reject"), r.get("attempts"))
        return
    for version, (m, states) in prod.items():
        save(path / (version + ".json"), m)
        for a in "HU":
            (path / (version + a + ".xlsx")).write_bytes(states[a][0])
    print(
        fid,
        [
            (k, len(v[0]["downstream"]), len(v[0].get("closure", [])))
            for k, v in prod.items()
        ],
    )


if __name__ == "__main__":
    save(ROOT / "source_hash.json", sourcehash())
    for i in "142":
        try:
            prepare("dev_0" + i)
        except Exception as e:
            print(repr(e))
