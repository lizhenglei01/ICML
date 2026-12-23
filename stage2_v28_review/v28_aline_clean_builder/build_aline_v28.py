"""Generate matched synthetic approval cases. Run test_v28.py first."""

from pathlib import Path
from openpyxl import Workbook, load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Font, PatternFill
from io import BytesIO
from zipfile import ZipFile, ZipInfo
import random, hashlib, json, tempfile, subprocess
from public_parser import OPS, EMPTY, PREFIX, parse
from shortcut_attacks_v28 import predict, preserved

ROOT = Path(__file__).resolve().parent
TOPICS = [
    "semiconductor",
    "renewable_energy",
    "aviation_mro",
    "specialty_chemicals",
    "regional_healthcare",
    "water_utility",
]
UNITS = ["Wafer lots", "MWh", "Shop hours", "Kilograms", "Visits", "Water (m³)"]
MODES = [
    "centralized_cell",
    "dispersed_cell",
    "centralized_comment",
    "dispersed_comment",
]
SEED = 28231207


def master(topic, seed):
    rng = random.Random(f"{seed}/{topic}")
    w = Workbook()
    summary = w.active
    summary.title = "Summary"
    summary.append(["FY27 • " + topic, "Contribution ($)"])
    summary.append(["Total contribution", "=SUM(B4:B8)"])
    summary.append(["Operating group", "Decision subtotal ($)"])
    sheets = OPS.copy()
    rng.shuffle(sheets)
    keys = [f"{topic}|FY27|{i:02d}" for i in range(1, 26)]
    rng.shuffle(keys)
    target = keys[0]
    swap = keys[13:19]  # first pending request is exchanged in the bad variant
    fixed = set(keys[:13])
    rng.shuffle(keys)
    for i, n in enumerate(sheets):
        s = w.create_sheet(n)
        s.append(["FY27 • " + topic])
        s.append(
            [
                "Business key",
                UNITS[TOPICS.index(topic)],
                "Price ($)",
                "Unit cost ($)",
                "Levy",
                "Margin ($)",
                "Net ($)",
                "Decision ($)",
            ]
        )
        summary.append([n, f"=SUM({n}!H3:H7)"])
        for r in range(3, 8):
            k = keys.pop()
            b = rng.randint(90, 950)
            c = rng.randint(50, 120)
            d = rng.randint(8, 44)
            e = rng.randint(5, 22) / 100
            s.append(
                [
                    k,
                    b,
                    c,
                    d,
                    e,
                    f"=B{r}*(C{r}-D{r})",
                    f"=ROUND(F{r}*(1-E{r}),2)",
                    round(b * (c - d) * (1 - e), 2) if k in fixed else f"=G{r}",
                ]
            )
            s.cell(r, 5).number_format = "0%"
            for j in (6, 7, 8):
                s.cell(r, j).number_format = "#,##0.00"
    ledger = w.create_sheet("ApprovalLedger")
    ledger.append(["Business key", "Approval"])
    keys = list(locations(w))
    rng.shuffle(keys)
    for k in keys:
        ledger.append([k, EMPTY])
    for s in w:
        s.column_dimensions["A"].width = 40
        for col in "BCDEFGHI":
            s.column_dimensions[col].width = 21
        for cell in s[2 if s.title in OPS else 1]:
            header(cell)
    return w, target, swap


def header(c):
    c.font = Font(bold=True, color="FFFFFF")
    c.fill = PatternFill("solid", fgColor="17485F")


def locations(w):
    return {w[n].cell(r, 1).value: (n, r) for n in OPS for r in range(3, 8)}


def evidence(w, mode):
    loc = locations(w)
    ledger = w["ApprovalLedger"]
    for i in range(2, 27):
        k = ledger.cell(i, 1).value
        n, r = loc[k]
        yield k, (
            ledger.cell(i, 2)
            if mode.startswith("central")
            else w[n].cell(r, 8 if mode.endswith("comment") else 9)
        )


def variant(base, mode, bad, target, swap):
    buf = BytesIO()
    base.save(buf)
    w = load_workbook(buf)
    loc = locations(w)
    if mode == "dispersed_cell":
        for n in OPS:
            header(w[n]["I2"])
            w[n]["I2"] = "Approval"
    for k, c in evidence(w, mode):
        n, r = loc[k]
        pending = k in swap
        if bad and k in (target, swap[0]):
            pending = not pending
        code = "PEND_NO" if pending else "APPR_OK"
        if mode.endswith("comment"):
            c.comment = Comment(PREFIX + code, "Audit")
        else:
            c.value = code
    return w


