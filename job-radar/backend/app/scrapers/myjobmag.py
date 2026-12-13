import re
from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from .base import BaseScraper, JobData, clean


class MyJobMagScraper(BaseScraper):
    name = "myjobmag"
    base_url = "https://www.myjobmag.com"

    CARD_SELECTORS = ["li.job-list-li", "ul.job-list > li", "article"]
    TITLE_SELECTORS = ["h2 a[href*='/job/']", "li.mag-b a[href*='/job/']", "a[href*='/job/']"]
    SNIPPET_SELECTORS = ["li.job-desc", ".job-desc", "p"]
    POSTED_SELECTORS = ["li#job-date", "li.job-date", ".job-date", "time"]

    LINK_PATTERN = re.compile(r"^/job/|myjobmag\.com/job/")

    def search_url(self, keyword: str) -> str:
        return f"{self.base_url}/search/jobs?q={quote_plus(keyword)}"

    @staticmethod
    def split_title_company(raw: str) -> tuple[str, str]:
        """MyJobMag headlines read "Junior React Developer at Acme Limited"."""
        if " at " in raw:
            title, company = raw.rsplit(" at ", 1)
            return clean(title), clean(company)
        return clean(raw), ""

    def parse(self, html: str) -> list[JobData]:
        soup = BeautifulSoup(html, "lxml")
        jobs: list[JobData] = []
        seen: set[str] = set()

        cards = []
        for sel in self.CARD_SELECTORS:
            cards = soup.select(sel)
            if cards:
                break

        for card in cards:
            link = None
            for sel in self.TITLE_SELECTORS:
                link = card.select_one(sel)
                if link is not None and link.get("href"):
                    break
            if link is None or not link.get("href"):
                continue
            href = link["href"]
            if not self.LINK_PATTERN.search(href) or href in seen:
                continue
            raw_title = clean(link.get_text(" "))
            if not raw_title:
                continue
            seen.add(href)

            title, company = self.split_title_company(raw_title)
            jobs.append(
                JobData(
                    source=self.name,
                    title=title,
                    url=self.absolute(href),
                    company=company,
                    location="",  # not shown on the listing page
                    snippet=self.first_text(card, self.SNIPPET_SELECTORS)[:400],
                    posted_text=self.first_text(card, self.POSTED_SELECTORS),
                )
            )

        if jobs:
            return jobs

        fallback = self.generic_parse(soup, self.LINK_PATTERN)
        for j in fallback:
            j.title, j.company = self.split_title_company(j.title)
        return fallback
