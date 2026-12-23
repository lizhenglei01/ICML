import csv, hashlib, itertools, json, re, unicodedata, zipfile
from pathlib import Path
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import xml.etree.ElementTree as ET
import requests

D = Path(__file__).resolve().parent
R = D.parent / "v30_taskC_coldstart_asset_registry"
H = D.parent / "v27_bline_new_public_companies/raw_sources"
OUT = D / "coldstart_compliance_dedupe.json"
OPEN = "redistributable_open"
LINK = "public_link_only_no_license"
UNKNOWN = "unknown_rate_limited"


def registry():
    return list(map(json.loads, (R / "source_registry.jsonl").open()))


def license_check(row):
    repo = row["repository"].removeprefix("https://github.com/")
    assert re.fullmatch(r"[\w.-]+/[\w.-]+", repo)
    try:
        res = requests.get(
            "https://api.github.com/repos/" + repo,
            timeout=12,
            headers={"User-Agent": "PublicMetadataAudit"},
            auth=lambda r: r,
        )
        code = res.status_code
        if code == 200:
            obj = res.json()
            lic = obj["license"]
            spdx = lic and lic.get("spdx_id")
            status = (
                "no_license_file"
                if lic is None
                else (
                    "unrecognized_license"
                    if spdx in (None, "NOASSERTION")
                    else "verified_spdx"
                )
            )
            group = (
                LINK
                if lic is None
                else (
                    OPEN
                    if spdx
                    in {
                        "MIT",
                        "Apache-2.0",
                        "BSD-2-Clause",
                        "BSD-3-Clause",
                        "CC0-1.0",
                        "CC-BY-4.0",
                        "Unlicense",
                        "ISC",
                        "0BSD",
                    }
                    else "copyleft_or_restricted"
                )
            )
            return dict(
                status=status,
                category=group,
                spdx=spdx,
                http=code,
                date=res.headers.get("Date"),
            )
        status = "api_rate_limited" if code in (403, 429) else "http_error"
    except (requests.RequestException, ValueError, KeyError):
        code = None
        status = "request_error"
    return dict(status=status, category=UNKNOWN, http=code)


def licenses():
    rows = registry()
    with ThreadPoolExecutor(4) as pool:
        return {r["source_id"]: x for r, x in zip(rows, pool.map(license_check, rows))}


def fallback(row):
    repo = row["repository"].split("github.com/")[1]
    try:
        res = requests.get(
            "https://api.github.com/repos/" + repo + "/license",
            params={"ref": row["source_version"]},
            timeout=12,
            auth=lambda r: r,
        )
        if res.status_code == 200:
            spdx = res.json()["license"]["spdx_id"]
            return dict(
                status=(
                    "verified_spdx"
                    if spdx and spdx != "NOASSERTION"
                    else "unrecognized_license"
                ),
                category=(
                    OPEN
                    if spdx
                    in {
                        "MIT",
                        "Apache-2.0",
                        "BSD-2-Clause",
                        "BSD-3-Clause",
                        "CC0-1.0",
                        "CC-BY-4.0",
                        "Unlicense",
                        "ISC",
                        "0BSD",
                    }
                    else "copyleft_or_restricted"
                ),
                spdx=spdx,
                http=200,
                date=res.headers.get("Date"),
                initial_status="api_rate_limited",
                scope="pinned_license",
            )
    except (requests.RequestException, ValueError, KeyError, TypeError):
        pass


def retry(l):
    rows = [r for r in registry() if l[r["source_id"]]["status"] == "api_rate_limited"]
    with ThreadPoolExecutor(3) as pool:
        for r, x in zip(rows, pool.map(fallback, rows)):
            if x:
                l[r["source_id"]] = x
    return l


def sha(b):
    return hashlib.sha256(b).hexdigest()


def integrity():
    sums = {
        Path(n.strip().lstrip("*")).name: d
        for d, n in (
            line.split(maxsplit=1)
            for line in (R / "SHA256SUMS").read_text().splitlines()
            if "sealed_raw_workbooks/" in line and line.endswith(".xlsx")
        )
    }
    actual = {
        p.name: sha(p.read_bytes())
        for p in (R / "sealed_raw_workbooks").rglob("*.xlsx")
    }
    if (
        len(actual) != 43
        or actual != sums
        or actual != {r["filename"]: r["sha256"] for r in registry()}
    ):
        raise ValueError("sealed digest mismatch")
    return actual


CORE = "docProps/core.xml"
BOOK = "xl/workbook.xml"
STYLE = "xl/styles.xml"
STRINGS = "xl/sharedStrings.xml"
ALLOW = (CORE, BOOK, STYLE, STRINGS)
RULES = {
    "email": r"[\w.+%-]+@[\w.-]+\.[A-Za-z]{2,}",
    "phone": r"(?<!\d)(?:(?:\+?86[- ]?)?1[3-9]\d{9}|(?:\+?1[- .]?)?\(?[2-9]\d{2}\)?[- .]\d{3}[- .]\d{4}|\+\d{1,3}(?:[ -]?\d){8,12})(?!\d)",
    "national_id": r"(?<!\d)[1-9]\d{5}(?:19|20)\d{2}[01]\d[0-3]\d\d{3}[\dxX](?!\d)",
    "ssn": r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)",
    "local_path": r"(?i)(?:[a-z]:[\\/](?!/)|/(?:users|home|private|mnt|media|tmp)/|\\\\[\w.-]+\\)\S+",
}


