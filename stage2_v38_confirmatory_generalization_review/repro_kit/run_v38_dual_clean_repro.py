from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import json, shutil, sys, subprocess

D = Path(__file__).resolve().parent


def run():
    audit = {}
    outputs = []
    with TemporaryDirectory(dir="/tmp") as a, TemporaryDirectory(dir="/tmp") as b:
        for label, root in zip(("clean_dir_A", "clean_dir_B"), (a, b)):
            dest = Path(root) / label
            shutil.copytree(
                D,
                dest,
                ignore=shutil.ignore_patterns(
                    "__pycache__", "*." + "pyc", "dual_clean_repro_audit.json"
                ),
            )
            p = subprocess.run(
                [sys.executable, "-B", "-I", "rebuild_v38_all_stats.py"],
                cwd=dest,
                check=True,
                stdout=subprocess.PIPE,
            )
            outputs.append(p.stdout)
            audit[label] = dict(
                exit_code=p.returncode, sha256=sha256(p.stdout).hexdigest()
            )
    assert outputs[0] == outputs[1]
    result = json.loads(outputs[0])
    audit.update(
        identical=True,
        scope="author-side dual clean directories",
        **{
            k: result[k]
            for k in (
                "approved",
                "model_calls",
                "human_audit_status",
                "public_release",
                "external_model_input",
            )
        }
    )
    (D / "dual_clean_repro_audit.json").write_text(
        json.dumps(audit, sort_keys=True, indent=2) + "\n"
    )
    return result


if __name__ == "__main__":
    run()