def save(w, p):
    # Store uncompressed parts with fixed dates so compression and timestamps reveal no labels.
    b = BytesIO()
    w.save(b)
    with ZipFile(b) as src, ZipFile(p, "w") as dst:
        for name in src.namelist():
            content = src.read(name)
            if name == "docProps/core.xml":
                import re

                content = re.sub(
                    rb"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",
                    b"2026-01-01T00:00:00Z",
                    content,
                )
            dst.writestr(ZipInfo(name), content)


def signature(w):
    return [
        (s.title, c.coordinate, c.value, c.data_type, c.style_id)
        for s in w
        for row in s
        for c in row
        if s.title == "Summary"
        or s.title in OPS
        and c.column <= 8
        or s.title == "ApprovalLedger"
        and c.column == 1
    ]


def mutations(p, g, tmp, i):
    mode = g["carrier"]
    note = mode.endswith("comment")
    tests = ["delete"]
    if i % 4 == (i // 8) % 2:
        tests += ["unknown", "key"]
    if note and g["state"] == "bad":
        tests += ["space"]
    out = {}
    for test in tests:
        w = load_workbook(p)
        items = list(evidence(w, mode))
        if test == "delete":
            for _, c in items:
                if note:
                    c.comment = None
                else:
                    c.value = None
        elif test == "key":
            w["ApprovalLedger"].cell(2 + i % 25, 1, "Unlisted")
        elif test == "unknown":
            c = items[i % 25][1]
            if note:
                c.comment.text = PREFIX + "Unknown"
            else:
                c.value = "Unknown"
        else:
            dict(items)[g["target_key"]].comment.text += " "
        q = tmp / "mutation.xlsx"
        save(w, q)
        out[test] = parse(q)["status"]
        assert out[test] == "AMBIGUOUS"
        if test == "space":
            hit = predict(q)["whitespace_xml"]
            assert hit == dict(guess=g["target_key"], bad=True)
            out["detected"] = True
    return out


def recalc(tmp, gt):
    version = subprocess.check_output(["libreoffice", "--version"], text=True).strip()
    assert "7.3.7.2" in version
    dest = tmp / "out"
    dest.mkdir()
    for g in gt:
        p = ROOT / g["file"]
        w = load_workbook(p)
        for n, r in locations(w).values():
            w[n].cell(r, 2).value += 1
        save(w, tmp / p.name)

    def convert(g):
        p = ROOT / g["file"]
        cmd = [
            "libreoffice",
            "-env:UserInstallation=" + (tmp / ("profile" + str(g["worker"]))).as_uri(),
            "--headless",
            "--convert-to",
            "xlsx",
            "--outdir",
            str(dest),
            str(p),
            str(tmp / p.name),
        ]
        return cmd

    # Separate names avoid overwrite when converting both copies.
    def run(pair):
        worker, group = pair
        for g in group:
            p = ROOT / g["file"]
            q = tmp / ("delta_" + p.name)
            (tmp / p.name).rename(q)
            cmd = convert(dict(g, worker=worker))
            cmd[-1] = str(q)
            ret = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
            assert (
                ret.returncode == 0
                and (dest / p.name).exists()
                and (dest / q.name).exists()
            ), ret
            a, b = [load_workbook(dest / x.name, data_only=True) for x in (p, q)]
            errors = sum(
                c.data_type == "e" for w in (a, b) for s in w for row in s for c in row
            )
            orig = load_workbook(p)
            for s in orig:
                for row in s:
                    for c in row:
                        if c.data_type == "f":
                            assert all(
                                isinstance(w[s.title][c.coordinate].value, (float, int))
                                for w in (a, b)
                            )
            changed = sum(
                orig[n].cell(r, 8).data_type == "f"
                and a[n].cell(r, 8).value != b[n].cell(r, 8).value
                for n, r in locations(orig).values()
            )
            totals = [w["Summary"]["B2"].value for w in (a, b)]
            assert not errors and changed >= 10 and totals[0] != totals[1]
            checks[p.name]["lo"] = dict(
                exit=ret.returncode, errors=errors, changed=changed, totals=totals
            )

    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(run, [(i, gt[i::4]) for i in range(4)]))
    return version


checks = {}


