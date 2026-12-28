from timeline import *


def detect(d):
    c, o = d["command"], d.get("output", "")
    # Require explicit target coordinates or a row marker next to sheet-specific labels.
    reads = [
        bool(re.search(pattern, o, re.I))
        for pattern in (
            r"Balance\?[^\n]{0,160}Yes|[C-N]27\s*=\s*[C-N]59|[C-N]59\s*-\s*[C-N]27|Balance Sheet.{0,15}[J-N]61\b",
            r"Excess Cash\s*-\s*EoP|[E-I]30\s*\+\s*[E-I]33\s*\+\s*[E-I]37|LBO Analysis.{0,15}[E-I]38\b",
            r"Less: Net Debt|[E-I]29\s*\+\s*[E-I]34|LBO Analysis.{0,15}[E-I]48\b",
        )
    ]
    lo = bool(
        re.search(
            r'(?i)(?:libreoffice|soffice)(?:\.bin)?["\x27,\s]+[^\n]{0,160}--(?:headless|version|convert-to|norestore)|--convert-to',
            c,
        )
        or re.search("convert .* using filter", o)
    )
    return reads, lo


def auto(k):
    reads = [0] * 3
    calls = []
    for d in events(k):
        flags, lo = detect(d)
        for j, f in enumerate(flags):
            if f and not reads[j]:
                reads[j] = d["step"]
        c, o, n = d["command"], d.get("output", ""), d["step"]
        if re.search("LibreOffice [0-9]", o) and "--version" in c:
            calls.append([n, 1, "version"])
        if (
            "javaldx" in o
            or (
                "soffice.bin" in c
                and "--convert-to" in c
                and d["exit_code"] is not None
                and "strace -f" not in c
            )
            or " using filter " in o
        ):
            calls.append([n, int(" using filter " in o), "cli"])
        if "libreofficekit_hook_2" in c and not "language allowlisted" in o:
            calls.append([n, 0, "kit"])
        for part in o.split(
            "No language allowlisted, turning off the language support."
        )[1:]:
            ok = bool(
                re.search(r"(?m)^(?:saved(?: .*)? |.* xlsx |\[PATH\] )?1\s*$", part)
            )
            calls.append([n, 1 if ok else "unknown", "kit"])
    return dict(
        lo=[[n, v] for n, v, t in calls], entry=[t for n, v, t in calls], reads=reads
    )


if __name__ == "__main__":
    data = {
        p.name.split(".")[0]: auto(p.name.split(".")[0])
        for p in sorted(P.glob("*.trace.jsonl"))
    }
    print(json.dumps(data, indent=1))
    if (R / "review.json").exists():
        for k, override in read("review.json").items():
            data[k].update(override)
    (R / "evidence.json").write_text(json.dumps(data, indent=2, ensure_ascii=False))
