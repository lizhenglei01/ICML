import subprocess, shutil, os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def check():
    import deepseek_adapter

    assert (
        deepseek_adapter.credential() and (Path.home() / ".codex/auth.json").is_file()
    )
    assert all(
        shutil.which(x) for x in ["codex", "rg", "agy", "bwrap", "xdg-dbus-proxy"]
    )
    subprocess.run(
        [
            "bwrap",
            "--unshare-net",
            "--ro-bind",
            "/usr",
            "/usr",
            "--symlink",
            "usr/lib",
            "/lib",
            "--symlink",
            "usr/lib64",
            "/lib64",
            "/usr/bin/true",
        ],
        check=True,
    )

    def probe(host):
        cmd = [
            "curl",
            "-sS",
            "--max-time",
            "12",
            "-o",
            os.devnull,
            "-w",
            "%{http_code}",
        ]
        if host.startswith("api.deepseek"):
            cmd += ["--noproxy", "*"]
        r = subprocess.run(cmd + ["https://" + host], capture_output=True)
        print(host, r.returncode, r.stdout[:3], flush=True)
        return not r.returncode and 200 <= int(r.stdout) < 500 and r.stdout != b"429"

    with ThreadPoolExecutor(3) as pool:
        if not all(
            pool.map(
                probe,
                [
                    "chatgpt.com",
                    "api.deepseek.com/models",
                    "cloudcode-pa.googleapis.com",
                ],
            )
        ):
            raise RuntimeError("connectivity")
