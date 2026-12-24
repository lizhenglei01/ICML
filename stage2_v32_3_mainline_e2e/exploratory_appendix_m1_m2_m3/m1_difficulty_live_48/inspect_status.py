from report import *
import time


def status():
    for p in models:
        ds = sorted((M / "slots").glob(p + "_*"))
        records = [load(d / "record.json") for d in ds if (d / "record.json").exists()]
        done = [d for d in ds if (M / "annotations" / (d.name + ".json")).exists()]
        waiting = [
            (d.name, round(time.time() - load(d / "start.json")["start"]))
            for d in ds
            if not (d / "record.json").exists()
        ]
        print(p, len(records), len(done), waiting)
        for d in done:
            r = detail(d, load(d / "record.json"), True)
            if "target" in r or r["K6"] == "REVIEW":
                print(d.name, r["failure"], r["K6"], r.get("after"))


if __name__ == "__main__":
    status()
