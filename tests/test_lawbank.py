import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from lawbank import concepts as cb, db, draft, fetch, template  # noqa: E402
from lawbank.cli import main  # noqa: E402
from lawbank.ecfr import cites_in, parse_cfr  # noqa: E402
from lawbank.uslm import parse_usc  # noqa: E402

FIX = Path(__file__).parent / "fixtures"
ROOT = Path(__file__).resolve().parents[1]


def test_uslm_sections_and_refs():
    recs = list(parse_usc(str(FIX / "usc15_sample.xml"), release="119-102"))
    assert [r["id"] for r in recs] == ["/us/usc/t15/s77e", "/us/usc/t15/s77w", "/us/usc/t15/s77x"]
    s5 = recs[0]
    assert s5["title"] == "15" and s5["num"] == "77e"
    assert s5["heading"].startswith("Prohibitions relating")
    assert "Unless a registration statement is in effect" in s5["text"]
    assert "(1) to make use of any means" in s5["text"]
    assert "Amendments" not in s5["text"] and "Quoted section" not in s5["text"]
    assert "48 Stat. 77" in s5["source_credit"] and "48 Stat" not in s5["text"]
    assert s5["refs"] == ["/us/usc/t15/s77c"]
    assert [p["level"] for p in s5["path"]] == ["title", "chapter", "subchapter"]
    assert s5["path"][1]["heading"] == "SECURITIES AND TRUST INDENTURES"
    assert recs[2]["status"] == "repealed"


def test_ecfr_api_dialect_and_authority():
    recs = list(parse_cfr(str(FIX / "ecfr17_api.xml")))
    secs = [r for r in recs if r["kind"] == "section"]
    auth = [r for r in recs if r["kind"] == "authority"]
    assert [s["id"] for s in secs] == ["/us/cfr/t17/s240.10b-5", "/us/cfr/t17/s240.15c6-1"]
    assert "/us/usc/t15/s78j" in secs[0]["refs"] and "/us/cfr/t17/s240.10b5-1" in secs[0]["refs"]
    assert "13 FR 8183" in secs[0]["source_credit"] and "13 FR" not in secs[0]["text"]
    assert [p["level"] for p in secs[0]["path"]] == ["title", "chapter", "part", "subpart"]
    assert auth[0]["id"] == "/us/cfr/t17/pt240"
    assert {"/us/usc/t15/s78j", "/us/usc/t15/s78o-4", "/us/usc/t12/s5221"} <= set(auth[0]["refs"])


def test_ecfr_govinfo_dialect_needs_title_hint():
    secs = [r for r in parse_cfr(str(FIX / "ecfr12_govinfo.xml"), title="12") if r["kind"] == "section"]
    assert secs[0]["id"] == "/us/cfr/t12/s220.12"
    assert "50 percent" in secs[0]["text"]


def test_cite_regex():
    assert cites_in("see 15 U.S.C. 78o-4 and 31 CFR 1023.320.") == ["/us/cfr/t31/s1023.320", "/us/usc/t15/s78o-4"]


@pytest.fixture()
def built(tmp_path):
    data = tmp_path / "data"
    (data / "usc").mkdir(parents=True)
    (data / "cfr").mkdir()
    (data / "usc" / "usc15.xml").write_bytes((FIX / "usc15_sample.xml").read_bytes())
    (data / "usc" / "RELEASE").write_text("119-102")
    (data / "cfr" / "title-17.xml").write_bytes((FIX / "ecfr17_api.xml").read_bytes())
    (data / "cfr" / "title-12.xml").write_bytes((FIX / "ecfr12_govinfo.xml").read_bytes())
    (data / "agencies.json").write_text(json.dumps({"agencies": [
        {"name": "Securities and Exchange Commission", "short_name": "SEC", "slug": "sec",
         "children": [], "cfr_references": [{"title": 17, "chapter": "II"}]}]}))
    totals = db.build(data, data / "lawbank.sqlite", log=lambda *_: None)
    return data, totals


def test_build_search_and_links(built):
    data, totals = built
    assert totals == {"usc": 3, "cfr": 3, "agencies": 1}
    con = db.connect(data / "lawbank.sqlite")
    hits = db.search(con, "registration statement")
    assert hits and hits[0]["id"].startswith("/us/usc/t15/s77")
    assert db.search(con, "settlement", corpus="cfr")[0]["id"] == "/us/cfr/t17/s240.15c6-1"
    kinds = {(r["src"], r["kind"]) for r in con.execute("SELECT src, kind FROM refs WHERE dst='/us/usc/t15/s78j'")}
    assert ("/us/cfr/t17/pt240", "authority") in kinds and ("/us/cfr/t17/s240.10b-5", "cites") in kinds
    assert db.get(con, "/us/usc/t15/s77e")["release"] == "119-102"
    assert con.execute("SELECT title, chapter FROM agency_cfr WHERE slug='sec'").fetchone()["chapter"] == "II"
    assert all(r["n"] > 0 for r in db.doctor(con))
    db.build(data, data / "lawbank.sqlite", log=lambda *_: None)  # rebuilding must not duplicate
    assert con.execute("SELECT COUNT(*) FROM sections_fts").fetchone()[0] == 6


