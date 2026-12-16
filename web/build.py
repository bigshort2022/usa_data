"""Make a two-file build for hosts that are happier with one page: dist/index.html with
engine.js and hall.js inlined, plus dist/bank.json. Run: python3 web/build.py"""
from pathlib import Path

web = Path(__file__).resolve().parent
dist = web.parent / "dist"
dist.mkdir(exist_ok=True)
html = (web / "index.html").read_text()
for name in ("engine.js", "hall.js"):
    tag = f'<script src="{name}"></script>'
    assert tag in html, name
    body = (web / name).read_text().replace("</script", "<\\/script")
    html = html.replace(tag, f"<script>\n/* {name} */\n{body}\n</script>")
(dist / "index.html").write_text(html)
(dist / "bank.json").write_text((web / "bank.json").read_text())
print("wrote", dist / "index.html", len(html), "bytes")
