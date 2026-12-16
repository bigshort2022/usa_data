"""Download the official sources. Nothing here needs an API key.

US Code: bulk USLM XML from the Office of the Law Revision Counsel (uscode.house.gov).
CFR: the eCFR API (ecfr.gov), or GovInfo bulk files as a fallback.
Agencies: the eCFR agency list, which maps each agency to its CFR chapters.
"""
from __future__ import annotations

import gzip
import io
import json
import re
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

UA = "lawbank/0.1 (personal study tool)"
USC_DOWNLOAD_PAGE = "https://uscode.house.gov/download/download.shtml"
ECFR = "https://www.ecfr.gov/api"
GOVINFO = "https://www.govinfo.gov/bulkdata/ECFR/title-{n}/ECFR-title{n}.xml"


def http_get(url: str, tries: int = 4, pause: float = 2.0) -> bytes:
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=300) as r:
                body = r.read()
                if r.headers.get("Content-Encoding") == "gzip" or body[:2] == b"\x1f\x8b":
                    body = gzip.decompress(body)
                return body
        except (urllib.error.URLError, TimeoutError, OSError) as e:  # retry with backoff
            last = e
            time.sleep(pause * (i + 1))
    raise RuntimeError(f"could not fetch {url}: {last}")


def usc_links(page_html: str, base: str = USC_DOWNLOAD_PAGE) -> dict:
    """Map 'all' and each title key ('15', '05A') to its XML zip URL on a release page."""
    out = {}
    for href in re.findall(r'href="([^"]*xml_usc[^"]+\.zip)"', page_html):
        m = re.search(r"xml_usc(\w+?)@([^/]+)\.zip$", href)
        if not m:
            continue
        key = "all" if m.group(1).lower() == "all" else m.group(1).lstrip("0") or "0"
        url = href if href.startswith("http") else urllib.request.urljoin(base, href)
        out[key] = url
        out["_release"] = m.group(2)
    return out


def fetch_usc(data_dir, titles=None, page_url: str = USC_DOWNLOAD_PAGE, log=print) -> int:
    dest = Path(data_dir) / "usc"
    dest.mkdir(parents=True, exist_ok=True)
    links = usc_links(http_get(page_url).decode("utf-8", "replace"), base=page_url)
    if not links:
        raise RuntimeError("no XML links found on the US Code download page; pass --usc-page with a release-point URL")
    release = links.pop("_release", "")
    wanted = ["all"] if not titles else [str(t).lstrip("0") for t in titles]
    count = 0
    for key in wanted:
        if key not in links:
            log(f"  no zip for title {key} at release {release}")
            continue
        log(f"  downloading {links[key]}")
        with zipfile.ZipFile(io.BytesIO(http_get(links[key]))) as z:
            for name in z.namelist():
                if name.lower().endswith(".xml"):
                    (dest / Path(name).name).write_bytes(z.read(name))
                    count += 1
    (dest / "RELEASE").write_text(release)
    return count


def cfr_titles() -> list:
    return json.loads(http_get(f"{ECFR}/versioner/v1/titles.json"))["titles"]


def fetch_cfr(data_dir, titles=None, source: str = "ecfr", pause: float = 1.0, log=print) -> int:
    dest = Path(data_dir) / "cfr"
    dest.mkdir(parents=True, exist_ok=True)
    listing = cfr_titles()
    want = {str(t) for t in titles} if titles else None
    count = 0
    for t in listing:
        n = str(t["number"])
        if t.get("reserved") or (want and n not in want):
            continue
        out = dest / f"title-{n}.xml"
        date = t.get("up_to_date_as_of") or t.get("latest_issue_date")
        stamp = dest / f"title-{n}.date"
        if out.exists() and stamp.exists() and stamp.read_text().strip() == str(date):
            log(f"  title {n}: already current ({date})")
            continue
        url = (f"{ECFR}/versioner/v1/full/{date}/title-{n}.xml" if source == "ecfr"
               else GOVINFO.format(n=n))
        log(f"  title {n}: {url}")
        out.write_bytes(http_get(url))
        stamp.write_text(str(date))
        count += 1
        time.sleep(pause)
    return count


def fetch_agencies(data_dir, log=print) -> int:
    body = http_get(f"{ECFR}/admin/v1/agencies.json")
    Path(data_dir).mkdir(parents=True, exist_ok=True)
    (Path(data_dir) / "agencies.json").write_bytes(body)
    return len(json.loads(body).get("agencies", []))
