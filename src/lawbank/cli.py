"""Command line: fetch the law, build the database, search it, and manage concepts."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import concepts as cb
from . import db, draft, fetch

WEIGHTS = {1: 16, 2: 44, 3: 31, 4: 9}


def _titles(s):
    return [t.strip() for t in s.split(",") if t.strip()] if s else None


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="lawbank", description=__doc__)
    p.add_argument("--data", default=os.environ.get("LAWBANK_DATA", "data"),
                   help="where downloads and the database live (default ./data or $LAWBANK_DATA)")
    p.add_argument("--db", help="database path (default <data>/lawbank.sqlite)")
    p.add_argument("--concepts", default="concepts", help="concept folder (default ./concepts)")
    sub = p.add_subparsers(dest="cmd", required=True)

    f = sub.add_parser("fetch", help="download official sources")
    f.add_argument("what", choices=["usc", "cfr", "agencies", "all"])
    f.add_argument("--titles", help="comma-separated title numbers; default is every title")
    f.add_argument("--source", choices=["ecfr", "govinfo"], default="ecfr")
    f.add_argument("--usc-page", default=fetch.USC_DOWNLOAD_PAGE)

    sub.add_parser("build", help="parse downloads into the database")
    sub.add_parser("doctor", help="section counts per title, to spot parsing gaps")

    s = sub.add_parser("search", help="full-text search")
    s.add_argument("query")
    s.add_argument("--corpus", choices=["usc", "cfr"])
    s.add_argument("-n", type=int, default=10)

    sh = sub.add_parser("show", help="print one section")
    sh.add_argument("id")
    ci = sub.add_parser("cites", help="what a section cites and what cites it")
    ci.add_argument("id")

    c = sub.add_parser("concepts", help="work with the concept bank")
    cs = c.add_subparsers(dest="ccmd", required=True)
    cs.add_parser("validate")
    cs.add_parser("coverage")
    ce = cs.add_parser("export")
    ce.add_argument("--out", default="bank.json")
    ce.add_argument("--include-drafts", action="store_true")
    cd = cs.add_parser("draft")
    cd.add_argument("id", help="section id, for example /us/usc/t15/s77e")
    cd.add_argument("--drafter-cmd", help="command that reads a prompt on stdin and prints YAML")

    a = p.parse_args(argv)
    data = Path(a.data)
    dbp = Path(a.db) if a.db else data / "lawbank.sqlite"

    if a.cmd == "fetch":
        t = _titles(a.titles)
        if a.what in ("usc", "all"):
            print("US Code:", fetch.fetch_usc(data, t, page_url=a.usc_page), "files")
        if a.what in ("cfr", "all"):
            print("CFR:", fetch.fetch_cfr(data, t, source=a.source), "titles downloaded")
        if a.what in ("agencies", "all"):
            print("Agencies:", fetch.fetch_agencies(data))
        return 0

    if a.cmd == "build":
        print(json.dumps(db.build(data, dbp), indent=1))
        return 0

    if a.cmd == "concepts" and a.ccmd in ("validate", "coverage", "export"):
        items = cb.load(a.concepts)
        if a.ccmd == "coverage":
            live = [c for c in items if c.get("status") != "draft"]
            total = len(live) or 1
            print(f"{len(live)} concepts ready, {len(items) - len(live)} drafts")
            for sec, w in WEIGHTS.items():
                n = sum(1 for c in live if c.get("exam_section") == sec)
                print(f"  section {sec}: {n:3d} concepts, {100 * n / total:5.1f}% of bank, exam weight {w}%")
            other = sum(1 for c in live if c.get("exam_section") not in WEIGHTS)
            print(f"  off-syllabus: {other}")
            return 0
        con = db.connect(dbp) if dbp.exists() else None
        errs, warns = cb.validate(items, con)
        for w in warns:
            print("warning:", w)
        for e in errs:
            print("ERROR:", e)
        if a.ccmd == "validate":
            print(f"{len(items)} concepts, {len(errs)} errors, {len(warns)} warnings")
            return 1 if errs else 0
        if errs:
            print("not exporting: fix the errors above")
            return 1
        inc = ("seed", "reviewed", "draft") if a.include_drafts else ("seed", "reviewed")
        bank = cb.write_export(items, a.out, include=inc)
        print(f"wrote {a.out}: {bank['count']} concepts")
        return 0

    if not dbp.exists():
        print(f"no database at {dbp}. Run: lawbank fetch all && lawbank build", file=sys.stderr)
        return 2
    con = db.connect(dbp)

    if a.cmd == "doctor":
        for r in db.doctor(con):
            flag = "  <-- check" if r["n"] == 0 or (r["empty"] or 0) > r["n"] / 2 else ""
            print(f"{r['corpus']} title {r['title']:>4}: {r['n']:6d} sections, {r['empty'] or 0:5d} empty{flag}")
        return 0
    if a.cmd == "search":
        for r in db.search(con, a.query, a.n, a.corpus):
            print(f"{r['id']}\n  {r['heading']}\n  {r['snip']}\n")
        return 0
    if a.cmd in ("show", "cites"):
        row = db.get(con, a.id)
        if row is None:
            print("not found:", a.id, file=sys.stderr)
            return 1
        if a.cmd == "show":
            trail = " > ".join(f"{x['level']} {x['num']}".strip() for x in json.loads(row["path"]))
            print(f"{row['id']}\n{row['heading']}\n{trail}\nrelease: {row['release']}\n\n{row['text']}")
        else:
            out = [r["dst"] for r in con.execute("SELECT dst FROM refs WHERE src=? ORDER BY dst", (a.id,))]
            inn = con.execute("SELECT src, kind FROM refs WHERE dst=? ORDER BY kind, src", (a.id,)).fetchall()
            print("cites:", *out, sep="\n  ")
            print("cited by:", *[f"{r['src']} ({r['kind']})" for r in inn], sep="\n  ")
        return 0
    if a.cmd == "concepts" and a.ccmd == "draft":
        row = db.get(con, a.id)
        if row is None:
            print("not found:", a.id, file=sys.stderr)
            return 1
        print("wrote", draft.draft(row, Path(a.concepts) / "drafts", a.drafter_cmd))
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
