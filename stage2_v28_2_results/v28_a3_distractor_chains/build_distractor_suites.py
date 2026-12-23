from pathlib import Path
from openpyxl import Workbook
import random, json

ROOT = Path(__file__).resolve().parent
# Each row gives the candidate middle hop and (optionally) a different target.
CASES = [
    ("direct", "=B2-C2"),
    ("equiv", "=-(C2-B2)"),
    ("local_constant", "=B2-50"),
    ("equal_decoy", "=B2-Inputs!B17"),
    ("mid_cap", "=MIN(B2,220)-C2"),
    ("mid_floor", "=B2-MAX(C2,20)"),
    ("second_cap", "=B2-MIN(C2,75)"),
    ("high_cap", "=MIN(B2,1000000)-C2"),
    ("branch", "=IF(C2>250,B2,B2-C2)"),
    ("swapped", "=C2-B2+140"),
    ("summary_cap", "=B2-C2", "=MIN(Calc!D2,72)"),
    ("reordered_floor", "=-MAX(C2,45)+B2"),
]
from openpyxl.formula.translate import Translator


def build():
    items = []
    for d in (0, 3, 6):
        rng = random.Random(28023)
        layout = random.Random(280230 + d)
        ranks = list(range(d + 1)) * (12 // (d + 1)) + layout.sample(
            range(d + 1), 12 % (d + 1)
        )
        layout.shuffle(ranks)
        for i, (name, mid, *target) in enumerate(CASES):
            w = Workbook()
            inp = w.active
            inp.title = "Inputs"
            x, y = rng.sample([j for j in range(2, 20) if j != 17], 2)
            for j in range(2, 20):
                inp[f"B{j}"] = rng.randint(10, 160)
            inp[f"B{x}"] = 120
            inp[f"B{y}"] = inp["B17"] = 50
            c = w.create_sheet("Calc")
            s = w.create_sheet("Summary")
            r = 2 + ranks[i]
            c[f"B{r}"] = f"=Inputs!B{x}"
            c[f"C{r}"] = f"=Inputs!B{y}"
            c[f"D{r}"] = (
                Translator(mid, origin="D2").translate_formula(f"D{r}")
                if "Inputs!" not in mid
                else f"=B{r}-Inputs!B17"
            )
            s["B2"] = (target or ["=Calc!D2"])[0].replace("D2", f"D{r}")
            sources = layout.sample(
                [f"B{j}" for j in range(2, 20) if j not in (x, y, 17)], 2 * d
            )
            chains = []
            for j in range(2, 2 + d + 1):
                if j == r:
                    continue
                a, b = sources.pop(), sources.pop()
                cap, floor, limit = [layout.randint(10, 160) for _ in range(3)]
                c[f"B{j}"] = f"=Inputs!{a}"
                c[f"C{j}"] = f"=Inputs!{b}"
                c[f"D{j}"] = f"=MIN(B{j},{cap})"
                c[f"E{j}"] = f"=MAX(C{j},{floor})"
                c[f"F{j}"] = f"=IF(B{j}>{limit},C{j},0)"
                c[f"G{j}"] = f"=SUM(D{j},E{j},F{j})"
                chains.append(dict(row=j, a=a, b=b, cap=cap, floor=floor, limit=limit))
            path = ROOT / "workbooks" / f"D{d}" / f"{i+1:02d}.xlsx"
            path.parent.mkdir(parents=True, exist_ok=True)
            w.save(path)
            items.append(
                dict(
                    regime=f"D{d}",
                    id=name,
                    file=str(path.relative_to(ROOT)),
                    x=f"B{x}",
                    y=f"B{y}",
                    valid=i < 2,
                    row=r,
                    chains=chains,
                )
            )
    (ROOT / "suite.json").write_text(json.dumps(items, indent=2))
    return items


if __name__ == "__main__":
    build()
