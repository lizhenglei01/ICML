import os, tempfile
import fcntl, time, functools

wait = 0


def locked(fn):
    @functools.wraps(fn)
    def call(*args, **kwargs):
        global wait
        with open(os.path.join(tempfile.gettempdir(), "icml_v32_lo.lock"), "a") as f:
            t = time.monotonic()
            fcntl.flock(f, fcntl.LOCK_EX)
            wait += time.monotonic() - t
            return fn(*args, **kwargs)

    return call
