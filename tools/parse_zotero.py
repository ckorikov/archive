"""Transform public Zotero item records into archive publication metadata."""

import re
from datetime import datetime
from typing import Any
from urllib.parse import urlsplit

from enrich_metadata import normalize_doi, normalize_orcid
from models import Author, Publication

AUTHOR_TYPES = {"author", "presenter", "director", "programmer", "contributor", None}
SOFTWARE_TYPE = "computerProgram"
OPEN_LICENSE = re.compile(r"creativecommons\.org/(?:licenses|publicdomain)/|\bCC[- ](?:BY|0)\b|Creative Commons", re.I)


DATE_FORMATS = [
    ("%Y/%m/%d", lambda dt: (dt.year, dt.month, dt.day)),
    ("%Y-%m-%d", lambda dt: (dt.year, dt.month, dt.day)),
    ("%Y/%m", lambda dt: (dt.year, dt.month, None)),
    ("%Y-%m", lambda dt: (dt.year, dt.month, None)),
    ("%Y", lambda dt: (dt.year, None, None)),
]


def parse_date(date_str: str | None) -> tuple[int, int | None, int | None]:
    """Parse Zotero date string into (year, month, day)."""
    if not date_str:
        return (0, None, None)

    for fmt, extractor in DATE_FORMATS:
        try:
            return extractor(datetime.strptime(date_str, fmt))
        except ValueError:
            continue

    match = re.search(r"\b(19|20)\d{2}\b", date_str)
    if match:
        return (int(match.group()), None, None)

    return (0, None, None)


def normalize_language(lang: str | None) -> str:
    """Normalize language to 'russian' or 'english'."""
    if lang and "ru" in lang.lower():
        return "russian"
    return "english"


def empty_to_none(value: str | None) -> str | None:
    """Convert empty string to None."""
    return (value or "").strip() or None


def extract_related_keys(data: dict[str, Any]) -> list[str]:
    """Extract related item keys from Zotero relations field.

    Zotero stores relations as URLs: http://zotero.org/users/123/items/KEY
    """
    relations = data.get("relations") or {}
    dc_relation = relations.get("dc:relation") or []
    if isinstance(dc_relation, str):
        dc_relation = [dc_relation]
    matches = (re.search(r"/items/([A-Z0-9]+)$", url) for url in dc_relation)
    return [m.group(1) for m in matches if m]


def parse_item(data: dict[str, Any]) -> Publication | None:
    """Parse Zotero item data into Publication."""
    item_type = _item_type(data)
    year, month, day = parse_date(data.get("date"))
    if year == 0:
        return None

    extra = extra_fields(data.get("extra") or "")
    rights = empty_to_none(data.get("rights") or extra.get("rights"))
    license_ = publication_license(item_type, rights, extra.get("license"))
    arxiv_id = extract_arxiv_id(data, extra)
    doi = normalize_doi(data.get("DOI") or extra.get("doi"))

    return Publication(
        id=data["key"],
        type=item_type,
        year=year,
        month=month,
        day=day,
        title=data.get("title", "Untitled"),
        authors=_authors(data),
        tags=[tag["tag"] for tag in data.get("tags", [])],
        url=empty_to_none(data.get("url")),
        doi=doi,
        short_doi=doi if doi and doi.startswith("10/") else None,
        arxiv_id=arxiv_id,
        abstract=empty_to_none(data.get("abstractNote")),
        journal=empty_to_none(data.get("publicationTitle") or extra.get("container-title")),
        conference=empty_to_none(data.get("conferenceName") or extra.get("event-title")),
        proceedings=empty_to_none(data.get("proceedingsTitle")),
        publisher=empty_to_none(data.get("publisher")),
        institution=empty_to_none(data.get("university") or data.get("institution")),
        volume=empty_to_none(data.get("volume") or extra.get("volume")),
        issue=empty_to_none(data.get("issue") or extra.get("issue")),
        pages=empty_to_none(data.get("pages") or extra.get("page")),
        article_number=empty_to_none(
            data.get("articleNumber") or extra.get("article-number") or extra.get("article number")
        ),
        issn=empty_to_none(data.get("ISSN") or extra.get("issn")),
        isbn=empty_to_none(data.get("ISBN") or extra.get("isbn")),
        rights=rights,
        license=license_,
        open_access=open_access_status(item_type, license_, arxiv_id, extra),
        related_ids=extract_related_keys(data),
        language=normalize_language(data.get("language")),
        course=empty_to_none(data.get("series")),
        school=empty_to_none(data.get("place")),
        section=empty_to_none(data.get("sessionTitle")),
        presentationType=empty_to_none(data.get("presentationType")),
    )


def extra_fields(extra: str) -> dict[str, str]:
    """Read Zotero Extra's named metadata fields without publishing free-form notes."""
    fields: dict[str, str] = {}
    for line in extra.splitlines():
        name, separator, value = line.partition(":")
        if separator and value.strip():
            fields.setdefault(name.strip().casefold(), value.strip())
    return fields


def extract_arxiv_id(data: dict[str, Any], extra: dict[str, str]) -> str | None:
    """Recognize modern and legacy arXiv identifiers, including version suffixes."""
    candidates = [extra.get("arxiv"), data.get("archiveID")]
    url = urlsplit(data.get("url") or "")
    if url.hostname in {"arxiv.org", "www.arxiv.org", "export.arxiv.org"}:
        candidates.append(re.sub(r"^/(?:abs|pdf|html)/|\.pdf$", "", url.path))
    doi = normalize_doi(data.get("DOI") or extra.get("doi"))
    if doi and doi.casefold().startswith("10.48550/arxiv."):
        candidates.append(doi[len("10.48550/arxiv.") :])
    for candidate in candidates:
        if not candidate:
            continue
        match = re.fullmatch(
            r"(?:arxiv:\s*)?((?:\d{4}\.\d{4,5}|[a-z][a-z.\-]*/\d{7})(?:v\d+)?)(?:\s+\[[^]]+\])?",
            candidate.strip(),
            re.I,
        )
        if match:
            return match.group(1)
    return None


def publication_license(item_type: str, rights: str | None, explicit_license: str | None) -> str | None:
    """Store licenses independently from copyright statements."""
    if explicit_license:
        return explicit_license
    if not rights:
        return None
    if item_type == SOFTWARE_TYPE or OPEN_LICENSE.search(rights):
        return rights
    return None


def open_access_status(
    item_type: str, license_: str | None, arxiv_id: str | None, extra: dict[str, str]
) -> bool | None:
    """Return confirmed access status; unknown access is represented by null."""
    explicit = extra.get("open access", "").casefold()
    if explicit in {"yes", "true", "open"}:
        return True
    if explicit in {"no", "false", "closed"}:
        return False
    if item_type == "preprint" and arxiv_id:
        return True
    if license_ and OPEN_LICENSE.search(license_):
        return True
    return None


def _item_type(data: dict[str, Any]) -> str:
    """Zotero itemType, overridden by a lowercased websiteType when present."""
    if website_type := data.get("websiteType"):
        return website_type.lower()
    return data.get("itemType", "")


def _authors(data: dict[str, Any]) -> list[Author]:
    """Creators whose role answers "who made it" (see AUTHOR_TYPES)."""
    return [
        Author(
            firstName=c.get("firstName", ""),
            lastName=c.get("lastName", c.get("name", "")),
            orcid=normalize_orcid(c.get("ORCID") or c.get("orcid")),
        )
        for c in data.get("creators", [])
        if c.get("creatorType") in AUTHOR_TYPES
    ]
