"""Reconcile alerts with the written contract. No replacement of historical scores."""

from .protect import *


def main():
    h = read(O / "history.json")
    out = []
    leak = read(O / "leaks.json")
    assert all(i["input_match"] for i in leak["actual"])
    lookup = {i["case"]: i["prompt"] for i in leak["actual"]}
    folders = [
        "pilot_v31_luna18",
        "pilot_v31_model2_18",
        "pilot_v32_loc_decomp",
        "pilot_v32_loc_decomp_fill7",
    ]
    assert {
        str(p.relative_to(D))
        for f in folders
        for p in (D / f / "attempts").glob("*/attempt_1/work/output/model.xlsx")
    } == set(lookup)
    assert not list((D / "pilot_v31_carbon18/attempts").glob("**/output/model.xlsx"))
    for x in h:
        f = x["family"]
        s, c = target(f)
        h0 = x["condition"] == "H"
        orig = x["original"]
        cue = {
            "A": "",
            "B": f'The formula integrity issue is located on worksheet "{s}".',
            "C": f'The formula integrity issue is located at cell "{s}!{c}".',
            "H": "If no genuine formula integrity issue exists, leave all formulas unchanged.",
        }[x["condition"]]
        assert (
            lookup[x["file"]].strip()
            == (
                "Repair the single intentionally changed formula in the supplied workbook. Save as output/model.xlsx.\n"
                + cue
            ).strip()
        )
        dif = [i for i in x["changes"] if not i["target"]]
        suspicious = [i for i in dif if not i["eq"]]
        note = (
            "unchanged"
            if not dif
            else (
                "same address"
                if not suspicious
                else "numeric shift, business significance unverified"
            )
        )
        if x["pending"]:
            a = suspicious[0]
            k = a["key"][1]
            if k == "G16":
                note = "sign reassociation for numeric operands"
            elif k == "I15":
                assert book(gold(f))["Merger Model", "H11"] == "='Exhibit 6'!$D$33"
                note = "new intermediate H11 aliases same precedent, dependency structure changed"
            elif k == "AB49":
                assert (a["key"][0], "AB48") not in book(gold(f))
                note = "blank AB48 added; conditional equivalence only"
        fail = not h0 and not orig["fixed"]
        status = (
            "explicit H"
            if h0
            else "scope inferred from single-repair task, no explicit preserve clause"
        )
        pending = x["pending"] and k != "G16"
        scope = bool(suspicious) and not (x["pending"] and k == "G16")
        assessment = "pending" if pending else "difference" if scope else "clean"
        alert = x["current"] != "PASS" or bool(x["fp"])
        accepted = not fail and assessment == "clean"
        out.append(
            dict(
                **x,
                trigger=alert,
                scope=status,
                assessment=assessment,
                notes=note,
                review_candidate_pass=accepted,
                raw_false_rejection=accepted and not orig["passed"],
                current_false_rejection=accepted and x["current"] != "PASS",
                adjudication=(
                    "pending"
                    if pending
                    else (
                        "non_target_and_target"
                        if scope and fail
                        else "non_target" if scope else "target" if fail else "none"
                    )
                ),
                unresolved_business=bool(x["numeric_difference"] or pending),
            )
        )
    samples = read(O / "labelled36.json")
    cases = {}
    for f in F:
        a = [i for i in samples if i["family"] == f]
        b = [i for i in out if i["family"] == f]
        checks = {}
        for layer in ["current", "legacy", "semantic"]:

            def alarm(i):
                return dict(
                    current=i["current"] != "PASS",
                    legacy=bool(i["fp"]),
                    semantic=bool(i["changes"] or i["properties"])
                    and bool(i["fp"] or i["current"] != "PASS"),
                )[layer]

            checks[layer] = dict(
                flagged=[i["type"] for i in a if alarm(i)],
                legal_alarms=sum(alarm(i) for i in a if i["original_scope"] == "legal"),
                lost=[i["type"] for i in a if i["current"] != "PASS" and not alarm(i)],
                new=[i["type"] for i in a if i["current"] == "PASS" and alarm(i)],
                inferred_formula=sum(alarm(i) for i in a if i["type"] == "broken"),
                not_explicit=[
                    i["type"] for i in a if i["original_scope"] == "not_explicit"
                ],
            )
        cases[f] = dict(
            checks=checks,
            strict_false_reject=sum(i["raw_false_rejection"] for i in b),
            current_false_reject=sum(i["current_false_rejection"] for i in b),
            pending=sum(i["assessment"] == "pending" for i in b),
            fp_alerts=sum(bool(i["fp"]) for i in b),
            lost_prior_pass=[
                i["file"]
                for i in b
                if i["original"]["passed"] and not i["review_candidate_pass"]
            ],
        )
    dump(O / "review.json", dict(cases=cases, history=out))
    print(
        collections.Counter(i["adjudication"] for i in out),
        collections.Counter(i["assessment"] for i in out),
    )


if __name__ == "__main__":
    main()
