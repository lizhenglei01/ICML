"""Publish the latest short Office reports and their sealed JSON attachments together."""
import argparse
import fcntl
import hashlib
import json
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory

DEST = Path.home() / "桌面/Office_酒店两对复验_20261216"
PROJECT = Path(__file__).resolve().parent
ROOT = PROJECT.parent / "ICM2027/artifacts_research_archive"
if not ROOT.is_dir():
    ROOT = PROJECT / "artifacts_research_archive"
ARCHIVE = ROOT / "office_desktop_packages"
POST_REF = re.compile(r"(?<![\w./-])post/([a-zA-Z0-9_.-]+\.json)\b", re.ASCII)


def inventory(folder, *, new=False):
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError(f"Expected a real directory: {folder}")
    files = {}
    for path in sorted(folder.rglob("*")):
        if path.is_symlink() or path.is_mount():
            raise ValueError(f"Unexpected link or mount: {path}")
        if not new and path.is_dir():
            continue
        if not path.is_file():
            raise ValueError(f"Unexpected entry: {path}")
        data = path.read_bytes()
        if new:
            if (path.parent != folder or path.name.startswith(".") or not data.strip()
                    or path.suffix not in (".md", ".json")):
                raise ValueError(f"Only nonempty Markdown and JSON reports are allowed: {path}")
            if path.suffix == ".md" and len(data.decode("utf-8")) > 2500:
                raise ValueError(f"Markdown exceeds 2500 characters: {path}")
            if path.suffix == ".json" and not isinstance(json.loads(data.decode("utf-8")), (dict, list)):
                raise ValueError(f"Expected JSON object or array: {path}")
        files[str(path.relative_to(folder))] = hashlib.sha256(data).hexdigest()
    if new and (not 1 <= len(files) <= 10 or not any(n.endswith(".md") for n in files)):
        raise ValueError("Expected 1 to 10 files including at least one Markdown report")
    return files


def snapshot(folder, files):
    encoded = json.dumps(files, ensure_ascii=False, sort_keys=True, indent=2).encode() + b"\n"
    saved = ARCHIVE / hashlib.sha256(encoded).hexdigest()
    if not saved.exists():
        with TemporaryDirectory(dir=ARCHIVE) as tmp:
            staged = Path(tmp) / "snapshot"
            shutil.copytree(folder, staged / "files", symlinks=True)
            if inventory(staged / "files") != files:
                raise RuntimeError("Contents changed during backup")
            (staged / "sha256.json").write_bytes(encoded)
            staged.rename(saved)
    if (saved / "sha256.json").read_bytes() != encoded or inventory(saved / "files") != files:
        raise RuntimeError("Backup verification failed")
    return saved


def resolve_run(text, names):
    """Legacy brief directories identify sealed runs by path and inventory hash."""
    candidates = []
    for name in set(re.findall(r"artifacts_research_archive/([A-Za-z0-9_.-]+)", text)):
        if name.startswith("."):
            continue
        path = ROOT / name
        inv = path / "inventory.json"
        if path.is_symlink() or inv.is_symlink() or not inv.is_file():
            continue
        content = inv.read_bytes()
        sha = hashlib.sha256(content).hexdigest()
        index = json.loads(content)
        if sha in text and all("post/" + f in index for f in names):
            candidates.append((path, sha))
    if len(candidates) != 1:
        raise ValueError("Need one matching sealed run and inventory hash for " + str(sorted(names)))
    return candidates[0]


