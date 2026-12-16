"""Parse United States Code XML (USLM schema) into section records.

Written against the published USLM structure: uscDoc > main > title > ... > section,
where each code section carries identifier="/us/usc/t15/s77e". The parser ignores
namespaces and skips sections quoted inside notes.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Iterator

LEVELS = {"title", "subtitle", "chapter", "subchapter", "part", "subpart",
          "division", "subdivision", "article", "appendix"}
BLOCKS = {"subsection", "paragraph", "subparagraph", "clause", "subclause", "item",
          "subitem", "continuation", "p"}
SKIP = {"notes", "note", "sourceCredit", "toc", "layout"}
QUOTED = {"notes", "note", "quotedContent"}
SECTION_ID = re.compile(r"^/us/usc/t[0-9a-zA-Z]+/s[^/]+$")
_WS = re.compile(r"[ \t\r\f\v]+")


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _child(el, name):
    for c in el:
        if local(c.tag) == name:
            return c
    return None


def _flat(el) -> str:
    return _WS.sub(" ", "".join(el.itertext())).strip() if el is not None else ""


def _gather(el, out: list) -> None:
    tag = local(el.tag)
    if tag in SKIP:
        return
    if tag in BLOCKS:
        out.append("\n")
    if tag == "heading":  # a subsection heading reads as a lead-in on the same line
        out.append(_flat(el) + " \u2014 ")
        return
    if tag == "num":
        out.append(_flat(el) + " ")
        return
    if el.text:
        out.append(el.text)
    for c in el:
        _gather(c, out)
        if c.tail:
            out.append(c.tail)


def section_text(el) -> str:
    out: list = []
    for c in el:
        if local(c.tag) in ("num", "heading"):
            continue
        _gather(c, out)
        if c.tail:
            out.append(c.tail)
    lines = [_WS.sub(" ", ln).strip() for ln in "".join(out).split("\n")]
    return "\n".join(ln for ln in lines if ln)


def _refs(el) -> list:
    found = []
    for r in el.iter():
        if local(r.tag) == "ref":
            href = r.get("href", "")
            if href.startswith("/us/"):
                found.append(href)
    return sorted(set(found))


def parse_usc(source, release: str | None = None) -> Iterator[dict]:
    """Yield one dict per code section in a USLM file or file-like object."""
    stack: list = []
    for event, el in ET.iterparse(source, events=("start", "end")):
        if event == "start":
            stack.append(el)
            continue
        stack.pop()
        if local(el.tag) != "section":
            continue
        ident = el.get("identifier", "")
        if not SECTION_ID.match(ident):
            continue
        if any(local(a.tag) in QUOTED for a in stack):
            continue
        path = []
        for a in stack:
            if local(a.tag) in LEVELS:
                path.append({"level": local(a.tag), "num": _flat(_child(a, "num")),
                             "heading": _flat(_child(a, "heading"))})
        num_el = _child(el, "num")
        credit = _child(el, "sourceCredit")
        title = ident.split("/")[3][1:]
        yield {
            "id": ident,
            "corpus": "usc",
            "title": title,
            "num": (num_el.get("value") if num_el is not None and num_el.get("value") else _flat(num_el)),
            "heading": _flat(_child(el, "heading")),
            "path": path,
            "text": section_text(el),
            "source_credit": _flat(credit),
            "status": el.get("status", ""),
            "refs": [r for r in _refs(el) if r != ident],
            "release": release or "",
        }
        el.clear()
