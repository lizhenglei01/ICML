"""v328_prep. Remove only worksheet web links before frozen safety checks."""

import io, zipfile, re
from urllib.parse import urlsplit
from lxml import etree as ET
from unittest.mock import patch

REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
RID = "{" + REL + "}id"


def web(url):
    if re.search(r"[\x00-\x20\\]", url):
        return False
    u = urlsplit(url)
    if u.scheme == "mailto":
        return bool(u.path) and not u.netloc
    return u.scheme in ("http", "https") and bool(u.hostname) and u.username is None


def strip_links(raw, r):
    r.update(stripped=0, removed_nodes=0)
    sheets = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if sum(x.file_size for x in z.infolist()) > 50000000 or len(
            set(z.namelist())
        ) != len(z.namelist()):
            raise ValueError("package")
        changed = {}
        for n in z.namelist():
            if re.search(
                r"vba|externalLink|embeddings|connections\.xml|activeX|macrosheet|oleObject|ddeLink",
                n,
                re.I,
            ):
                raise ValueError("active part")
            if not n.lower().endswith((".xml", ".rels")):
                continue
            root = ET.fromstring(
                z.read(n), ET.XMLParser(resolve_entities=False, no_network=True)
            )
            if root.getroottree().docinfo.doctype:
                raise ValueError("DTD")
            if not n.lower().endswith(".rels"):
                for t in root.iter("*"):
                    name = ET.QName(t).localname.lower()
                    if name in (
                        "externallink",
                        "externalreference",
                        "externalbook",
                        "oleobject",
                        "olelink",
                        "ddelink",
                        "ddeitem",
                    ):
                        raise ValueError("active element")
                    if name in (
                        "f",
                        "formula",
                        "formula1",
                        "formula2",
                        "definedname",
                    ) and re.search(r"\[|\||\bDDE\s*\(", t.text or "", re.I):
                        raise ValueError("external formula")
                continue
            ids = set()
            for t in list(root):
                if not isinstance(t.tag, str):
                    continue
                typ = t.get("Type", "")
                key = t.get("Id")
                if (
                    t.tag != "{" + PKG + "}Relationship"
                    or not key
                    or key in ids
                    or re.search(
                        "externalLink|oleObject|vba|ddeLink|/package$", typ, re.I
                    )
                ):
                    raise ValueError("unsafe relationship")
                ids.add(key)
                target = t.get("Target", "")
                if t.get("TargetMode", "Internal") == "Internal":
                    if re.match(r"^[a-zA-Z][\w+.-]*:|^[/\\]{2}", target):
                        raise ValueError("internal URI")
                    continue
                m = re.fullmatch(r"xl/worksheets/_rels/([^/]+\.xml)\.rels", n)
                if not (
                    m
                    and t.get("TargetMode") == "External"
                    and typ == REL + "/hyperlink"
                    and web(target)
                ):
                    r["blocked"] = "external_target_outside_allowlist"
                    raise ValueError("external target")
                sheets.setdefault("xl/worksheets/" + m[1], set()).add(key)
                root.remove(t)
                changed[n] = root
        for n, keys in sheets.items():
            root = ET.fromstring(z.read(n))
            found = set()
            for group in root.findall(S + "hyperlinks"):
                for link in group.findall(S + "hyperlink"):
                    k = link.get(RID)
                    if k in keys:
                        group.remove(link)
                        found.add(k)
                        r["removed_nodes"] += 1
                if not len(group):
                    root.remove(group)
            if found != keys or any(t.get(RID) in keys for t in root.iter("*")):
                raise ValueError("unpaired links")
            r["stripped"] += len(keys)
            changed[n] = root
        if not changed:
            return raw
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as out:
            for n in z.namelist():
                out.writestr(
                    zipfile.ZipInfo(n),
                    ET.tostring(changed[n]) if n in changed else z.read(n),
                    zipfile.ZIP_DEFLATED,
                )
        return buf.getvalue()


def cleaner(mapping):
    def clean(s):
        for k, v in sorted(mapping.items(), key=lambda a: -len(a[0])):
            s = re.sub(re.escape(k), lambda _: v, s, flags=re.I)
        return s

    return clean


def sanitize(san, r):
    read = san.read

    def normalized(b):
        w = read(b)
        blanks = [c for c in san.cells(w) if c.data_type == "s" and c.value == ""]
        r.setdefault("empty_strings", len(blanks))
        for c in blanks:
            c.value = None
        return w

    with patch.object(san, "read", normalized):
        return san.sanitize("source")
