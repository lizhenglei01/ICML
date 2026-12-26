import ast, csv, re
from pathlib import Path

R = Path(__file__).resolve().parent


def table(n):
    csv.field_size_limit(100000000)
    with (R / n).open() as f:
        return list(csv.DictReader(f))


def audit():
    src = (R / "auto_grader.py").read_text()
    ids = {
        r["uid"].split("/")[-1].split("__")[0]
        for r in table("auto_grader_ablation.csv")
    }
    for case in ids | {
        "B7_024",
        "05_08",
        "07_07",
        "1013",
        "C033",
        "rules.json",
        "freeze.py",
        "supplement.json",
        ".xlsx",
        ".xlsm",
        ".csv",
    }:
        assert case.casefold() not in src.casefold(), case
    tree = ast.parse(src)
    for n in ast.walk(tree):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            for mod in (
                [n.module]
                if isinstance(n, ast.ImportFrom)
                else [a.name for a in n.names]
            ):
                assert mod.split(".")[0] in {
                    "re",
                    "collections",
                    "math",
                    "openpyxl",
                    "datetime",
                }
        if isinstance(n, ast.Name):
            assert n.id not in {"open", "eval", "exec", "__import__"}
        if isinstance(n, ast.Constant) and type(n.value) == str:
            assert not re.fullmatch(r"[A-Z]+[0-9]+", n.value)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    audit()
    print("PASS")
