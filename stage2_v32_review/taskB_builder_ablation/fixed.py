from build_plus import *
import inspect


def extra(index=0):
    x = json.loads((ROOT32 / "plus.json").read_text())[index]
    seq = x["sequence"]
    src = inspect.getsource(discover_and_build)
    marker = "        for m in pool[:8]:"
    assert src.count(marker) == 1
    env = dict(globals(), seq=seq)
    exec(
        src.replace(
            marker,
            """        index={m["target"]:m for m in pool}
        pool=[index[t] for t in seq if t in index]
        for m in pool[:8]:""",
        ),
        env,
    )
    wait = locklo.wait
    r, files = env["discover_and_build"](
        DEV / (x["book"] + ".xlsx"), {"local_development_authorized": True}, x["seed"]
    )
    r["seconds"] -= locklo.wait - wait
    assert files and digest(files["B"][1]["U"][0]) == x["files"]["U"]
    folder = ROOT32 / "private" / ("fixed_extra" + str(index))
    folder.mkdir(exist_ok=True)
    for name, (_, states) in files.items():
        for tag, (z, _) in states.items():
            (folder / (("A" if name == "Astar" else "") + tag + ".xlsx")).write_bytes(z)
    save(
        ROOT32 / ("fixed_extra" + str(index) + ".json"),
        dict(
            seconds=r["seconds"],
            lo=r["lo"],
            attempts=r["attempts"],
            lo_runs=r["lo_calls"],
        ),
    )


if __name__ == "__main__":
    extra(int(sys.argv[1]))
