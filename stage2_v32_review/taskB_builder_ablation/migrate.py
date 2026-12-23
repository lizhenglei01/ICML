import evaluate_ablation_v32 as e, struct, time, json
from pathlib import Path


def restore(b, ts):
    z = bytearray(b)
    for sign, off in [(b"PK\x03\x04", 10), (b"PK\x01\x02", 12)]:
        i = z.find(sign)
        while i >= 0:
            z[i + off : i + off + 4] = ts
            i = z.find(sign, i + 4)
    return z


logs = list(map(json.loads, open("conversions.jsonl")))
for l in logs:
    if l["rep"]:
        continue
    files = e.prepare(e.HIST / "private" / l["folder"])[0]
    todo = [(k, b) for k, b in files.items() if k[-1].isdigit()]
    hashes = [x for x in l["hashes"] if x not in set(map(e.sha, files.values()))]
    assert len(todo) == len(hashes)
    for (k, b), h in zip(todo, hashes):
        src = Path("cache") / ("0" + h)
        for i in range(150):
            y, m, d, hr, mi, s = time.localtime(src.stat().st_mtime - i * 2)[:6]
            if (
                e.sha(
                    restore(
                        b,
                        struct.pack(
                            "<HH",
                            hr * 2048 + mi * 32 + s // 2,
                            (y - 1980) * 512 + m * 32 + d,
                        ),
                    )
                )
                == h
            ):
                (Path("cache") / ("0" + e.sha(b))).write_bytes(src.read_bytes())
                break
        else:
            raise ValueError(k)
    print(l["folder"], flush=True)
