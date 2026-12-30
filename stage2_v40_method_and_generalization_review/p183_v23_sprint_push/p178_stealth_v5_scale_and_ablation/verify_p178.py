"""Rebuild in memory, compare all bytes, rerun both independent local processes."""

import sys

sys.dont_write_bytecode = True
if not __debug__:
    raise RuntimeError("Do not disable assertions")
from build_p178 import validate

if __name__ == "__main__":
    validate(False)