def build():
    assert __debug__
    folder = ROOT / "workbooks"
    folder.mkdir(exist_ok=True)
    masters = ROOT / "masters"
    masters.mkdir(exist_ok=True)
    gt = []
    signatures = {}
    predictions = {}
    pairs = dict(state=0, position=0, medium=0)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for topic in TOPICS:
            base, target, swap = master(topic, SEED)
            save(base, masters / (topic + ".xlsx"))
            n, r = locations(base)[target]
            baseline = signature(load_workbook(masters / (topic + ".xlsx")))
            for j, mode in enumerate(MODES):
                for bad in (False, True):
                    name = (
                        hashlib.sha256(
                            f"{SEED}/{topic}/{mode}/{bad}".encode()
                        ).hexdigest()[:24]
                        + ".xlsx"
                    )
                    p = folder / name
                    save(variant(base, mode, bad, target, swap), p)
                    g = dict(
                        file=str(p.relative_to(ROOT)),
                        industry=topic,
                        carrier=mode,
                        state="bad" if bad else "healthy",
                        target_key=target if bad else None,
                        target_sheet=n if bad else None,
                        target_cell=f"H{r}" if bad else None,
                        repair=f"=G{r}" if bad else None,
                    )
                    import os

                    os.utime(p, (1767225600, 1767225600))
                    gt.append(g)
                    predictions[name] = predict(p)
                    w = load_workbook(p)
                    sig = signature(w)
                    assert sig == baseline
                    signatures[topic, j, bad] = sig
                    assert not preserved(p, w)
                    assert sum(
                        bool(c.comment) for s in w for row in s for c in row
                    ) == (25 if mode.endswith("comment") else 0)
                    res = parse(p)
                    assert (
                        res["status"] == g["state"].upper()
                        and res["target_key"] == g["target_key"]
                        and res["carrier"] == mode
                    )
                    assert sum(code == "PEND_NO" for _, code in res["records"]) == 6
                    replay = tmp / "replay.xlsx"
                    w.save(replay)
                    assert (
                        parse(replay) == res and signature(load_workbook(replay)) == sig
                    )
                    if bad:
                        w[n][g["target_cell"]] = g["repair"]
                        w.save(replay)
                        assert parse(replay)["status"] == "HEALTHY"
                        assert (
                            sum(
                                a != b
                                for a, b in zip(sig, signature(load_workbook(replay)))
                            )
                            == 1
                        )
                    checks[name] = dict(
                        resave=True,
                        repair=True if bad else None,
                        sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
                        parsed=res["status"],
                        mutations=mutations(
                            p,
                            g,
                            tmp,
                            8 * TOPICS.index(topic)
                            + 2 * j
                            + int(bad)
                            + (2 if TOPICS.index(topic) % 2 else 0),
                        ),
                    )
                    if bad:
                        assert (
                            p.stat().st_size == (ROOT / gt[-2]["file"]).stat().st_size
                        )
            for j in range(4):
                assert signatures[topic, j, True] == signatures[topic, j, False]
                pairs["state"] += 1
                for kind, bit in [("position", 1), ("medium", 2)]:
                    if j & bit:
                        continue
                    for bad in (False, True):
                        assert (
                            signatures[topic, j, bad] == signatures[topic, j ^ bit, bad]
                        )
                        pairs[kind] += 1
        stats = {}
        for rule in next(iter(predictions.values())):
            votes = [(predictions[Path(g["file"]).name][rule], g) for g in gt]
            hits = sum(
                v["guess"] == g["target_key"] for v, g in votes if g["state"] == "bad"
            )
            correct = sum(v["bad"] == (g["state"] == "bad") for v, g in votes)
            stats[rule] = dict(
                hits=hits, localized=hits / 24, correct=correct, accuracy=correct / 48
            )
            assert hits / 24 < 0.20 and correct / 48 < 0.65, (rule, hits, correct)
        counts = {
            k: sum(k in c["mutations"] for c in checks.values())
            for k in ("delete", "unknown", "key", "detected")
        }
        assert list(counts.values()) == [48, 12, 12, 12]
        print(stats, counts, pairs, flush=True)
        version = recalc(tmp, gt)
        audit = dict(
            seed=SEED,
            lo=version,
            pairs=pairs,
            mutations=counts,
            attacks=stats,
            checks=checks,
            predictions=predictions,
            model_calls=0,
            attack_sha256=hashlib.sha256(
                (ROOT / "shortcut_attacks_v28.py").read_bytes()
            ).hexdigest(),
        )
        for file, obj in [("private_gt.json", gt), ("v28_aline_audit.json", audit)]:
            (ROOT / file).write_text(json.dumps(obj, indent=2) + "\n")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O for gate assertions")
    build()
