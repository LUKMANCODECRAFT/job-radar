from .base import BaseScraper, JobData, ScrapeError
from .jobberman import JobbermanScraper
from .myjobmag import MyJobMagScraper

# To add a board: write a BaseScraper subclass and register it here.
# Government tender portals fit the same shape (search_url + parse).
REGISTRY: dict[str, type[BaseScraper]] = {
    JobbermanScraper.name: JobbermanScraper,
    MyJobMagScraper.name: MyJobMagScraper,
}


def get_scrapers(enabled: list[str]) -> list[BaseScraper]:
    return [REGISTRY[name]() for name in enabled if name in REGISTRY]


__all__ = ["BaseScraper", "JobData", "ScrapeError", "REGISTRY", "get_scrapers"]
