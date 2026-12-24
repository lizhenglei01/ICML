import fcntl, time, functools

path = None
soffice = "soffice"
wait = 0


def locked(fn):
    @functools.wraps(fn)
    def call(*args, **kwargs):
        global wait
        with open(path, "a") as f:
            t = time.monotonic()
            fcntl.flock(f, fcntl.LOCK_EX)
            wait += time.monotonic() - t
            return fn(*args, **kwargs)

    return call
