"""Parse Code of Federal Regulations XML into section records.

Handles both dialects: the eCFR API (section N="240.10b-5") and the GovInfo bulk
files (section N="§ 240.10b-5"). Hierarchy is the DIV1..DIV9 elements with TYPE.
Each part's Authority line is kept as links from the part to the statutes behind it.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Iterator

DIV = re.compile(r"^DIV\d+$")
_WS = re.compile(r"[ \t\r\f\v]+")
USC_HEAD = re.compile(r"(\d+)\s+U\.\s?S\.\s?C\.")
USC_ITEM = re.compile(r"\s*(?:,\s*and|,|and)?\s*(\d+[A-Za-z]*(?:-\d+[A-Za-z]*)*)(?:\([^)]{1,12}\))*(?:\s+et seq\.?)?")
NOT_A_SECTION = re.compile(r"\s+(?:CFR|U\.\s?S\.\s?C|FR\b|Stat)")
CFR_CITE = re.compile(r"(\d+)\s+CFR\s+(\d+\.\d+[A-Za-z0-9\-]*)")
SKIP = {"HEAD", "CITA", "EDNOTE", "AUTH", "SOURCE"}


def _flat(el) -> str:
    return _WS.sub(" ", "".join(el.itertext())).strip() if el is not None else ""


def _clean_n(n: str) -> str:
    return n.replace("§", "").replace(" ", " ").strip()


def cites_in(text: str) -> list:
    out = set()
    for head in USC_HEAD.finditer(text):  # "15 U.S.C. 77c, 77d, 78o-4, and 7201 et seq."
        pos = head.end()
        while True:
            m = USC_ITEM.match(text, pos)
            if not m or NOT_A_SECTION.match(text, m.end(1)):
                break
            out.add(f"/us/usc/t{head.group(1)}/s{m.group(1)}")
            pos = m.end()
    out |= {f"/us/cfr/t{t}/s{s.rstrip('.')}" for t, s in CFR_CITE.findall(text)}
    return sorted(out)


def _body(el) -> str:
    lines = []
    for c in el:
        if c.tag in SKIP:
            continue
        t = _flat(c)
        if t:
            lines.append(t)
    return "\n".join(lines)


def parse_cfr(source, title: str | None = None, release: str | None = None) -> Iterator[dict]:
    """Yield section records, then one {"kind": "authority"} record per part."""
    stack: list = []
    for event, el in ET.iterparse(source, events=("start", "end")):
        if event == "start":
            stack.append(el)
            continue
        stack.pop()
        if not DIV.match(el.tag):
            continue
        typ = (el.get("TYPE") or "").upper()
        tnum = title
        for a in stack:
            if DIV.match(a.tag) and (a.get("TYPE") or "").upper() == "TITLE":
                tnum = tnum or _clean_n(a.get("N", ""))
        if typ == "TITLE" and not tnum:
            tnum = _clean_n(el.get("N", ""))
        if typ == "PART":
            auth = el.find("AUTH")
            part_n = _clean_n(el.get("N", ""))
            if auth is not None and tnum and part_n:
                usc = [c for c in cites_in(_flat(auth)) if c.startswith("/us/usc/")]
                if usc:
                    yield {"kind": "authority", "id": f"/us/cfr/t{tnum}/pt{part_n}", "refs": usc}
            continue
        if typ != "SECTION":
            continue
        n = _clean_n(el.get("N", ""))
        if not n or not tnum:
            continue
        ident = f"/us/cfr/t{tnum}/s{n}"
        path = [{"level": (a.get("TYPE") or "").lower(), "num": _clean_n(a.get("N", "")),
                 "heading": _flat(a.find("HEAD"))} for a in stack if DIV.match(a.tag)]
        text = _body(el)
        yield {
            "kind": "section",
            "id": ident,
            "corpus": "cfr",
            "title": str(tnum),
            "num": n,
            "heading": _flat(el.find("HEAD")),
            "path": path,
            "text": text,
            "source_credit": " ".join(_flat(c) for c in el.findall("CITA")),
            "status": "reserved" if "[Reserved]" in _flat(el.find("HEAD")) else "",
            "refs": [r for r in cites_in(text) if r != ident],
            "release": release or "",
        }
        el.clear()
