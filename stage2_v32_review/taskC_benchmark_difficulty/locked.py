import subprocess, tempfile, fcntl, json
from engine import digest, Path, cells, key, num
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent
tempfile.tempdir = str(ROOT)


def save(p, x):
    p.write_text(json.dumps(x, default=str, ensure_ascii=False, allow_nan=False))


def calc(bs):
    cache = ROOT / "cache"
    cache.mkdir(exist_ok=True)
    paths = [cache / (digest(b) + ".json") for b in bs]
    todo = {p: b for p, b in zip(paths, bs) if not p.exists()}
    while todo:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            items = [todo.popitem() for _ in range(min(len(todo), 10))]
            fs = []
            for j, (p, b) in enumerate(items):
                f = d / (str(j) + ".xlsx")
                f.write_bytes(b)
                fs.append(str(f))
            with open("/tmp/icml_v32_lo.lock", "a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                subprocess.run(
                    [
                        "libreoffice",
                        "-env:UserInstallation=" + (d / "profile").as_uri(),
                        "--headless",
                        "--convert-to",
                        "xlsx",
                        "--outdir",
                        str(d / "out"),
                        *fs,
                    ],
                    capture_output=True,
                    check=True,
                    timeout=100,
                )
            for j, (p, b) in enumerate(items):
                w = load_workbook(d / "out" / (str(j) + ".xlsx"), data_only=True)
                errors = [key(c) for c in cells(w) if c.data_type == "e"]
                if errors:
                    from engine import FormulaErrors

                    raise FormulaErrors(
                        {key(c): c.value for c in cells(w) if c.data_type == "e"}
                    )
                save(p, {key(c): c.value for c in cells(w)})
    return [json.loads(p.read_bytes()) for p in paths]
