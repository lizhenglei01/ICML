from inspect_dev import *
import fcntl, engine, check_xml

ROOT = Path(__file__).resolve().parent
tempfile.tempdir = str(ROOT)
from locked import calc


class Batch:
    def __init__(self):
        self.log = []

    def run(self, bs, fresh=False):
        return calc(bs) if not fresh else [self.fresh(b) for b in bs]

    def fresh(self, b):
        with open("/tmp/icml_v32_lo.lock", "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            return {
                k: json.loads(json.dumps(v, default=str)) for k, v in cold(b).items()
            }


def sourcehash():
    return {
        f: digest((SRC / (f + ".xlsx")).read_bytes())
        for f in ["dev_0" + i for i in "1234"]
    }


def xml(b):
    sig = check_xml.signatures(b)
    assert all(x[-1] == "absent" for x in sig.values()) and check_xml.guess(b) == None
    return sig
