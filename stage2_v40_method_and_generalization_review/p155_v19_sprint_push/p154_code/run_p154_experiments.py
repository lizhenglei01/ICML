"""Full offline regeneration in the P154 workspace only. Never reuse stale scratch."""

import sys

sys.dont_write_bytecode = True
from publish import *
import plan, extra


def run():
    assert __debug__
    sc.assert_lo_version()
    W.mkdir(exist_ok=False)
    tt = list(tasks())
    pool(base, tt)
    pool(plan.prepare, tt[:59])
    compare_all(tt)
    pool(shortlist, [t for group in schedule(tt).values() for t in group])
    pool(extra.extra, extra.balanced(tt), 3)
    pool(scan, list(scans(tt)))
    publish(tt)
    freeze_all(tt)
    finish()
    shutil.rmtree(W)
    if (D / "fontconfig").is_dir():
        shutil.rmtree(D / "fontconfig")


if __name__ == "__main__":
    run()