def norm(s):
    return "".join(
        c for c in unicodedata.normalize("NFKC", s).casefold() if c.isalnum()
    )


def company(s):
    return norm(
        re.sub(
            r"(?i)\b(?:incorporated|inc|corp|corporation|ltd|limited|plc|llc|co|company|ag|sa|holdings?)[\W_]*$",
            "",
            s,
        )
    ) or norm(s)


DEFAULT = set(
    "openpyxl microsoftofficeuser microsoftuser user admin administrator owner windowsuser default unknown microsoftoffice microsoft excel python xlsxwriter author username hp dell lenovo pc home test".split()
)


def metadata(path, key, org, repo):
    counts = Counter()
    authors = set()
    sheets = set()
    style = None

    def scan(s):
        for k, pat in RULES.items():
            counts[k] += len(re.findall(pat, s))

    with zipfile.ZipFile(path) as z:

        def read(name):
            if name not in ALLOW:
                raise ValueError("blocked member")
            return z.read(name) if name in z.namelist() else b""

        for e in ET.fromstring(read(BOOK)).findall("./{*}sheets/{*}sheet"):
            if n := norm(e.get("name", "")):
                sheets.add(n)
        if b := read(STYLE):
            style = sha(b)
        if b := read(CORE):
            for e in ET.fromstring(b):
                t = e.text or ""
                scan(t)
                if (
                    e.tag.split("}")[-1] in ("creator", "lastModifiedBy")
                    and norm(t) not in DEFAULT
                    and t.strip()
                ):
                    authors.add(sha(" ".join(t.casefold().split()).encode()))
        if b := read(STRINGS):
            for item in ET.fromstring(b).findall("{*}si"):
                scan("".join(t.text or "" for t in item.iterfind(".//{*}t")))
    risks = [
        dict(category=k, count=v, risk_level="high" if k != "local_path" else "medium")
        for k, v in sorted(counts.items())
        if v
    ]
    return dict(
        id=key,
        company=company(org),
        repo=repo,
        authors=authors,
        sheets=sheets,
        style=style,
        risks=risks,
    )


def load():
    data = [
        metadata(
            R / "sealed_raw_workbooks" / r["filename"],
            r["source_id"],
            r["company_or_org"],
            r["repository"],
        )
        for r in registry()
    ]
    history = {
        r["sha256"]: r["company"]
        for r in map(json.loads, (R / "historical_exclusions.jsonl").open())
    }
    for i, (digest, p) in enumerate(
        sorted((sha(p.read_bytes()), p) for p in H.rglob("*.xlsx")), 1
    ):
        data.append(metadata(p, f"holdout_{i}", history[digest], None))
    return data


def cluster(data):
    parent = {x["id"]: x["id"] for x in data}

    def root(k):
        while k != parent[k]:
            k = parent[k]
        return k

    edges = []
    for a, b in itertools.combinations(data, 2):
        u, v = a["id"], b["id"]
        j = len(a["sheets"] & b["sheets"]) / max(1, len(a["sheets"] | b["sheets"]))
        reasons = []
        if j >= 0.70:
            reasons.append("sheet_jaccard")
        if a["style"] and a["style"] == b["style"]:
            reasons.append("styles_sha256")
        if (not a["repo"] or a["repo"] != b["repo"]) and a["authors"] & b["authors"]:
            reasons.append(
                "same_author" if a["repo"] and b["repo"] else "author_repo_unconfirmed"
            )
        if a["company"] and a["company"] == b["company"]:
            reasons.append("company")
        if reasons:
            parent[root(u)] = root(v)
            edges.append(dict(pair=[u, v], jaccard=round(j, 6), reasons=reasons))
    groups = {}
    for k in parent:
        groups.setdefault(root(k), []).append(k)
    return list(groups.values()), edges


def evaluate(data, lic):
    groups, edges = cluster(data)
    assets = {
        x["id"]: dict(
            risks=x["risks"], decision="holdout" if x["id"] not in lic else "duplicate"
        )
        for x in data
    }

    def rank(k):
        return (lic[k]["category"] != OPEN, bool(assets[k]["risks"]), k)

    collided = 0
    reps = []
    pool = []
    clusters = []
    for members in groups:
        cold = [k for k in members if k in lic]
        rep = None
        if len(cold) != len(members):
            collided += len(cold)
            for k in cold:
                assets[k]["decision"] = "holdout_overlap"
        else:
            rep = min(cold, key=rank)
            reps.append(rep)
            if any(r["risk_level"] == "high" for r in assets[rep]["risks"]):
                assets[rep]["decision"] = "high_risk"
            else:
                pool.append(rep)
                assets[rep]["decision"] = (
                    "manual_path_review" if assets[rep]["risks"] else "candidate"
                )
        clusters.append(
            dict(
                members=sorted(members),
                representative=rep,
                edges=[e for e in edges if e["pair"][0] in members],
            )
        )
    funnel = [len(lic), len(lic) - collided, len(reps), len(pool)]
    return dict(
        licenses=lic,
        assets=assets,
        pairs_checked=len(data) * (len(data) - 1) // 2,
        funnel=dict(
            zip(["initial", "after_holdout", "after_dedupe", "after_high_pii"], funnel)
        ),
        duplicate_clusters=[c for c in clusters if len(c["members"]) > 1],
        singletons=[c["members"][0] for c in clusters if len(c["members"]) == 1],
        independent_recommended_pool=sorted(pool),
        clear_for_internal_review=sorted(k for k in pool if not assets[k]["risks"]),
    )


