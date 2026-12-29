"""Post-process evaluator-only stdout. Never pass targets into the model workspace."""

import re, json, os, getpass, ast, shlex
from pathlib import Path
from os import environ

PRIVATE = re.compile(
    r"""(?ix)
(?:https?|file)://\S+|(?:[a-z]:[\\/]|\\\\|(?<![\w)])/)[^\s]*|
[\w.+-]+@[\w.-]+|(?:sk-|gh[pousr]_|github[_]pat_|AKIA|eyJ)[\w./+=-]+|
\b(?:bearer\s+|authorization\s*[:=]\s*(?:bearer\s+)?)[^\s,;]+|
\b(?:username|user|login|[\w-]*(?:api[_-]?key|token|secret|password|passwd|credential|private_key)[\w-]*)\b
["']?\s*[:=]\s*(?:"[^"]*"|'[^']*'|[^\s,;]+)|
\b(?-i:[A-Z][A-Z0-9_]{2,}\s*=)\s*(?:"[^"]*"|'[^']*'|[^\s,;]+)|
\$\{?\w+\}?|%\w+%|[A-Za-z0-9_-]{32,}
"""
)
SENSITIVE_ENV = re.compile(
    r"key|token|secret|password|passwd|credential|auth|cookie|path|dir$|home$|url$|proxy$",
    re.I,
)


def sanitize(text, usernames=()):
    # Redact sensitive values before partial matches can split a compound secret.
    values = {
        value for name, value in environ.items()
        if len(value) >= 8 and (SENSITIVE_ENV.search(name) or re.match(r"^(?:/|[A-Za-z]:[\\/]|\\\\)", value))
    }
    for value in sorted(values, key=len, reverse=True):
        text = text.replace(value, "[redacted]")
    text = PRIVATE.sub("[redacted]", text)
    for u in set(usernames) | {getpass.getuser()}:
        if u:
            text = re.sub(
                r"(?<!\w)" + re.escape(u) + r"(?!\w)", "[redacted]", text, flags=re.I
            )
    return " ".join(text.split())[:800]


def script(command):
    if command.split(" ", 1)[0].split("/")[-1] in ("bash","sh"):
        try:
            wrapper = shlex.split(command)
            if wrapper[1] in ("-lc", "-c"):
                return script(wrapper[2])
        except (ValueError, IndexError):
            return ""
    if "<<" in command:
        return "\n".join(command.splitlines()[1:-1])
    try:
        words = shlex.split(command)
        if "-c" in words:
            return script(words[words.index("-c") + 1])
        if "-lc" in words:
            return script(words[words.index("-lc") + 1])
    except (ValueError, IndexError):
        return ""
    return command


def mutation(cmd, inputs):
    try:
        tree = ast.parse(script(cmd))
    except SyntaxError:
        return False
    changed = False
    for n in tree.body:
        if isinstance(n, ast.Assign):
            try:
                v = ast.literal_eval(n.value)
            except (ValueError, TypeError):
                continue
            if type(v) not in (int, float):
                continue
            for lhs in n.targets:
                if isinstance(lhs, ast.Attribute) and lhs.attr.lower() == "value":
                    lhs = lhs.value
                if not isinstance(lhs, ast.Subscript) or not isinstance(
                    lhs.slice, ast.Constant
                ):
                    continue
                addr = str(lhs.slice.value).upper()
                if re.fullmatch("[A-Z]{1,3}[1-9][0-9]*", addr) and (
                    not inputs or addr in inputs
                ):
                    changed = True
        elif (
            changed
            and isinstance(n, ast.Expr)
            and isinstance(n.value, ast.Call)
            and re.search(r"\.(calculateAll|recalculate|save)\(", ast.unparse(n))
        ):
            return True
    return False


def extract_trace(lines, targets, *, inputs=(), usernames=()):
    """targets: iterable of Sheet!A1 strings. Steps are 1-based physical lines."""
    if isinstance(lines, str):
        lines = lines.splitlines()
    targets = [
        t.replace("$", "").replace("'", "").lower().rsplit("!", 1) for t in targets
    ]
    inputs = {i.split("!")[-1].upper() for i in inputs}
    first = None
    base = stress = False
    final = ""
    for step, line in enumerate(lines, 1):
        if isinstance(line, bytes):
            line = line.decode("utf8", "replace")
        if isinstance(line, dict):
            event = line
        else:
            try:
                event = json.loads(line)
            except ValueError:
                event = {"type": "stdout", "text": line}
        if not isinstance(event, dict):
            continue
        kind = event.get("type")
        cmd = ""
        if kind == "item.completed":
            obj = event["item"]
            if obj["type"] == "agent_message":
                final = obj.get("text", "")
                continue
            if obj["type"] != "command_execution" or obj.get("exit_code") != 0:
                continue
            cmd = obj.get("command", "")
            out = obj.get("aggregated_output", "")
        elif kind in ("final", "final_answer"):
            final = event.get("text", "")
            continue
        elif kind == "stdout":
            out = event.get("text", "")
            if re.match(r"(?i)^final(?: answer)?:", out):
                final = out.split(":", 1)[1]
                continue
        else:
            continue
        changed = mutation(cmd, inputs)
        stress |= changed and bool(
            re.search(r"(?i)calculateAll\(|recalculate\(|soffice|libreoffice", cmd)
        )
        if not changed:
            base |= bool(
                re.search(r"(?i)\.(calculateAll|recalculate)\(", cmd)
                or (
                    re.search(r"(?i)data_only\s*=\s*true", cmd)
                    and re.search(r"\d", out)
                )
                or re.search(r"(?i)\bbase(?:line)?\s*[:=]\s*-?\d", out)
            )
        for row in out.lower().replace("$", "").replace("'", "").splitlines():
            if any(
                (sheet in row or sheet in cmd.lower())
                and re.search(
                    r"(?<!\w)" + re.escape(addr) + r'(?!\w)[\s:,|"]*=\s*[^=\s]', row
                )
                for sheet, addr in targets
            ):
                first = first or step
    return dict(
        inspected_target_cells=bool(first),
        first_target_step=first,
        checked_base_case=base,
        ran_stress_perturbation=stress,
        final_rationale_sanitized=sanitize(final, usernames),
    )


def save_trace(path, lines, targets, **kwargs):
    summary = extract_trace(lines, targets, **kwargs)
    with Path(path).open("x", encoding="utf8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    return summary
