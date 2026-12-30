"""Post-run exclusion audit only. Does not edit engine, workbooks, ledgers or metrics."""

import re, datetime, warnings
import run_p182_eval as e
import auto_stealth_3l_v2 as a


def flags(w, pack):
    evidence = {}
    for k in pack["vectors"][0]:
        s, x, y = a.addr(k)
        sheet = w[s]
        for i in range(1, y + 1):
            c = sheet._cells.get((i, x + 1))
            if not c:
                continue
            v = c.value
            if (
                isinstance(v, str)
                and c.data_type == "s"
                and re.fullmatch(
                    r"(?:FY\s*)?(?:\d{2,4}\s*)?(?:act\.?|actuals?|hist\.)",
                    v.strip(),
                    re.I,
                )
            ):
                evidence[s + "!" + c.coordinate] = "actual_header"
            if isinstance(v, datetime.date) and re.search(
                r"\b(?:report(?:ing)? date|period end(?:ed)?)\b|报告期",
                a.label(w, s + "!" + c.coordinate),
                re.I,
            ):
                evidence[s + "!" + c.coordinate] = "reported_period"
    sheet = w[a.addr(pack["target"][0])[0]]
    for c in sheet._cells.values():
        for text in (
            c.value if c.data_type == "s" else None,
            c.comment.text if c.comment else None,
        ):
            if isinstance(text, str) and re.search(
                r"\b(?:MAX|MIN|IF)\s*\([^()]*[,;]", text, re.I
            ):
                evidence[sheet.title + "!" + c.coordinate] = "literal_boundary_note"
    return evidence


def audit(data):
    result = dict(stage="post-run exclusion only", new_calls=0)
    for group, manifest in e.SETS.items():
        indexes = {x["id"]: x["path"] for x in e.read(e.D / manifest)["inputs"]}
        accepted = []
        excluded = []
        for pack in data[group]["packages"]:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                w = a.book(e.Path(indexes[pack["id"]]).read_bytes())
            why = flags(w, pack)
            info = {k: pack[k] for k in ("id", "target", "path")}
            if why:
                excluded.append(dict(info, evidence=why))
            else:
                accepted.append(info)
        result[group] = dict(
            accepted=accepted,
            excluded=excluded,
            accepted_workbooks=len({p["id"] for p in accepted}),
            accepted_packages=len(accepted),
        )
    return result


if __name__ == "__main__":
    e.dump(e.D / "qualified_packages.json", audit(e.collect()))
