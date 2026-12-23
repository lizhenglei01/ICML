"""Group a submission's five recalculations in one fresh LO profile."""

from engine import *


class ControlEngine(Engine):
    def run(self, bs):
        pending = {digest(b): b for b in bs if digest(b) not in self.cache}
        if pending:
            with tempfile.TemporaryDirectory() as d:
                root = Path(d)
                out = root / "out"
                out.mkdir()
                paths = []
                for j, b in enumerate(pending.values()):
                    p = root / f"case{j}.xlsx"
                    p.write_bytes(b)
                    paths.append(p)
                cmd = [
                    "libreoffice",
                    "-env:UserInstallation=" + (root / "profile").as_uri(),
                    "--headless",
                    "--convert-to",
                    "xlsx",
                    "--outdir",
                    str(out),
                    *map(str, paths),
                ]
                result = subprocess.run(
                    cmd, capture_output=True, timeout=120, check=True
                )
                for sha, p in zip(pending, paths):
                    w = load_workbook(out / p.name, data_only=True)
                    errors = {key(c): c.value for c in cells(w) if c.data_type == "e"}
                    self.log.append(
                        dict(sha=sha, exit=result.returncode, errors=len(errors))
                    )
                    if errors:
                        raise ValueError(str(errors))
                    self.cache[sha] = {key(c): c.value for c in cells(w)}
        return [self.cache[digest(b)] for b in bs]
