"""SQLite store: every section, its place in the hierarchy, its cross-references, full-text search."""
from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

from .ecfr import parse_cfr
from .uslm import parse_usc

SCHEMA = """
CREATE TABLE IF NOT EXISTS sections(
  id TEXT PRIMARY KEY, corpus TEXT, title TEXT, num TEXT, heading TEXT,
  path TEXT, text TEXT, source_credit TEXT, status TEXT, release TEXT);
CREATE TABLE IF NOT EXISTS refs(src TEXT, dst TEXT, kind TEXT, PRIMARY KEY(src, dst, kind));
CREATE INDEX IF NOT EXISTS refs_dst ON refs(dst);
CREATE TABLE IF NOT EXISTS agencies(slug TEXT PRIMARY KEY, name TEXT, short_name TEXT, parent TEXT);
CREATE TABLE IF NOT EXISTS agency_cfr(slug TEXT, title TEXT, chapter TEXT);
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
CREATE VIRTUAL TABLE IF NOT EXISTS sections_fts USING fts5(id UNINDEXED, heading, text);
"""


def connect(path) -> sqlite3.Connection:
    con = sqlite3.connect(str(path))
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def _insert(con, rec) -> None:
    con.execute("INSERT OR REPLACE INTO sections VALUES(?,?,?,?,?,?,?,?,?,?)",
                (rec["id"], rec["corpus"], rec["title"], rec["num"], rec["heading"],
                 json.dumps(rec["path"]), rec["text"], rec["source_credit"], rec["status"], rec["release"]))
    con.execute("DELETE FROM sections_fts WHERE id=?", (rec["id"],))
    con.execute("INSERT INTO sections_fts(id, heading, text) VALUES(?,?,?)",
                (rec["id"], rec["heading"], rec["text"]))
    con.executemany("INSERT OR IGNORE INTO refs VALUES(?,?,?)",
                    [(rec["id"], d, "cites") for d in rec["refs"]])


def load_usc_file(con, path, release="") -> int:
    n = 0
    for rec in parse_usc(str(path), release=release):
        _insert(con, rec)
        n += 1
    con.commit()
    return n


def load_cfr_file(con, path, title=None, release="") -> int:
    n = 0
    for rec in parse_cfr(str(path), title=title, release=release):
        if rec["kind"] == "authority":
            con.executemany("INSERT OR IGNORE INTO refs VALUES(?,?,?)",
                            [(rec["id"], d, "authority") for d in rec["refs"]])
        else:
            _insert(con, rec)
            n += 1
    con.commit()
    return n


def load_agencies(con, path) -> int:
    data = json.loads(Path(path).read_text())
    n = 0

    def add(a, parent=""):
        nonlocal n
        slug = a.get("slug") or a.get("name", "")
        con.execute("INSERT OR REPLACE INTO agencies VALUES(?,?,?,?)",
                    (slug, a.get("name", ""), a.get("short_name") or "", parent))
        con.execute("DELETE FROM agency_cfr WHERE slug=?", (slug,))
        for ref in a.get("cfr_references", []) or []:
            con.execute("INSERT INTO agency_cfr VALUES(?,?,?)",
                        (slug, str(ref.get("title", "")), str(ref.get("chapter", ""))))
        n += 1
        for child in a.get("children", []) or []:
            add(child, slug)

    for a in data.get("agencies", []):
        add(a)
    con.commit()
    return n


def build(data_dir, db_path, log=print) -> dict:
    data_dir = Path(data_dir)
    con = connect(db_path)
    totals = {"usc": 0, "cfr": 0, "agencies": 0}
    rel = data_dir / "usc" / "RELEASE"
    release = rel.read_text().strip() if rel.exists() else ""
    for f in sorted((data_dir / "usc").glob("*.xml")):
        n = load_usc_file(con, f, release=release)
        totals["usc"] += n
        log(f"  usc  {f.name}: {n} sections")
    for f in sorted((data_dir / "cfr").glob("*.xml")):
        m = re.search(r"(\d+)", f.stem)
        dated = f.with_suffix(".date")
        n = load_cfr_file(con, f, title=m.group(1) if m else None,
                          release=dated.read_text().strip() if dated.exists() else "")
        totals["cfr"] += n
        log(f"  cfr  {f.name}: {n} sections")
    ag = data_dir / "agencies.json"
    if ag.exists():
        totals["agencies"] = load_agencies(con, ag)
    con.execute("INSERT OR REPLACE INTO meta VALUES('built_from', ?)", (str(data_dir),))
    con.commit()
    con.close()
    return totals


def get(con, ident):
    return con.execute("SELECT * FROM sections WHERE id=?", (ident,)).fetchone()


def search(con, query, limit=10, corpus=None):
    sql = ("SELECT s.id, s.heading, snippet(sections_fts, 2, '[', ']', ' ... ', 18) AS snip "
           "FROM sections_fts JOIN sections s ON s.id = sections_fts.id "
           "WHERE sections_fts MATCH ? ")
    args = [query]
    if corpus:
        sql += "AND s.corpus = ? "
        args.append(corpus)
    sql += "ORDER BY rank LIMIT ?"
    args.append(limit)
    return con.execute(sql, args).fetchall()


def doctor(con) -> list:
    rows = con.execute("SELECT corpus, title, COUNT(*) n, SUM(text='') empty FROM sections "
                       "GROUP BY corpus, title ORDER BY corpus, CAST(title AS INTEGER)").fetchall()
    return [dict(r) for r in rows]
