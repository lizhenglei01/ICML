from score import *
import time

while True:
    paths = sorted(M.glob("slots/*/record.json"))
    for p in paths:
        if not (M / "annotations" / (p.parent.name + ".json")).exists():
            process(p.parent, load(p), True)
    if len(paths) == 48:
        break
    time.sleep(8)
