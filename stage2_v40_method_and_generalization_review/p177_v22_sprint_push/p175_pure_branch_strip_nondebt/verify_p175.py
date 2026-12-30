"""Full independent read-only replay, including original and adversarial controls."""

import sys

sys.dont_write_bytecode = True
if not __debug__:
    raise RuntimeError("Assertions must be enabled")
from build_p175 import (
    D,
    manifest,
    audit_files,
    analyze,
    dual,
    encoded,
    report,
    residual,
    json,
)


def main():
    e = json.loads((D / "evidence.json").read_bytes())
    assert encoded(manifest(e)) == (D / "manifest.json").read_bytes()
    assert len(audit_files()) == 55
    computed = analyze(dual(True))
    assert encoded(computed) == (D / "evidence.json").read_bytes()
    assert report(computed) == (D / "p175_report.md").read_bytes()
    assert not residual()
    assert encoded(manifest(computed)) == (D / "manifest.json").read_bytes()
    print("ALL PASS | privacy_hits=0 | residual_processes=0 | new_calls=0")


if __name__ == "__main__":
    main()
