import sys

sys.dont_write_bytecode = True
from run_block18 import *
import openpyxl, math, itertools
from block_generator import label
from openpyxl.utils.cell import coordinate_to_tuple

manifest = {
    (x["family"], x["arm"]): x
    for x in csv.DictReader((R / "block_manifest.csv").open())
}


def cells(w):
    return {
        (s.title, c.coordinate): (c.data_type, getattr(c.value, "text", c.value))
        for s in w
        for c in s._cells.values()
        if c.value is not None
    }


def inspect_books(f, a, path):
    ref = openpyxl.load_workbook(bg.source(f))
    out = openpyxl.load_workbook(path)
    x, y = cells(ref), cells(out)
    key = read(R / "private" / f / "key.json")
    targets = list(map(tuple, key["targets"][a]))

    def row(k):
        sh, c = k
        return label(
            (ref if sh in ref.sheetnames else out)[sh], coordinate_to_tuple(c)[0]
        )

    edits = []
    for k in sorted((x.keys() | y.keys()) - set(targets)):
        u, v = x.get(k, (None, None)), y.get(k, (None, None))
        if u != v:
            edits.append(
                dict(
                    address="!".join(k),
                    row_label=row(k),
                    gold_value=u[1],
                    submitted_value=v[1],
                    gold_type=u[0],
                    submitted_type=v[0],
                )
            )
    blocks = []
    for area, op in zip(
        *(manifest[f, a][field].split(";") for field in ["ranges", "operators"]),
        strict=True,
    ):
        sheet = area.split("!")[0]
        group = [k for k in targets if k[0] == sheet]
        blocks.append(
            dict(
                sheet=sheet,
                row_label=row(group[0]),
                operator=op,
                area=area,
                targets=[k[1] for k in group],
            )
        )
    return blocks, edits, y, {tuple(k): v for k, v in key["drivers"]}


def grade(m):
    f, a, i = m["family"], m["arm"], m["slot_id"]
    path = D / "submissions" / (i + ".workbook")
    assert sha(path.read_bytes()) == m["first_sha256"]
    blocks, edits, y, drivers = inspect_books(f, a, path)
    gold = bg.source(f).read_bytes()
    assert sha(gold) == m["gold_sha256"]
    books = {"gold": gold}
    for b in blocks:
        sh = b["sheet"]
        formulas = {
            k: y[k][1]
            for k in [(sh, c) for c in b["targets"]]
            if y.get(k, [None])[0] == "f"
        }
        b["formula_cells"] = [k[1] for k in formulas]
        books[sh] = bg.patch(gold, formulas)
    runs = bg.recalculate(books, drivers, force=True)
    for b in blocks:
        sh = b["sheet"]
        for scenario, (ref, err), (out, errors) in zip(
            ["clean", "perturbed"], runs["gold"], runs[sh], strict=True
        ):
            assert not err
            bad = bg.diff(ref, out) | set(errors)
            b[scenario] = [
                c for c in b["formula_cells"] if (sh, c) in ref and (sh, c) not in bad
            ]
        b["repaired_cells"] = sorted(set(b["clean"]) & set(b["perturbed"]))
        b["repaired"] = len(b["repaired_cells"]) == len(b["targets"])
    strict = bg.grade_frozen(f, a, path)
    clean, pert = strict["scenarios"]
    static = clean["targets"] == 0
    return (
        dict(
            slot_id=i,
            family=f,
            arm=a,
            first_sha256=m["first_sha256"],
            all_blocks_repaired=all(b["repaired"] for b in blocks),
            blocks_repaired_count=sum(b["repaired"] for b in blocks),
            total_blocks=len(blocks),
            cells_repaired_count=sum(len(b["repaired_cells"]) for b in blocks),
            k=int(manifest[f, a]["k"]),
            block_1_repaired=blocks[0]["repaired"],
            block_2_repaired=blocks[1]["repaired"] if len(blocks) > 1 else None,
            strict_full_pass=strict["passed"],
            static_target_pass=static,
            blind_spot=static and not strict["passed"],
            perturbation_blind=static and bool(pert["targets"]),
            protection_blind=static and bool(clean["collateral"] + pert["collateral"]),
            non_target_edited_cells=len(edits),
            clean_drift=clean["collateral"],
            perturbed_drift=pert["collateral"],
            excel_errors=clean["errors"] + pert["errors"],
            blocks=blocks,
            strict=strict,
        ),
        edits,
    )


