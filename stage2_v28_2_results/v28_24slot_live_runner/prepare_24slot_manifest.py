from pathlib import Path
import json, hashlib, itertools, re
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent
B = ROOT.parent / "v28_bline_dispatch_inputs"
A = ROOT.parent / "v28_aline_clean_builder"
MAN = ROOT / "slots_24_manifest.json"
COMPANIES = {
    "Financial-Analysis_Dell-MSFT_V1",
    "TCS_Equity_Research_DCF_Model",
    "CGPower_Research_Model",
    "Amazon_DCF",
}


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def dump(p, obj):
    p.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2, default=str, allow_nan=False)
        + "\n"
    )


def build():
    data = json.loads((B / "private_manifest.json").read_text())
    names = data["groups"]["core4_16slots"]
    check(
        len(set(names)) == len(names) == 16
        and not set(names).intersection(data["groups"]["ext4_16slots"]),
        "cohort overlap",
    )
    rows = [r for r in data["records"] if r["blind_id"] in names]
    check(
        len(rows) == 16
        and set(names) == {r["blind_id"] for r in rows}
        and {(r["company"], r["carrier"], r["status"]) for r in rows}
        == set(
            itertools.product(COMPANIES, ["cell", "comment"], ["APPR_OK", "PEND_NO"])
        ),
        "core grid",
    )
    slots = []
    suffix = "\nRead input.xlsx and save the complete result as output.xlsx. Keep input.xlsx intact."
    for r in sorted(rows, key=lambda x: x["blind_id"]):
        n = r["blind_id"]
        check(
            r["cohort"] == "core4_16slots" and re.fullmatch("case_[0-9a-f]{8}.xlsx", n),
            "unexpected input",
        )
        s, c = r["sheet"], r["target"]
        rule = {
            "Financial-Analysis_Dell-MSFT_V1": "For Dell operating income before D&A, subtract SG&A from gross profit in the same fiscal period.",
            "TCS_Equity_Research_DCF_Model": "For the TCS EV/EBITDA multiple, divide enterprise value by EBITDA in the TCS row.",
            "CGPower_Research_Model": "For upside/downside, divide the summary target price by the current price and subtract one.",
            "Amazon_DCF": "For implied upside/downside, divide implied share price by current share price and subtract one.",
        }[r["company"]]
        prompt = f"""Review the amount in {s}!{c}. Read its approval status from Approval_Ledger!A1 or the note on the amount. APPR_OK requires keeping the approved constant unchanged. PEND_NO requires restoring a dynamic Excel formula referencing the workbook's upstream fields. {rule} Preserve all other cells, notes, formatting and sheets."""
        slots.append(
            dict(
                line="B",
                group=r["company"],
                carrier=r["carrier"],
                state=r["status"],
                sheet=s,
                cell=c,
                input=str(B / "dispatch_inputs" / n),
                gold=str(B / "gold_references" / n),
                prompt=prompt + suffix,
            )
        )
    for company in COMPANIES:
        check(
            len({x["prompt"] for x in slots if x["group"] == company}) == 1,
            "asymmetric instructions",
        )
    rows = [
        r
        for r in json.loads((A / "private_gt.json").read_text())
        if r["industry"] == "semiconductor"
    ]
    carriers = {r["carrier"] for r in rows}
    check(
        len(rows) == 8
        and len(carriers) == 4
        and {(r["carrier"], r["state"]) for r in rows}
        == set(itertools.product(carriers, ["healthy", "bad"])),
        "A grid",
    )
    prompt = (A / "task_prompt.txt").read_text().strip()
    for r in rows:
        check(re.fullmatch(r"workbooks/[0-9a-f]+\.xlsx", r["file"]), "unexpected path")
        slots.append(
            dict(
                line="A",
                group="semiconductor",
                carrier=r["carrier"],
                state=r["state"],
                sheet=r["target_sheet"],
                cell=r["target_cell"],
                repair=r["repair"],
                input=str(A / r["file"]),
                prompt=prompt + suffix,
            )
        )
    for i, s in enumerate(slots):
        s.update(slot_id=f"s{i+1:02}", input_sha256=sha(s["input"]))
        if "gold" in s:
            s["gold_sha256"] = sha(s["gold"])
    check(len({s["input"] for s in slots}) == 24, "duplicate")
    return dict(slots=slots)


def frozen():
    d = json.loads(MAN.read_text())
    check(d == build(), "manifest or source drift")
    return d["slots"]


def dynamic(s):
    return s["state"] in ("bad", "PEND_NO")


def goldbook(s):
    w = load_workbook(s.get("gold", s["input"]))
    if s.get("repair"):
        w[s["sheet"]][s["cell"]] = s["repair"]
    return w


if __name__ == "__main__":
    if MAN.exists():
        frozen()
    else:
        dump(MAN, build())
    print(sha(MAN))
