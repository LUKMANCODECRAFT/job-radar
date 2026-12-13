from app.scrapers import JobbermanScraper, MyJobMagScraper


def test_jobberman_parses_cards(fixture_html):
    jobs = JobbermanScraper().parse(fixture_html("jobberman_results.html"))
    # The repeated Acme link has a different query string, so the raw parser keeps both;
    # de-duplication is the pipeline's job, not the parser's.
    titles = [j.title for j in jobs]
    assert "Junior React Developer" in titles
    assert "Frontend Developer (React)" in titles
    first = jobs[0]
    assert first.company == "Acme Technologies Limited"
    assert first.location == "Lagos"
    assert first.posted_text == "2 days ago"
    assert first.url.startswith("https://www.jobberman.com/listings/junior-react-developer-abc123")
    assert first.source == "jobberman"


def test_jobberman_skips_cards_without_listing_link(fixture_html):
    jobs = JobbermanScraper().parse(fixture_html("jobberman_results.html"))
    assert all("/listings/" in j.url for j in jobs)


def test_jobberman_search_url_is_encoded():
    assert JobbermanScraper().search_url("Junior React Developer") == (
        "https://www.jobberman.com/jobs?q=Junior+React+Developer"
    )


def test_jobberman_fallback_when_markup_changes(fixture_html):
    jobs = JobbermanScraper().parse(fixture_html("jobberman_changed_markup.html"))
    assert {j.title for j in jobs} == {"React Native Developer", "UI Engineer"}
    assert all(j.url.startswith("https://www.jobberman.com/listings/") for j in jobs)


def test_myjobmag_splits_title_and_company(fixture_html):
    jobs = MyJobMagScraper().parse(fixture_html("myjobmag_results.html"))
    by_title = {j.title: j for j in jobs}
    assert by_title["Junior React Developer"].company == "Acme Technologies Ltd"
    assert by_title["Senior React Engineer"].company == "Omega Plc"
    assert by_title["Web Developer Intern"].company == ""
    assert by_title["Junior React Developer"].posted_text == "Posted: December 11, 2026"
    assert len(jobs) == 3  # the ad <li> is ignored


def test_myjobmag_title_with_at_inside_role_name():
    title, company = MyJobMagScraper.split_title_company("Customer Service Rep at Cafe at Corner Ltd")
    # Split on the LAST " at ": everything before is the role.
    assert (title, company) == ("Customer Service Rep at Cafe", "Corner Ltd")


def test_empty_page_returns_empty_list():
    assert JobbermanScraper().parse("<html><body><p>No results</p></body></html>") == []
    assert MyJobMagScraper().parse("<html><body></body></html>") == []