def test_template_is_safe_and_formats():
    assert template.render("{a + b}", {"a": 50, "b": 3}) == "53"
    assert template.render("{c * 10 / p * 100:.2f}%", {"c": 6, "p": 1200}) == "5.00%"
    assert template.render("${x}", {"x": 20000}) == "$20,000"
    for bad in ("{__import__('os')}", "{a.b}", "{open('x')}", "{[1][0]}"):
        with pytest.raises(Exception):
            template.render(bad, {"a": 1})


def test_seed_bank_validates_and_exports():
    items = cb.load(ROOT / "concepts")
    errs, _ = cb.validate(items)
    assert errs == []
    bank = cb.export(items)
    assert bank["count"] == len([c for c in items if c["status"] != "draft"]) >= 20
    for c in bank["concepts"]:
        assert c["sources"] and c["plain"]
        for it in c["items"]:
            for v in it["variants"]:
                texts = [v["correct"]] + [w["text"] for w in v["wrong"]]
                assert len(set(texts)) == 4 and "{" not in "".join(texts) + v["stem"] + v["explain"]


def test_validate_catches_bad_concepts(built):
    data, _ = built
    con = db.connect(data / "lawbank.sqlite")
    good = {"id": "x-ok", "title": "t", "plain": "p.", "status": "seed",
            "sources": [{"cite": "/us/usc/t15/s77e"}],
            "items": [{"stem": "s", "correct": "a", "wrong": [{"text": t, "why": "w"} for t in "bcd"]}]}
    assert cb.validate([good], con)[0] == []
    missing = dict(good, id="x-missing", sources=[{"cite": "/us/usc/t15/s9999"}])
    collide = dict(good, id="x-collide", items=[{"stem": "s", "correct": "a",
                   "wrong": [{"text": "a", "why": "w"}, {"text": "b", "why": "w"}, {"text": "c", "why": "w"}]}])
    wrong_place = dict(good, id="x-wrong-place", sources=[{"cite": "/us/usc/t15/s77e", "expect": "margin"}])
    right_place = dict(good, id="x-right-place", sources=[{"cite": "/us/usc/t15/s77e", "expect": "Registration Statement"}])
    errs, _ = cb.validate([missing, collide, wrong_place, right_place], con)
    joined = "\n".join(errs)
    assert "not in the database" in joined and "collide" in joined
    assert "x-wrong-place" in joined and "x-right-place" not in joined


def test_draft_stub_and_command(built, tmp_path):
    data, _ = built
    con = db.connect(data / "lawbank.sqlite")
    row = db.get(con, "/us/usc/t15/s77w")
    p = draft.draft(row, tmp_path / "drafts")
    c = cb.load(tmp_path / "drafts")[0]
    assert c["status"] == "draft" and c["sources"][0]["cite"] == "/us/usc/t15/s77w"
    assert "Unlawful representations" in draft.build_prompt(row)
    fake = tmp_path / "fake.py"
    fake.write_text("import sys; sys.stdin.read(); print('id: from-model\\ntitle: T\\nplain: P.\\nstatus: reviewed\\nitems: []')")
    p = draft.draft(row, tmp_path / "d2", drafter_cmd=f"{sys.executable} {fake}")
    c = cb.load(tmp_path / "d2")[0]
    assert c["id"] == "from-model" and c["status"] == "draft"  # a model cannot mark itself reviewed
    assert cb.export([c])["count"] == 0  # drafts are never exported by default


def test_usc_link_discovery():
    html = ('<a href="releasepoints/us/pl/119/102not101/xml_uscAll@119-102not101.zip">x</a>'
            '<a href="releasepoints/us/pl/119/102not101/xml_usc15@119-102not101.zip">x</a>'
            '<a href="releasepoints/us/pl/119/102not101/xml_usc05A@119-102not101.zip">x</a>')
    links = fetch.usc_links(html)
    assert links["_release"] == "119-102not101"
    assert links["all"].endswith("xml_uscAll@119-102not101.zip") and links["all"].startswith("https://uscode.house.gov/download/")
    assert "15" in links and "5A" in links


def test_cli_end_to_end(built, tmp_path, capsys):
    data, _ = built
    base = ["--data", str(data), "--concepts", str(ROOT / "concepts")]
    assert main(base + ["show", "/us/usc/t15/s77w"]) == 0
    assert "Unlawful representations" in capsys.readouterr().out
    assert main(base + ["cites", "/us/usc/t15/s77e"]) == 0
    assert main(base + ["concepts", "coverage"]) == 0
    out = tmp_path / "bank.json"
    assert main(["--data", str(tmp_path / "nodb"), "--concepts", str(ROOT / "concepts"),
                 "concepts", "export", "--out", str(out)]) == 0
    assert json.loads(out.read_text())["count"] >= 20
    # with the tiny fixture database, most seed citations cannot resolve: validate must say so
    assert main(base + ["concepts", "validate"]) == 1


def test_web_bank_matches_concepts():
    """web/bank.json is generated; fail if someone edits concepts and forgets to re-export."""
    fresh = cb.export(cb.load(ROOT / "concepts"))
    saved = json.loads((ROOT / "web" / "bank.json").read_text())
    fresh.pop("generated"); saved.pop("generated")
    assert fresh == saved, "run: lawbank concepts export --out web/bank.json"
