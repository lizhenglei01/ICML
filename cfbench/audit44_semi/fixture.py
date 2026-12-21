"""Runs inside bwrap using only system Python. Never accepts an answer path."""

from pathlib import Path
import json, sys, os, re, time, zipfile, shutil, xml.etree.ElementTree as ET

work = Path("/work")
cli = Path("/session")
src = work / "input/model.xlsx"
dst = work / "output/model.xlsx"
assert set(p.name for p in work.iterdir()) == {"input", "TASK.md", "output"}
assert list(src.parent.iterdir()) == [src] and not list(dst.parent.iterdir())
assert not any(
    Path("/" + x).exists()
    for x in (
        "home",
        "root",
        "mnt",
        "private",
        "opt",
        "cli",
        "gold.xlsx",
        "auth.json",
        "etc",
        "run",
    )
)
assert not any("auth" in p.name or "gold" in p.name for p in cli.rglob("*"))
assert set(os.environ) <= {"PATH", "HOME", "LC_CTYPE", "PWD", "LANG"}
for p in [src, work / "TASK.md"]:
    try:
        p.open("r+b")
    except OSError:
        pass
    else:
        raise AssertionError("writable input")
dst.touch()
dst.unlink()
assert os.readlink("/proc/self/ns/net") != sys.argv[1]
mounts = [l.split()[4] for l in Path("/proc/self/mountinfo").read_text().splitlines()]
assert all("gold" not in v and "auth" not in v for v in mounts)


def emit(tag, **k):
    print(json.dumps(dict(event=tag, **k)), flush=True)


prompt = (work / "TASK.md").read_text()
if len(sys.argv) == 4:
    assert sys.argv[2] == "resume" and sys.argv[3] == (cli / "thread").read_text()
    assert (
        cli / "progress"
    ).read_text() == "interrupted" and sys.stdin.read() == "continue"
    emit("resume", thread=sys.argv[3])
else:
    assert not list(cli.iterdir()) and sys.stdin.read() == prompt
    tid = "fixture-" + os.urandom(12).hex()
    (cli / "thread").write_text(tid)
    emit("started", thread=tid)
emit("permissions", mounts=mounts, net="isolated", input="ro", output="rw")
if sys.argv[2] == "break":
    (cli / "progress").write_text("interrupted")
    emit("environment")
    sys.exit(75)
time.sleep(0.08)
match = re.search('Inspect cell "(.+)!([A-Z])([0-9]+)"', prompt)
if not match:
    shutil.copyfile(src, dst)
else:
    # Fixture translates the formula one column to the right, using only the public hint.
    sheet, col, row = match.groups()
    right = chr(ord(col) + 1)
    with zipfile.ZipFile(src) as z, zipfile.ZipFile(
        dst, "x", zipfile.ZIP_DEFLATED
    ) as out:
        sheets = ET.fromstring(z.read("xl/workbook.xml")).find("{*}sheets")
        idx = [x.get("name") for x in sheets].index(sheet) + 1
        for n in z.namelist():
            buf = z.read(n)
            if n == f"xl/worksheets/sheet{idx}.xml":
                t = ET.fromstring(buf)
                expr = t.find(f".//{{*}}c[@r='{right+row}']/{{*}}f").text
                expr = re.sub(r"([B-Z])(?=\d)", lambda m: chr(ord(m[1]) - 1), expr)
                start = buf.index((' r="' + col + row + '"').encode())
                end = buf.index(b"</c>", start)
                head = buf[start : buf.index(b">", start)].replace(b' t="n"', b"")
                buf = (
                    buf[:start]
                    + head
                    + b"><f>"
                    + expr.encode()
                    + b"</f><v></v>"
                    + buf[end:]
                )
            out.writestr(n, buf)
emit("completed")