def publish(res):
    lic = res["licenses"]
    assets = res["assets"]
    pool = res["independent_recommended_pool"]
    clear = res["clear_for_internal_review"]
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n")
    with (D / "coldstart_independent_pool.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "asset_id",
                "license_category",
                "license_status",
                "spdx",
                "review",
                "registry_commit",
            ]
        )
        versions = {r["source_id"]: r["source_version"] for r in registry()}
        for k in pool:
            l = lic[k]
            w.writerow(
                [
                    k,
                    l["category"],
                    l["status"],
                    l.get("spdx"),
                    assets[k]["decision"],
                    versions[k],
                ]
            )
    counts = Counter(x["category"] for x in lic.values())
    distribution = "\n".join(
        f'| {c} | {counts[c]} | {sum(lic[k]["category"]==c for k in pool)} |'
        for c in [OPEN, LINK, "copyleft_or_restricted", UNKNOWN]
    )
    clusters = (
        "\n".join(
            "、".join(c["members"])
            + "。命中依据为 "
            + ", ".join(sorted({reason for e in c["edges"] for reason in e["reasons"]}))
            + f'，共 {len(c["edges"])} 条直接关联。代表为 '
            + (c["representative"] or "无（涉及留出）")
            + "。"
            for c in res["duplicate_clusters"]
        )
        or "无重复簇。"
    )
    risks = (
        "\n".join(
            f"- {k} · {r['category']} × {r['count']} · {r['risk_level']} · {a['decision']}"
            for k, a in assets.items()
            for r in a["risks"]
        )
        or "未命中。"
    )
    flow = " → ".join(map(str, res["funnel"].values()))
    (D / "v31_coldstart_compliance_report.md").write_text(
        f"""# V3.1 冷启动底稿预审

**{flow}**（封存 → 排除留出重合 → 每簇保留一份 → 排除高风险）。独立候选 {len(pool)} 份，其中 **{len(clear)} 份可优先进入内部受控开封审批**，另有 {len(pool)-len(clear)} 份需先复核本地路径。候选按资产计，企业身份沿用登记清单，未独立核实。

## 模板关联

对 43 份底稿和 {len(assets)-43} 份历史留出共比较 {res['pairs_checked']} 对（含留出内部）。按归一化表名 Jaccard ≥ 0.70、非空样式摘要一致、跨库非默认创建者或最后编辑者一致、归一化企业名一致取并集，再取连通分量。留出仓库未知时保守标记作者重合。优先开放许可，再优先零隐私命中，最后取资产编号字典序最小者。

{clusters}

其余 {len(res['singletons'])} 个单例见 JSON。共同编辑者仅提示潜在依赖，不能证明模板相同。元数据无法排除改名或重新排版后的复用。

## GitHub 许可

| 分类 | 原始 | 独立候选 |
|---|---:|---:|
{distribution}

按 source_id 回查 source_registry.jsonl 中的仓库与固定提交链接。GitHub 仓库 API 反映默认分支，限流后成功回查固定版本的记录标有 pinned_license。MIT 是仓库层面的开放信号，发布前仍需确认具体文件授权、保留声明并复核隐私。no_license_file 表示 API 未识别许可，论文仅给脚本和固定链接，禁止打包。NOASSERTION 保守归入受限待查，无法确认具体条款。限流项待重查。此次不分发任何原件。

## 隐私和边界

{risks}

仅扫描核心属性与共享字符串，邮箱、电话、身份证和 SSN 按高风险，本地路径按中风险。已在去重阶段剔除的风险项不重复扣减。正则可能误报或漏报，未命中不代表无隐私信息。仅通过完整文件散列核对封存，ZIP 解压限制在核心属性、工作簿表名、样式摘要和共享字符串。未读取工作表，模型答题调用为零。
"""
    )


def main(refresh=False):
    before = integrity()
    lic = (
        retry(licenses())
        if refresh or not OUT.exists()
        else json.loads(OUT.read_text())["licenses"]
    )
    assert set(lic) == {r["source_id"] for r in registry()}
    res = evaluate(load(), lic)
    if integrity() != before:
        raise ValueError("changed")
    publish(res)


if __name__ == "__main__":
    import sys

    main("--refresh" in sys.argv)
