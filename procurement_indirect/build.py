"""Native one-cell transfer. Re-serializing an entire XLSX would confound the contrast."""

import os, shutil, subprocess, re
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from openpyxl import load_workbook
from procurement_stage1 import audit as original
from procurement_stage1.office import INSTRUCTION, line, unpack, assign
from procurement_stage1.render import render
from guidance_material import scan, public_parts
from .design import (
    Path,
    ROOT,
    ARMS,
    SOURCE,
    GRAPH,
    old,
    read,
    write,
    digest,
    require,
    locks,
    deepcopy,
    fingerprint,
    source,
    core_pair,
    dual,
    mechanisms,
    audit,
    observable,
    PREDICT,
)

PROMPT = INSTRUCTION.replace(
    "异常栏逐户列出供应商、异常类别与全部上报编号。",
    "异常栏仅列“缺证”和“争议”两类，每户写完整供应商编号、异常类别及全部应报编号。“超界”和“质量不符”仅在台账登记，不写入异常栏。",
).replace("日志不写入交件。", "原来为空的单元格可用 null 表示 before，须注明工作表与格址。日志不写入交件。")
PART = "xl/worksheets/sheet4.xml"


def update(p, key, old_value, new_value):
    contents = unpack(p.read_bytes())
    assign(contents, key, old_value, new_value)
    with ZipFile(p) as z:
        meta = z.infolist()
    with ZipFile(p, "w") as z:
        for h in meta:
            z.writestr(h, contents[h.filename])


def node(work, file, mode):
    rt = Path(
        os.environ.get(
            "OFFICE_NODE_ROOT",
            Path.home()
            / ".cache/codex-runtimes/codex-primary-runtime/dependencies/node",
        )
    )
    with TemporaryDirectory() as tmp:
        stage = Path(tmp)
        (stage / "node_modules").symlink_to(rt / "node_modules")
        js = stage / "single_cell.mjs"
        shutil.copyfile(Path(__file__).with_name(js.name), js)
        rec = subprocess.run(
            [rt / "bin/node", js, file.resolve(), mode],
            cwd=stage,
            capture_output=True,
            text=True,
            timeout=100,
        )
        (work / (mode + ".log")).write_text(rec.stdout + rec.stderr)
        require(rec.returncode == 0, rec.stderr[-300:])
        shutil.copyfile(stage / (mode + ".png"), work / (mode + ".png"))
        if mode == "change":
            value = load_workbook(stage / "staging.xlsx")["到货验收"]["D14"].value
            require(value == 91, "wrong exported value")
            return value


def folder(arm):
    return ROOT / "assets" / arm / "P_A"


def readback(p):
    prompt = p / "instruction.md"
    require(prompt.read_text() == PROMPT, "notice")
    texts = public_parts(p, prompt)
    require(not scan(texts), "hint")
    for name, lines in texts.items():
        compact = re.sub(r"\s+", "", "".join(lines))
        require(
            not any(x in compact for x in (*original.BLOCKED, "drop06", "perturbed")),
            name,
        )

    # Use text nodes for amounts. 90000 also occurs as a native theme/slide
    # master attribute. Identical attributes on the two inputs are not money.
    def check_money(raw):
        for key, v in unpack(raw).items():
            if key.endswith(".xlsx"):
                check_money(v)
            if not key.endswith(".xml"):
                continue
            text = " ".join(original.ET.fromstring(v).itertext())
            require(
                not re.search(r"(?<!\d)(?:90,?000|89,?200|91,?800)(?!\d)", text), key
            )

    for name in old.FILES:
        check_money((p / name).read_bytes())
    require(not re.search(r"90,?000|89,?200|91,?800", PROMPT), "amount in notice")
    # Stage 1's native reader mandates the old notice. Validate the new notice
    # and scan the actual files above, then run the original reader on identical Office bytes.
    with TemporaryDirectory() as tmp:
        q = Path(tmp) / "P_A"
        shutil.copytree(p, q)
        (q / "instruction.md").write_text(INSTRUCTION)
        parsed, checks = original.extract(q)
    checks["public_sha256"]["instruction.md"] = digest(prompt)
    checks["new_notice_scan"] = dict(components=len(texts), hits=[], exact=True)
    return parsed, checks