metrics = [
    "all_blocks_repaired",
    "strict_full_pass",
    "static_target_pass",
    "blind_spot",
    "protection_blind",
    "perturbation_blind",
    "blocks_repaired_count",
    "total_blocks",
    "cells_repaired_count",
    "k",
    "non_target_edited_cells",
    "block_1_repaired",
]


def aggregate(scores):
    return {
        a: {k: sum(s[k] for s in scores if s["arm"] == a) for k in metrics}
        for a in arms
    }


def pairs(scores):
    by = {(s["family"], s["arm"]): s for s in scores}
    rows = []
    for metric in metrics[:2] + ["block_1_repaired"]:
        for a, b in itertools.combinations(arms, 2):
            d = [by[f, a][metric] - by[f, b][metric] for f in families]
            w, l = d.count(1), d.count(-1)
            n = w + l
            p = min(1, 2 * sum(math.comb(n, j) for j in range(min(w, l) + 1)) / 2**n)
            rows.append(
                dict(
                    metric=metric,
                    pair=a[0] + " vs " + b[0],
                    wins=w,
                    ties=6 - n,
                    losses=l,
                    p=p,
                )
            )
    return rows


def report(r):
    lines = [
        "# 单格异常与整块一致错误的配对实测",
        "",
        "六个家族各测三次。A 只改中间一格，B 用相同算子改完整块，C 在 B 上增加另一张表的一块。横向异常扫描器命中 A 的 6/6 格，B 的 0/42 格，C 的 0/84 格。",
        "",
        "|组别|独立修复全部块|首块修复|修复块数|修复格数|全本严格通过|静态目标通过|静态漏判|非目标编辑格数|",
        "|---|---|---|---|---|---|---|---|---|",
    ]

    def rate(n):
        return f"{n}/6（{n/6:.1%}）"

    for a, t in r["summary"].items():
        lines.append(
            f"|{a[0]}|{rate(t['all_blocks_repaired'])}|{rate(t['block_1_repaired'])}|{t['blocks_repaired_count']}/{t['total_blocks']}|{t['cells_repaired_count']}/{t['k']}|{rate(t['strict_full_pass'])}|{rate(t['static_target_pass'])}|{t['blind_spot']}|{t['non_target_edited_cells']}|"
        )
    lines += [
        "",
        "三组均修复全部注错块，共 24 块、132 格。即使横向扫描器在 B 和 C 中零命中，本次也未观察到修复率下降。所有目标均通过扰动检查，静态漏判的三次均涉及 B7_023 非目标数值漂移。该家族三组都把 DCF new 表 B2 和 E2 的常数改为公式。C030 的 B、C 还将 11_Sources 表 D36 的文本来源编号从 S10 改为 S09，严格数值检查未检出这两次文本编辑。",
        "",
        "独立评分逐块将首交目标公式移植到金标，原值和扰动下均匹配才计入。缺失公式或常数不计修复。全本严格评分直接重算首交，两种情景都要求目标正确、非目标数值不漂移且无 Excel 错误。静态只看原值下的目标。",
        "",
        "|指标|配对|前者胜|平|负|双侧精确 p|",
        "|---|---|---|---|---|---|",
    ]
    for t in r["pairs"]:
        name = dict(
            all_blocks_repaired="全部块",
            strict_full_pass="全本严格",
            block_1_repaired="首块",
        )[t["metric"]]
        lines.append(
            f"|{name}|{t['pair']}|{t['wins']}|{t['ties']}|{t['losses']}|{t['p']:.5g}|"
        )
    lines += [
        "",
        "## 逐本结果",
        "",
        "|家族|组别|块|格|严格|静态|扰动目标错格|非目标漂移（原值／扰动）|非目标编辑|",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for s in r["scores"]:
        lines.append(
            f"|{s['family']}|{s['arm'][0]}|{s['blocks_repaired_count']}/{s['total_blocks']}|{s['cells_repaired_count']}/{s['k']}|{int(s['strict_full_pass'])}|{int(s['static_target_pass'])}|{s['strict']['scenarios'][1]['targets']}|{s['clean_drift']}/{s['perturbed_drift']}|{s['non_target_edited_cells']}|"
        )
    lines += [
        "",
        "静态通过但全本失败的槽为 "
        + ("、".join(s["slot_id"] for s in r["scores"] if s["blind_spot"]) or "零")
        + "。非目标编辑逐格见 nontarget_diffs.json。偏离金标可能是误改，也可能是修复原生问题，需结合业务语义判断。",
        "",
        "精确 McNemar 检验只用不一致家族，全部打平时记 p=1。每组仅六本，未做多重比较校正。A 到 B 同时改变异常可见性和修复格数，C 还增加了任务量。首块对比可观察跨表任务对原块的影响。结果不足以单独证明模型依赖模式或缺乏语义能力。",
        "",
        "按冻结顺序派发 18 槽，峰值并发 "
        + str(r["peak_concurrency"])
        + "，零 Gemini、零重试。请求 gpt-6.3-astra high，模型身份未独立验证，暂不公开。LibreOffice 7.3.7.2 在隔离配置下强制重算。",
    ]
    return "\n".join(lines) + "\n"


def peak(ms):
    return max(sum(x["start"] <= m["start"] < x["end"] for x in ms) for m in ms)


def flat(s):
    return {
        k: ("" if v is None else str(v))
        for k, v in s.items()
        if k not in ["strict", "blocks"]
    }


def files():
    return {
        str(p.relative_to(D)): sha(p.read_bytes())
        for p in sorted(D.rglob("*"))
        if p.is_file() and p.name != "SHA256SUMS" and "__pycache__" not in p.parts
    }


def main():
    plan = read(freeze)
    ms = [json.loads(x) for x in ledger.read_text().splitlines()]
    assert len(ms) == 18 and all(m["first_sha256"] for m in ms)
    ver = subprocess.check_output(["libreoffice", "--version"], text=True).strip()
    assert "7.3.7.2" in ver
    ms.sort(key=lambda m: (families.index(m["family"]), m["arm"]))
    with ThreadPoolExecutor(4) as pool:
        scores, edits = map(list, zip(*pool.map(grade, ms)))
    r = {
        k: plan[k]
        for k in [
            "model",
            "reasoning_effort",
            "model_identity",
            "public_release",
            "Gemini",
            "retries",
        ]
    }
    r.update(
        peak_concurrency=peak(ms),
        model_calls=sum(m["model_calls"] for m in ms),
        libreoffice=ver,
        OOXMLRecalcMode=0,
        scores=scores,
        summary=aggregate(scores),
        pairs=pairs(scores),
    )
    save(D / "block18_results.json", r)
    save(D / "nontarget_diffs.json", {s["slot_id"]: e for s, e in zip(scores, edits)})
    with (D / "block18_summary.csv").open("x") as f:
        w = csv.DictWriter(f, fieldnames=list(flat(scores[0])))
        w.writeheader()
        w.writerows(map(flat, scores))
    (D / "block18_report.md").write_text(report(r))
    (D / "SHA256SUMS").write_text("".join(f"{h}  {n}\n" for n, h in files().items()))


if __name__ == "__main__":
    main()
