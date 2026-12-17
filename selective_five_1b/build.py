"""Stage 1 adapters write exclusively to the Stage 1b staging directory."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
import sys, shutil
from lxml import etree as ET
import networkx as nx
from selective_five import office, render, audit
from selective_five.model import program
from selective_five.office import (
    base,
    twin,
    delta,
    norm,
    unpack,
    encode,
    readback,
    private_tokens_in_office,
)
from .config import (
    ROOT,
    OLD,
    TRIALS,
    VERSIONS,
    check,
    read,
    write,
    STRATEGIES,
    HOLDOUT_NAMES,
    digest,
)


def make(task):
    key, data = task
    a, b = data["candidates"]
    left, right = [ROOT / "cases" / key / v / "public" for v in VERSIONS]
    base(left, a)
    ((kind, row, col, old, new),) = delta(a, b)
    if kind == "claims" and row == 0:
        shutil.copytree(left, right)
        f = right / office.XLS
        parts = unpack(f.read_bytes())
        k = "xl/worksheets/sheet3.xml"
        tree = ET.fromstring(parts[k])
        cell = tree.find('.//{*}c[@r="' + chr(65 + col) + '4"]/{*}v')
        check(cell.text == str(old), "receipt")
        cell.text = str(new)
        parts[k] = ET.tostring(tree, encoding="utf-8")
        f.write_bytes(norm(encode(parts)))
    else:
        twin(left, right, a, b)
    print("built", key, flush=True)


def audit_all():
    selection = read(ROOT / "candidates.json")["search"]

    def selected(t, g):
        return selection[f"{t}_{g}"]["candidates"]

    # Reuse the exact acceptance rules while binding its two module-local input handles.
    with patch.object(audit, "ROOT", ROOT), patch.object(audit, "pair", selected):
        audit.audit()
    file = ROOT / "post/offline_audit.json"
    a = read(file)
    blocked = [
        "holdout",
        "strategy_comparison",
        "selection_seed",
        "screening",
        "留出策略",
        "机械预留",
        "候选筛选",
        "反例说明",
        "构造依据",
        "bd83409",
        *STRATEGIES[1:],
        *HOLDOUT_NAMES,
    ]
    for key, case in a["cases"].items():
        for ver, c in case["versions"].items():
            inputs = ROOT / "cases" / key / ver / "public"
            old = OLD / "cases" / key / ver / "public"
            oldg = program(readback(old))
            newg = program(c["public_readback"])
            check(
                audit.same(oldg, newg)
                and nx.dag_longest_path_length(oldg)
                == nx.dag_longest_path_length(newg),
                key,
            )
            check(
                (inputs / "instruction.md").read_bytes()
                == (old / "instruction.md").read_bytes(),
                "prompt drift",
            )
            check(
                office.policy(c["public_readback"]["theme"])
                == [p.text for p in office.Document(old / office.DOC).paragraphs],
                "policy drift",
            )
            check(
                not any(x in (inputs / "instruction.md").read_text() for x in blocked),
                key,
            )
            for f in office.FILES:
                with ZipFile(inputs / f) as z:
                    check(not private_tokens_in_office(z, blocked), "private token")
            c["stage1_equivalence"] = dict(
                typed_isomorphic=True,
                depth=nx.dag_longest_path_length(newg),
                nodes=len(newg),
                edges=newg.number_of_edges(),
                prompt_and_policy_identical=True,
                extra_private_hits=[],
            )
            c["sha256"] = {p.name: digest(p) for p in inputs.iterdir()}
    a["extra_blocks"] = blocked
    write(file, a)


def render_all():
    with patch.object(render, "ROOT", ROOT), ThreadPoolExecutor(5) as pool:
        results = dict(
            pool.map(render.proof, sorted((ROOT / "cases").glob("*/*/public")))
        )
    check(len(results) == 40, "render coverage")
    write(ROOT / "post/render.json", results)


def assemble():
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(make, read(ROOT / "candidates.json")["search"].items()))


if __name__ == "__main__":
    {"build": assemble, "audit": audit_all, "render": render_all}[sys.argv[1]]()