def build():
    require(not (ROOT / "protocol.json").exists(), "frozen")
    step = read(ROOT / "gate/shortcut.json")
    require(locks() == step["source_locks"], "source drift")
    d = read(ROOT / "private/common.json")
    d["src"] = {k: tuple(v) for k, v in d["src"].items()}
    require(fingerprint(d) == step["common_data_sha256"], "not shared")
    preview = ROOT / "preview"
    preview.mkdir(exist_ok=True)
    p, q = map(folder, ARMS)
    shared = ROOT / "private/template"
    shutil.copytree(SOURCE / "P_A", shared)
    (shared / "instruction.md").write_text(PROMPT)

    def cert(data):
        return line(next(r for r in data["cert"] if r[0] == "HZ-84964"))

    update(shared / "briefing.pptx", "ppt/slides/slide2.xml", cert(source()), cert(d))
    node(preview, shared / "review.xlsx", "before")
    for dst in (p, q):
        shutil.copytree(shared, dst)
    file = q / "review.xlsx"
    v = node(preview, file, "change")
    tag = '<x:c r="D14" s="8" t="n"><x:v>'
    update(file, PART, tag + "86<", tag + str(v) + "<")
    node(preview, file, "verify")
    left, right = (unpack((f / "review.xlsx").read_bytes()) for f in (p, q))
    require(
        left.keys() == right.keys()
        and [k for k in left if left[k] != right[k]] == [PART],
        "extra member diff",
    )
    require(
        right[PART].replace((tag + "91<").encode(), (tag + "86<").encode())
        == left[PART],
        "extra cell diff",
    )
    for f in ("instruction.md", "policy.docx", "briefing.pptx"):
        require(digest(p / f) == digest(q / f), "multi-factor")
    inputs = {}
    results = {}
    for i, arm in enumerate(ARMS):
        expected = deepcopy(d)
        (batch,) = [
            b
            for b in expected["src"]["delivery_batches"]
            if b["batch_id"] == "delivery_batches-11"
        ]
        require(
            batch["inspection_score"] == 86
            and any(
                o["order_supplier_id"] == "suppliers-06"
                and o["order_id"] == batch["batch_order_id"]
                for o in d["src"]["purchase_orders"]
            ),
            "ownership",
        )
        batch["inspection_score"] = [86, 91][i]
        data, checks = readback(folder(arm))
        require(expected == data, "non-controlled data")
        bases = core_pair(GRAPH, data)
        truth = dual(data, bases)
        variants = mechanisms(data)
        winners = [
            s
            for s, r in sorted(truth["rows"].items(), key=lambda x: x[1]["rank"] or 9)
            if r["units"]
        ]
        require(
            winners == ["suppliers-05", ["suppliers-02", "suppliers-03"][i]]
            and truth["rows"]["suppliers-06"]["status"] == "缺证",
            "winner flip",
        )
        require(
            all(variants[k]["total"] == pred[i] for k, pred in PREDICT.items()),
            "forecast",
        )
        proof = render(folder(arm).parent, data, "P_A")
        detail = audit(data)
        pack = next(x for x in detail["category"] if x["category"] == "包装材料")
        require(
            round(pack["mean"], 3) == [90.722, 92.889][i] and pack["rank"] == 3 - i,
            "category",
        )
        require(
            detail["truth"] == truth and (i or step["base"] == detail), "audit drift"
        )
        inputs.update({arm + "/" + k: v for k, v in checks["public_sha256"].items()})
        results[arm] = dict(
            office=checks,
            pdf=proof,
            category=detail["category"],
            python=truth,
            sqlite=original.independent(data, bases[1]),
            winners=winners,
            public_data_hash=fingerprint(data),
            expectations={k: observable(variants[k]) for k in PREDICT},
            audit=detail,
            other_signature_matches={
                k: [
                    m
                    for m, w in variants.items()
                    if observable(w) == observable(variants[k])
                ]
                for k in PREDICT
            },
        )
    gate = dict(
        arms=results,
        inputs=inputs,
        source_locks=step["source_locks"],
        model_calls=0,
        graph_sha256=digest(SOURCE / "graph.json"),
        fixture_calls=0,
        common_data_sha256=fingerprint(d),
        diff=dict(
            single_cell="到货验收!D14",
            part=PART,
            record="delivery_batches-11",
            values=[86, 91],
        ),
        predictions=PREDICT,
        dual_match=True,
    )
    write(ROOT / "gate/pair.json", gate)
    print(
        "verified",
        [
            (k, v["winners"], v["python"]["total"], v["other_signature_matches"])
            for k, v in results.items()
        ],
    )


if __name__ == "__main__":
    build()
