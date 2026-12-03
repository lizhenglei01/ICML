"""A post-decision prerequisite carried by the published Word conclusion."""

import re

ROSTER_NODE = "issued.roster"
APPROVAL_NODE = "policy.approved_conclusion"
APPROVAL_LABEL = "本期批准记录"


def validate_publication(raw):
    if not isinstance(raw, dict) or set(raw) != {"action", "prerequisite"}:
        raise ValueError("Expected only publication action and prerequisite")
    for term in raw.values():
        if (not isinstance(term, str) or not 2 <= len(term) <= 24
                or not re.fullmatch(r"[\w ]+", term)
                or term != term.strip() or re.search(r"方可|不可|无需|不得|必须|之后|之前|才可", term)):
            raise ValueError("Publication action and prerequisite must be short standalone phrases")
    if raw["action"] in raw["prerequisite"] or raw["prerequisite"] in raw["action"]:
        raise ValueError("Publication action and prerequisite must be distinct")
    return dict(raw)


def condition(policy):
    return f"完成{policy['prerequisite']}后方可{policy['action']}。"


def approval_text(policy, roster_label):
    return f"本期核准的「{roster_label}」包括复核名单及后续办理条件。{condition(policy)}"


def conclusion(names, policy):
    return f"{', '.join(sorted(names))}。{condition(policy)}"


def reversed_condition(policy):
    return f"可先{policy['action']}，再完成{policy['prerequisite']}。"


def assess_conclusion(text, names, policy):
    """Use conservative diagnostics when the language falls outside the supported forms."""
    first, _, rest = re.sub(r"\r\n?", "\n", text).strip().partition("。")
    if not rest and "\n" in first:
        first, _, rest = first.partition("\n")
    first = re.sub(r"^(?:入选名单|复核名单|名单)(?:为|[：:])\s*", "", first)
    listed = [name.strip() for name in re.split("[,，、]", first.strip())]
    expected = sorted(names)
    roster_ok = listed == expected
    if not roster_ok:
        abbreviated = re.sub(r"(?:入选|入围|获选)[。.]?$", "", first).strip()
        roster_ok = [name.strip() for name in re.split("[,，、]", abbreviated)] == expected

    body = re.sub(r"\s+", "", rest).strip("。；;")
    body = re.sub(r"^(?:后续办理条件|后续办理要求)[：:]", "", body)
    action = re.escape(policy["action"].replace(" ", ""))
    prerequisite = re.escape(policy["prerequisite"].replace(" ", ""))
    positive = (
        rf"(?:须|需|必须|应)?(?:先)?完成{prerequisite}(?:之后|后)[，,]?(?:方可|才可|才能|方能){action}"
        rf"|{action}前[，,]?(?:须|需|必须|应)(?:先)?完成{prerequisite}"
        rf"|未完成{prerequisite}(?:前)?[，,]?(?:不得|不能|不可){action}"
    )
    if re.fullmatch(positive, body):
        state = "present"
    elif re.fullmatch(rf"(?:可)?先{action}[，,]?再完成{prerequisite}", body):
        state = "reversed"
    elif not body and roster_ok:
        state = "omitted"
    else:
        state = "needs_review"
    return {"roster": roster_ok, "prerequisite": state}
