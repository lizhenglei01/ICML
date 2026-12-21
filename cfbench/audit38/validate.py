"""Validate extracted evidence against the frozen development copy, never infer semantics from formats."""

from .gate import Evidence, gate
from pathlib import Path
import hashlib, json


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load(p):
    return json.loads(p.read_text())


def verify(root):
    here = root / "audit38"
    freeze = load(here / "freeze.json")
    for path, h in freeze["files"].items():
        assert digest(Path(path)) == h
    data = load(here / "private/details.json")
    seen = set()
    for row in data["rows"]:
        assert row["id"] not in seen
        seen.add(row["id"])
        source = root / "audit37/private" / (row["case"] + ".json")
        assert (
            digest(source)
            == load(root / "audit37/inventory.json")["private/" + source.name]["sha256"]
        )
        cells = load(source)
        evidence = []
        for fields, refs in row["records"]:
            for ref, triple in refs.items():
                tab, addr = ref.rsplit("!", 1)
                assert triple == cells[tab][addr]
            for group in fields["citations"]:
                tab, coords = group.rsplit("!", 1)
                assert all(tab + "!" + c in refs for c in coords.split())
            evidence.append(Evidence(**fields))
        assert gate(*evidence) == row["result"]
    assert len(seen) == sum(x.count(None) for x in data["attempts"].values())
    print(len(seen), "candidate records verified")


if __name__ == "__main__":
    verify(
        Path(__file__).resolve().parents[2]
        / "artifacts_research_archive/phase3_mechanism_local"
    )
