import re
from io import BytesIO
from openpyxl import load_workbook
from prompt_scoped_rule import shift


def solve(blob, prompt):
    w = load_workbook(BytesIO(blob))
    choices = {}

    def add(c, f, why):
        if c.value != f:
            choices[c.parent.title + "!" + c.coordinate] = (f, why, c.value is None)

    def tag(x):
        return str(x.value).split("|")[-1].strip()

    if "Net Debt bridge" in prompt:
        rate = re.search(r"mandate for every bridge here is (\d+)%", prompt)
        if not rate:
            return {}, dict(
                action="ambiguous",
                first_cell=None,
                evidence=["Eligibility rate unspecified"],
            )
        names = prompt.split("before |): ")[1].split(". Use")[0].split(", ")
        for ws in w:
            for x in list(ws._cells.values()):
                if tag(x) != names[0]:
                    continue
                if [tag(x.offset(row=j)) for j in range(4)] != names:
                    continue
                for col in range(x.column + 1, ws.max_column + 1):
                    a, b, c, d = [ws.cell(x.row + j, col) for j in range(4)]
                    if all(
                        t.data_type == "f" or type(t.value) in (int, float)
                        for t in [a, b, c]
                    ):
                        f = (
                            "="
                            + c.coordinate
                            + "+"
                            + b.coordinate
                            + "-"
                            + a.coordinate
                            + ("" if rate[1] == "100" else "*" + rate[1] + "%")
                        )
                        add(
                            d,
                            f,
                            "Both debt lines less eligible cash at " + rate[1] + "%",
                        )
    elif "Street case" in prompt:
        flags = [
            x.offset(column=1).value
            for s in w
            for x in list(s._cells.values())
            if tag(x).startswith("Approval (")
        ]
        assert len(flags) == 1
        for ws in w:
            for x in list(ws._cells.values()):
                if tag(x) != "Street case":
                    continue
                for j in range(x.column + 1, ws.max_column):
                    c = ws.cell(x.row, j)
                    l = c.offset(column=-1)
                    r = c.offset(column=1)
                    f = shift(l, c)
                    if not f or f != shift(r, c):
                        continue
                    if flags[0] == 1 and "Freeze register" in str(c.value):
                        continue
                    add(
                        c,
                        f,
                        "Matching immediate peer translations and no approved override",
                    )
    else:
        raise ValueError("unsupported")
    if len(choices) == 1:
        k, (f, why, empty) = choices.popitem()
        return {k: f}, dict(
            action="fill" if empty else "repair", first_cell=k, evidence=[why]
        )
    return {}, dict(
        action="ambiguous" if choices else "preserve",
        first_cell=None,
        evidence=[str(len(choices)) + " unauthorized deviations"],
    )
