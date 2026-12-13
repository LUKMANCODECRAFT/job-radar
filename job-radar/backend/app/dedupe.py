"""Duplicate detection.

Two layers protect against duplicates:

1. In memory, per run: the same listing surfaces under several keywords
   ("React Developer" and "Frontend Developer" both return it).
2. In the database: `jobs.fingerprint` is UNIQUE, so a listing we already
   stored (or saw on another board) is never inserted or alerted twice.
"""

import hashlib
import re
from urllib.parse import urlsplit, urlunsplit

_NOISE = re.compile(r"[^a-z0-9 ]+")
_WS = re.compile(r"\s+")
# Words that vary between boards but do not change what the job is.
_COMPANY_SUFFIXES = re.compile(
    r"\b(limited|ltd|plc|inc|llc|nigeria|nig|company|co)\b"
)


def normalise(text: str) -> str:
    text = (text or "").lower()
    text = _NOISE.sub(" ", text)
    return _WS.sub(" ", text).strip()


def normalise_company(text: str) -> str:
    return _WS.sub(" ", _COMPANY_SUFFIXES.sub("", normalise(text))).strip()


def fingerprint(title: str, company: str) -> str:
    raw = f"{normalise(title)}|{normalise_company(company)}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def canonical_url(url: str) -> str:
    """Strip tracking query strings and fragments."""
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.netloc, parts.path.rstrip("/"), "", ""))
