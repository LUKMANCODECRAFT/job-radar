"""Check a scraper against a real page.

Run this on YOUR machine (where the job sites are reachable) to see exactly what
a scraper extracts, and to save a real page as a test fixture.

    python check_source.py jobberman "junior react developer"
    python check_source.py myjobmag  "react developer" --save tests/fixtures/myjobmag_real.html
    python check_source.py jobberman --file tests/fixtures/jobberman_real.html

If it prints 0 jobs, or jobs with empty company/location, the site changed its
markup: open the saved HTML, find the card, and update the selector lists at the
top of app/scrapers/<site>.py.
"""

import argparse
import sys
from pathlib import Path

import httpx

from app.config import get_settings
from app.scrapers import REGISTRY


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", choices=sorted(REGISTRY))
    ap.add_argument("keyword", nargs="?", default="react developer")
    ap.add_argument("--file", help="parse a saved HTML file instead of fetching")
    ap.add_argument("--save", help="save the fetched HTML to this path")
    args = ap.parse_args()

    scraper = REGISTRY[args.source]()
    if args.file:
        html = Path(args.file).read_text(encoding="utf-8")
        print(f"Parsing {args.file}")
    else:
        settings = get_settings()
        url = scraper.search_url(args.keyword)
        print(f"GET {url}")
        with httpx.Client(
            headers={"User-Agent": settings.user_agent}, timeout=settings.request_timeout_seconds, follow_redirects=True
        ) as client:
            html = scraper.fetch_html(client, url)
        if args.save:
            Path(args.save).parent.mkdir(parents=True, exist_ok=True)
            Path(args.save).write_text(html, encoding="utf-8")
            print(f"Saved page to {args.save}")

    jobs = scraper.parse(html)
    print(f"\n{len(jobs)} job(s) parsed\n")
    for j in jobs[:15]:
        print(f"- {j.title}\n    company : {j.company or '(empty)'}\n    location: {j.location or '(empty)'}"
              f"\n    posted  : {j.posted_text or '(empty)'}\n    url     : {j.url}")
    if not jobs:
        print("Nothing parsed. The page may be JavaScript-rendered, blocked, or use new markup.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
