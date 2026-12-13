import re
from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from .base import BaseScraper, JobData, clean


class JobbermanScraper(BaseScraper):
    name = "jobberman"
    base_url = "https://www.jobberman.com"

    # If Jobberman changes its markup, edit these lists first. Each entry is a CSS
    # selector tried in order; the first one that yields text wins.
    CARD_SELECTORS = [
        "[data-cy='listing-cards-components']",
        "div.mx-5.md\\:mx-0.flex.flex-wrap",
        "article",
    ]
    TITLE_SELECTORS = ["[data-cy='listing-title-link']", "a[href*='/listings/']"]
    COMPANY_SELECTORS = ["[data-cy='company-name']", "p.text-link-500", "p.text-sm.text-link-500"]
    LOCATION_SELECTORS = ["[data-cy='location']", "span.text-sm.text-gray-500", "div.text-sm.text-gray-500"]
    SNIPPET_SELECTORS = ["[data-cy='description']", "p.text-sm.text-gray-500", "p"]
    POSTED_SELECTORS = ["[data-cy='posted-time']", "p.text-sm.text-gray-400", "time"]

    LINK_PATTERN = re.compile(r"/listings/")

    def search_url(self, keyword: str) -> str:
        return f"{self.base_url}/jobs?q={quote_plus(keyword)}"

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
            title = clean(link.get_text(" "))
            if not title:
                continue
            seen.add(href)
            jobs.append(
                JobData(
                    source=self.name,
                    title=title,
                    url=self.absolute(href),
                    company=self.first_text(card, self.COMPANY_SELECTORS),
                    location=self.first_text(card, self.LOCATION_SELECTORS),
                    snippet=self.first_text(card, self.SNIPPET_SELECTORS)[:400],
                    posted_text=self.first_text(card, self.POSTED_SELECTORS),
                )
            )

        if jobs:
            return jobs
        # Markup changed? Fall back to "any link that looks like a job".
        return self.generic_parse(soup, self.LINK_PATTERN)
