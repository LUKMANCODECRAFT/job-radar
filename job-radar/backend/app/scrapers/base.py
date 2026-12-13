"""Scraper base class.

Every board is a subclass that supplies:

* ``search_url(keyword)``  - where to fetch results for a keyword
* ``parse(html)``          - turn a results page into ``JobData`` items

Fetching and parsing are separate on purpose: ``parse`` is a pure function of
HTML, so it can be unit-tested against saved pages without touching the network,
and fixed quickly when a site changes its markup.
"""

import logging
import re
import time
from dataclasses import dataclass
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup, Tag

log = logging.getLogger(__name__)

_WS = re.compile(r"\s+")


@dataclass
class JobData:
    source: str
    title: str
    url: str
    company: str = ""
    location: str = ""
    snippet: str = ""
    posted_text: str = ""


def clean(text: str | None) -> str:
    return _WS.sub(" ", (text or "")).strip()


class ScrapeError(Exception):
    pass


class BaseScraper:
    name: str = "base"
    base_url: str = ""

    # --- to implement ---------------------------------------------------
    def search_url(self, keyword: str) -> str:
        raise NotImplementedError

    def parse(self, html: str) -> list[JobData]:
        raise NotImplementedError

    # --- shared ---------------------------------------------------------
    def absolute(self, href: str) -> str:
        return urljoin(self.base_url, href)

    def fetch_html(self, client: httpx.Client, url: str, attempts: int = 3) -> str:
        last: Exception | None = None
        for attempt in range(1, attempts + 1):
            try:
                resp = client.get(url)
                if resp.status_code in (429, 500, 502, 503, 504):
                    raise ScrapeError(f"HTTP {resp.status_code} from {url}")
                if resp.status_code >= 400:
                    # 403/404 will not fix themselves on retry.
                    raise ScrapeError(f"HTTP {resp.status_code} from {url}")
                return resp.text
            except (httpx.HTTPError, ScrapeError) as exc:
                last = exc
                retryable = isinstance(exc, httpx.HTTPError) or "HTTP 4" not in str(exc) or "429" in str(exc)
                if attempt == attempts or not retryable:
                    break
                wait = 2**attempt
                log.warning("%s: %s (attempt %d/%d), retrying in %ds", self.name, exc, attempt, attempts, wait)
                time.sleep(wait)
        raise ScrapeError(f"{self.name}: could not fetch {url}: {last}")

    def search(self, client: httpx.Client, keyword: str) -> list[JobData]:
        html = self.fetch_html(client, self.search_url(keyword))
        return self.parse(html)

    # --- helpers for subclasses ------------------------------------------
    @staticmethod
    def first_text(node: Tag, selectors: list[str]) -> str:
        for sel in selectors:
            found = node.select_one(sel)
            if found and clean(found.get_text(" ")):
                return clean(found.get_text(" "))
        return ""

    def generic_parse(self, soup: BeautifulSoup, href_pattern: re.Pattern) -> list[JobData]:
        """Last-resort parser: any link that looks like a job-detail link.

        Used when a site's card markup changes. It only reliably yields title +
        URL (plus a text snippet from the surrounding block), but that is enough
        to keep alerts flowing until the selectors are updated.
        """
        seen: set[str] = set()
        jobs: list[JobData] = []
        for a in soup.find_all("a", href=href_pattern):
            title = clean(a.get_text(" "))
            href = a.get("href", "")
            if len(title) < 4 or href in seen:
                continue
            seen.add(href)
            block = a
            for _ in range(3):
                if block.parent is not None and block.parent.name not in ("body", "html"):
                    block = block.parent
            snippet = clean(block.get_text(" "))
            if snippet.startswith(title):
                snippet = clean(snippet[len(title):])
            jobs.append(JobData(source=self.name, title=title, url=self.absolute(href), snippet=snippet[:400]))
        return jobs
