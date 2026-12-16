"""The concept bank: YAML in, validated and game-ready JSON out."""
from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

import yaml

from .template import combos, render

STATUSES = {"draft", "seed", "reviewed"}
ID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MAX_COMBOS = 200


def load(root) -> list:
    out = []
    for f in sorted(Path(root).rglob("*.yaml")):
        docs = yaml.safe_load(f.read_text()) or []
        for c in (docs if isinstance(docs, list) else [docs]):
            c["_file"] = str(f)
            out.append(c)
    return out


def _need(c, key, kind, errs):
    if not isinstance(c.get(key), kind) or c.get(key) in ("", [], {}):
        errs.append(f"{c.get('id', c.get('_file'))}: missing or empty '{key}'")
        return False
    return True


def validate(concepts: list, con=None) -> tuple:
    """Return (errors, warnings). With a database connection, also resolve every law citation."""
    errs, warns, seen = [], [], set()
    for c in concepts:
        cid = c.get("id", "")
        if not ID.match(str(cid)):
            errs.append(f"{c.get('_file')}: bad id '{cid}'")
            continue
        if cid in seen:
            errs.append(f"{cid}: duplicate id")
        seen.add(cid)
        for key, kind in (("title", str), ("plain", str), ("sources", list), ("items", list)):
            _need(c, key, kind, errs)
        if c.get("status") not in STATUSES:
            errs.append(f"{cid}: status must be one of {sorted(STATUSES)}")
        if c.get("exam_section") not in (1, 2, 3, 4, None):
            errs.append(f"{cid}: exam_section must be 1-4 or omitted")
        if len(re.findall(r"[.!?](?:\s|$)", str(c.get("plain", "")))) > 3:
            warns.append(f"{cid}: 'plain' runs past three sentences")
        for s in c.get("sources") or []:
            cite, url = s.get("cite"), s.get("url")
            if not cite and not url:
                errs.append(f"{cid}: a source needs 'cite' or 'url'")
            if cite:
                if not cite.startswith("/us/"):
                    errs.append(f"{cid}: cite '{cite}' must look like /us/usc/t15/s77e")
                elif con is not None:
                    row = con.execute("SELECT heading, text FROM sections WHERE id=?", (cite,)).fetchone()
                    if row is None:
                        errs.append(f"{cid}: cite {cite} is not in the database")
                    elif s.get("expect") and str(s["expect"]).lower() not in (row[0] + " " + row[1]).lower():
                        errs.append(f"{cid}: cite {cite} does not mention '{s['expect']}'; wrong section?")
                    elif not s.get("expect"):
                        warns.append(f"{cid}: cite {cite} has no 'expect' keyword to confirm it is the right section")
            if url and not str(url).startswith("https://"):
                errs.append(f"{cid}: url must be https")
        for i, it in enumerate(c.get("items") or []):
            tag = f"{cid} item {i + 1}"
            wrong = it.get("wrong") or []
            if not it.get("stem") or it.get("correct") in (None, ""):
                errs.append(f"{tag}: needs 'stem' and 'correct'")
                continue
            if len(wrong) != 3:
                errs.append(f"{tag}: needs exactly 3 wrong options, has {len(wrong)}")
            if any(not w.get("why") for w in wrong):
                warns.append(f"{tag}: a wrong option has no 'why'")
            n = 0
            try:
                for env in combos(it.get("params")):
                    n += 1
                    if n > MAX_COMBOS:
                        errs.append(f"{tag}: more than {MAX_COMBOS} parameter combinations")
                        break
                    right = render(it["correct"], env)
                    opts = [right] + [render(w["text"], env) for w in wrong]
                    render(it["stem"], env)
                    render(it.get("explain", ""), env)
                    if len(set(opts)) != len(opts):
                        errs.append(f"{tag}: options collide for {env}: {opts}")
                        break
            except Exception as e:  # template or data error
                errs.append(f"{tag}: {e}")
    if con is None:
        warns.append("no database given: law citations were not resolved")
    return errs, warns


def export(concepts: list, include=("seed", "reviewed"), max_variants: int = 12) -> dict:
    """Flatten concepts into the JSON the game and study guide read."""
    out = []
    for c in concepts:
        if c.get("status") not in include:
            continue
        items = []
        for it in c.get("items") or []:
            variants = []
            for env in combos(it.get("params")):
                if len(variants) >= max_variants:
                    break
                variants.append({
                    "stem": render(it["stem"], env),
                    "correct": render(it["correct"], env),
                    "wrong": [{"text": render(w["text"], env), "why": render(w.get("why", ""), env)}
                              for w in it["wrong"]],
                    "explain": render(it.get("explain", ""), env),
                })
            items.append({"variants": variants})
        out.append({
            "id": c["id"], "title": c["title"], "exam_section": c.get("exam_section"),
            "status": c["status"], "checked": str(c.get("checked", "")),
            "plain": c["plain"].strip(), "misconception": c.get("misconception", ""),
            "mechanic": c.get("mechanic", ""), "changed": c.get("changed", ""),
            "sources": c["sources"], "items": items,
        })
    return {"generated": dt.date.today().isoformat(), "count": len(out), "concepts": out}


def write_export(concepts, path, **kw) -> dict:
    bank = export(concepts, **kw)
    Path(path).write_text(json.dumps(bank, indent=1, ensure_ascii=False))
    return bank
