from .freeze import *


def prepare():
    rows = read(N / "private/selection.json")
    assert sha(N / "private/selection.json") == read(N / "selection_hash.json")
    (N / "clean/private").mkdir(parents=True)
    for r in rows:
        if r["family"] == "fm01":
            r["injected"] = r["injected"].replace(
                "Balance Sheet - Segment 3", "BS - Segment 3"
            )
            for t in r["wrong_terms"]:
                t[0] = "BS - Segment 3"
            r[
                "change"
            ] += (
                "。仅诊断用，初版表名不存在，按实际表名修正，地址、主体和预定四项不变。"
            )
        r["basis"] = (
            r["basis"]
            .replace("2026A", "2026")
            .replace("2056-03-31 A", "2056-03-31")
            .replace("USD million", "美元符号 million")
        )
    write("clean/private/selection.json", rows)
    write("clean/selection_hash.json", sha(N / "clean/private/selection.json"))


if __name__ == "__main__":
    prepare()
