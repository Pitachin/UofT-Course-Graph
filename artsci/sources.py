"""Capture reproducible Arts & Science evidence without changing the old snapshots."""
import gzip
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

HERE = Path(__file__).resolve().parent
BASE = "https://artsci.calendar.utoronto.ca"
SEARCH = BASE + "/search-courses"
AREAS = BASE + "/listing-program-subject-areas"
SAMPLES = ("MAT237Y1","CSC311H1","STA302H1","ECO220Y1","BIO230H1","CHM136H1")
EVIDENCE = HERE/"evidence"
MANIFEST = EVIDENCE/"manifest.json"


def read_json(path: Path):
    """Read a UTF-8 JSON document."""
    return json.loads(path.read_text())


def write_json(path: Path, value) -> None:
    """Atomically replace generated JSON."""
    temp = path.with_suffix(path.suffix+".tmp")
    temp.write_text(json.dumps(value,ensure_ascii=False,indent=2)+"\n")
    temp.replace(path)


def page_index(link) -> int:
    """Read the named page parameter independently of other filters."""
    return int(parse_qs(urlsplit(link["href"]).query)["page"][0])


class Evidence:
    """Cache exact HTML, request URL, final URL, digest and capture time."""
    def __init__(self, offline: bool = False):
        self.offline = offline
        EVIDENCE.mkdir(exist_ok=True)
        self.rows = read_json(MANIFEST) if MANIFEST.exists() else {}
        self.session = requests.Session()
        self.session.headers["User-Agent"] = "ArtsSci-Course-Audit/1.0 (academic catalogue verification)"
        retries = Retry(total=4,backoff_factor=1,status_forcelist=(429,500,502,503,504),respect_retry_after_header=True)
        self.session.mount("https://",HTTPAdapter(max_retries=retries))

    def get(self, url: str, allow_missing: bool = False):
        """Verify cached bytes or make a serial request with retry and backoff."""
        if url not in self.rows:
            if self.offline:
                raise FileNotFoundError(f"No cached response for {url}")
            time.sleep(.22)
            r=self.session.get(url,timeout=45)
            if r.status_code not in (404,410) or not allow_missing:
                r.raise_for_status()
            body=r.content
            sha=hashlib.sha256(body).hexdigest()
            filename=sha+".html.gz"
            path=EVIDENCE/filename
            if not path.exists():
                path.write_bytes(gzip.compress(body,mtime=0))
            self.rows[url]=dict(file=filename,sha256=sha,url=r.url,status=r.status_code,
                                captured=datetime.now(timezone.utc).isoformat())
            write_json(MANIFEST,self.rows)
        entry=self.rows[url]
        body=gzip.decompress((EVIDENCE/entry["file"]).read_bytes())
        if hashlib.sha256(body).hexdigest()!=entry["sha256"]:
            raise ValueError(f"Corrupt cached response for {url}")
        if entry["status"]!=200:
            if allow_missing:
                return None
            raise ValueError(f"Missing evidence for {url}")
        return BeautifulSoup(body,"html.parser",from_encoding="utf-8")


def section_urls(soup) -> dict:
    """Read the official A–Z inventory of program areas."""
    return {urljoin(BASE,a["href"]):a.get_text(" ",strip=True) for a in soup.select('a[href^="/section/"]')}


def capture() -> None:
    """Capture the search listing, independent section inventory and review fixtures."""
    ev=Evidence()
    first=ev.get(SEARCH)
    last=page_index(first.select_one('a[title="Go to last page"]'))
    for p in range(last+1):
        ev.get(f"{SEARCH}?page={p}")
    print(f"Captured {last+1} search pages",flush=True)
    for url in section_urls(ev.get(AREAS)):
        ev.get(url)
    for code in SAMPLES:
        ev.get(BASE+"/course/"+code.lower())
    ev.get(BASE+"/understanding-courses")
    print(f"Captured {len(ev.rows)} distinct official URLs",flush=True)


if __name__=="__main__":
    capture()

