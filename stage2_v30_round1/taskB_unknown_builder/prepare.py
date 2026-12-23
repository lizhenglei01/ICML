from pathlib import Path
import hashlib, json, re, shutil

pool = Path("../v25_external_30_pool")
records = []
for i, name in enumerate(
    [
        "Financial-Analysis_Dell-MSFT_V1",
        "TCS_Equity_Research_DCF_Model",
        "CGPower_Research_Model",
    ],
    1,
):
    p = pool / "raw_verified" / (name + ".xlsx")
    q = Path(f"private/dev_{i:02}.xlsx")
    shutil.copyfile(p, q)
    url = next(
        x.split('"')[3]
        for x in (pool / "frozen_manifest_30.json").read_text().splitlines()
        if '"source_url"' in x and p.name in x
    )
    records.append(
        dict(
            source_id=q.stem,
            group=name,
            url=url,
            sha256=hashlib.sha256(q.read_bytes()).hexdigest(),
            split="exposed development only; local analysis authorized; redistribution unverified",
        )
    )
Path("private/sources.json").write_text(json.dumps(records, indent=2))
