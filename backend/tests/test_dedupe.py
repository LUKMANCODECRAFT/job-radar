from app.dedupe import canonical_url, fingerprint, normalise


def test_normalise_strips_case_and_punctuation():
    assert normalise("  Junior React-Developer (Remote)! ") == "junior react developer remote"


def test_same_role_same_fingerprint_despite_formatting():
    a = fingerprint("Junior React Developer", "Acme Technologies Limited")
    b = fingerprint("junior react developer ", "ACME Technologies Ltd")
    assert a == b


def test_company_suffix_noise_ignored_across_boards():
    assert fingerprint("Frontend Developer", "Beta Labs Nigeria Limited") == fingerprint(
        "Frontend Developer", "Beta Labs"
    )


def test_different_title_or_company_differs():
    base = fingerprint("Frontend Developer", "Beta Labs")
    assert base != fingerprint("Backend Developer", "Beta Labs")
    assert base != fingerprint("Frontend Developer", "Gamma Labs")


def test_canonical_url_drops_tracking_and_trailing_slash():
    assert (
        canonical_url("https://www.jobberman.com/listings/abc/?utm_source=x#top")
        == "https://www.jobberman.com/listings/abc"
    )
