"""Best-effort ORCID enrichment for DOI-identified publications."""

import json
import logging
import re
import unicodedata
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
from itertools import batched
from typing import Any
from urllib.parse import unquote, urlencode
from urllib.request import Request, urlopen

from models import Publication

log = logging.getLogger(__name__)
CROSSREF_WORKS = "https://api.crossref.org/works"


def normalize_doi(value: str | None) -> str | None:
    """Return a DOI without its resolver prefix."""
    if not value:
        return None
    cleaned = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", value.strip(), flags=re.I)
    cleaned = unquote(cleaned)
    return cleaned if re.fullmatch(r"(?:10\.\d{4,9}/\S+|10/[a-z0-9]+)", cleaned, re.I) else None


def resolve_short_doi(short_doi: str) -> str | None:
    """Read a shortDOI alias from the DOI Foundation's Handle resolver."""
    try:
        with urlopen(f"https://doi.org/api/handles/{short_doi}", timeout=8) as response:
            values = json.load(response)["values"]
        for value in values:
            if value.get("type") == "HS_ALIAS":
                doi = normalize_doi(value["data"]["value"])
                if doi and doi.startswith("10."):
                    return doi
    except (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError) as e:
        log.warning("Could not resolve short DOI %s: %s", short_doi, e)
    return None


def resolve_short_dois(publications: list[Publication]) -> None:
    """Resolve short DOI aliases concurrently while retaining the original identifiers."""
    aliases = list(dict.fromkeys(p.short_doi for p in publications if p.short_doi))
    if not aliases:
        return
    with ThreadPoolExecutor(max_workers=4) as executor:
        resolved = dict(zip(aliases, executor.map(resolve_short_doi, aliases), strict=True))
    for publication in publications:
        if publication.short_doi and (doi := resolved.get(publication.short_doi)):
            publication.doi = doi


def normalize_orcid(value: str | None) -> str | None:
    """Return an ORCID identifier with its validated check digit."""
    if not value:
        return None
    identifier = re.sub(r"^https?://orcid\.org/", "", value.strip(), flags=re.I).upper()
    if not re.fullmatch(r"\d{4}-\d{4}-\d{4}-\d{3}[\dX]", identifier):
        return None
    total = 0
    digits = identifier.replace("-", "")
    for digit in digits[:-1]:
        total = (total + int(digit)) * 2
    check = (12 - total % 11) % 11
    return identifier if digits[-1] == ("X" if check == 10 else str(check)) else None


def author_name(given: str, family: str) -> tuple[str, str]:
    """Normalize spacing, punctuation and case while retaining initials."""

    def normalize(value: str) -> str:
        return "".join(c for c in unicodedata.normalize("NFC", value).casefold() if c.isalnum())

    return normalize(given), normalize(family)


def fetch_crossref_authors(dois: list[str]) -> dict[str, list[dict[str, Any]]]:
    """Fetch publisher-deposited author identifiers in batches of public DOIs."""
    authors: dict[str, list[dict[str, Any]]] = {}
    for batch in batched(dois, 20, strict=False):
        params = urlencode(
            {"filter": ",".join(f"doi:{doi}" for doi in batch), "rows": len(batch), "select": "DOI,author"}
        )
        request = Request(f"{CROSSREF_WORKS}?{params}", headers={"User-Agent": "korikov.cc Archive Metadata/1.0"})
        try:
            with urlopen(request, timeout=15) as response:
                works = json.load(response)["message"]["items"]
        except (OSError, HTTPException, ValueError, KeyError, TypeError) as e:
            log.warning("Crossref metadata unavailable: %s", e)
            continue
        if not isinstance(works, list):
            log.warning("Unexpected Crossref metadata response")
            continue
        for work in works:
            if isinstance(work, dict) and isinstance(work.get("DOI"), str) and isinstance(work.get("author"), list):
                authors[work["DOI"].casefold()] = work["author"]
    return authors


def apply_author_orcids(publication: Publication, metadata: list[dict[str, Any]]) -> None:
    """Match unique complete author names within the same DOI record."""
    names = Counter(author_name(a.first_name, a.last_name) for a in publication.authors)
    candidates = [
        (author_name(a.get("given") or "", a.get("family") or ""), normalize_orcid(a.get("ORCID")))
        for a in metadata
        if isinstance(a, dict)
    ]
    occurrences = Counter(name for name, _ in candidates)
    identifiers = dict(candidates)
    for author in publication.authors:
        name = author_name(author.first_name, author.last_name)
        if all(name) and names[name] == 1 and occurrences[name] == 1 and not author.orcid:
            author.orcid = identifiers.get(name)


def enrich_author_orcids(publications: list[Publication]) -> None:
    """Fill missing author ORCIDs for Crossref DOI matches; preserve local data."""
    dois = list(
        dict.fromkeys(
            p.doi.casefold()
            for p in publications
            if p.doi and p.doi.startswith("10.") and any(not a.orcid for a in p.authors)
        )
    )
    if not dois:
        return
    metadata = fetch_crossref_authors(dois)
    for publication in publications:
        if publication.doi and (authors := metadata.get(publication.doi.casefold())):
            apply_author_orcids(publication, authors)