def publish(source, *, run_archive=None, required=(), inventory_sha256=None, root_json=()):
    """Fail before touching the desktop if any requested attachment is missing or stale."""
    source = Path(source)
    if (DEST.is_symlink() or source.resolve().is_relative_to(DEST.resolve())
            or DEST.resolve().is_relative_to(source.resolve())):
        raise ValueError("Prepare the next package outside the desktop destination")
    brief = inventory(source, new=True)
    text = "\n".join((source / f).read_text(encoding="utf-8") for f in brief if f.endswith(".md"))
    names = set(required) | set(POST_REF.findall(text)) | {f for f in brief if f.endswith(".json")}
    roots = set(root_json)
    if roots:
        if run_archive is None or names & roots:
            raise ValueError("Root JSON requires an explicit archive and unique basenames")
        names.update(roots)
    if names and run_archive is None:
        run_archive, inventory_sha256 = resolve_run(text, names)
    if not names and run_archive is None:
        if inventory_sha256 is not None:
            raise ValueError("An inventory hash requires a run archive")
        return replace_package(source, brief)
    run_archive = Path(run_archive)
    inv = run_archive / "inventory.json"
    if run_archive.is_symlink() or inv.is_symlink() or (run_archive / "post").is_symlink():
        raise ValueError("Expected an original, non-symlinked run")
    content = inv.read_bytes()
    if not inventory_sha256 or hashlib.sha256(content).hexdigest() != inventory_sha256:
        raise ValueError("Sealed inventory does not match the supplied hash")
    records = json.loads(content)
    if not names:
        names = {k[5:] for k in records if re.fullmatch(r"post/[^/]+\.json", k)}
    if not names or len(set(brief) | names) > 10:
        raise ValueError("No results or more than 10 files. Consolidate the Markdown reports first.")
    with TemporaryDirectory() as tmp:
        staged = Path(tmp) / "package"
        shutil.copytree(source, staged, symlinks=True)
        if inventory(staged, new=True) != brief:
            raise RuntimeError("Brief changed while staging")
        expected = dict(brief)
        for name in sorted(names):
            if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*\.json", name):
                raise ValueError(f"Invalid report basename: {name}")
            key = name if name in roots else "post/" + name
            original = run_archive / key
            if (key != "inventory.json" and key not in records) or original.is_symlink() or not original.is_file():
                raise ValueError(f"Missing sealed result: {key}")
            expected[name] = inventory_sha256 if key == "inventory.json" else records[key]["sha256"]
            if name in brief and brief[name] != expected[name]:
                raise ValueError(f"Stale attachment: {name}")
            shutil.copyfile(original, staged / name)
            (staged / name).chmod(0o600)
        if inventory(staged, new=True) != expected:
            raise ValueError("Staged JSON differs from sealed inventory")
        return replace_package(staged, expected)


def replace_package(source, contents):
    if DEST.is_symlink() or source.resolve().is_relative_to(DEST.resolve()):
        raise ValueError("Prepare the next package outside the desktop destination")
    DEST.parent.mkdir(parents=True, exist_ok=True)
    ARCHIVE.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (ARCHIVE / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        saved = snapshot(source, contents)
        old = inventory(DEST) if DEST.exists() else None
        if old is not None:
            snapshot(DEST, old)
        with TemporaryDirectory(dir=DEST.parent, prefix=".office-publish-") as tmp:
            staged, prior = Path(tmp) / "new", Path(tmp) / "prior"
            shutil.copytree(saved / "files", staged)
            if inventory(staged, new=True) != contents:
                raise RuntimeError("Staging verification failed")
            if old is not None:
                if inventory(DEST) != old:
                    raise RuntimeError("Destination changed during publication")
                DEST.rename(prior)
            try:
                staged.rename(DEST)
                if inventory(DEST, new=True) != contents:
                    raise RuntimeError("Desktop verification failed")
            except BaseException:
                if not staged.exists() and DEST.exists():
                    DEST.rename(staged)
                if prior.exists():
                    prior.rename(DEST)
                raise
        return saved


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("--run-archive", type=Path)
    cli.add_argument("--inventory-sha256")
    cli.add_argument("--require", action="append", default=[], metavar="REPORT.json")
    args = cli.parse_args()
    print("Verified archive", publish(args.source, run_archive=args.run_archive,
                                     inventory_sha256=args.inventory_sha256, required=args.require))
    print("Published", DEST)


if __name__ == "__main__":
    main()
