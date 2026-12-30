"""Additional TAR and ODS inventory, restricted to project and archived dataset roots."""

from collections import Counter
from pathlib import Path
import zipfile, tarfile, re, json, sys, subprocess, hashlib

D = Path(__file__).resolve().parent


def summarize(paths):
    counts = Counter()
    ledger = json.loads((D / "ledger.json").read_text())
    for p in paths:
        if not p.startswith(("<DATA>/", "<POOL>/")):
            continue
        ext = p.lower()
        if ext.endswith(".ods"):
            counts["ods"] += 1
            try:
                with zipfile.ZipFile(p) as z:
                    b = z.read("content.xml")
                    if (
                        len(re.findall(rb"<table:table[ >]", b)) >= 3
                        and b.count(b"table:formula=") >= 150
                    ):
                        counts["ods_qualified"] += 1
            except Exception:
                counts["ods_unreadable"] += 1
        if ext.endswith((".tar", ".tar.gz", ".tar.xz", ".tar.bz2")):
            counts["tar"] += 1
            try:
                with tarfile.open(p) as t:
                    for m in t:
                        if m.isfile() and m.name.lower().endswith(
                            (".xlsx", ".xlsm", ".xls", ".ods")
                        ):
                            counts["tar_workbooks"] += 1
                            if (
                                m.size < 64 * 1024**2
                                and hashlib.sha256(t.extractfile(m).read()).hexdigest()
                                in ledger
                            ):
                                counts["already_counted"] += 1
            except Exception:
                counts["tar_unreadable"] += 1
        if ext.endswith(".xls"):
            counts["legacy_xls"] += 1
            if "v33_overnight" in p:
                counts["legacy_v33"] += 1
    return counts


if __name__ == "__main__":
    paths = (
        Path(sys.argv[1]).read_text().splitlines()
        if len(sys.argv) > 1
        else subprocess.run(
            [
                "find",
                "<DATA>",
                "<POOL>",
                "-type",
                "f",
                "(",
                "-iname",
                "*.tar*",
                "-o",
                "-iname",
                "*.ods",
                "-o",
                "-iname",
                "*.xls",
                ")",
                "-print",
            ],
            capture_output=True,
            text=True,
        ).stdout.splitlines()
    )
    print(json.dumps(summarize(paths), sort_keys=True, indent=2))
