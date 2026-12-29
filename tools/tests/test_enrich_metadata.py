"""Tests for DOI-scoped author identification."""

from enrich_metadata import apply_author_orcids, enrich_author_orcids, resolve_short_dois
from models import Author, Publication


def test_only_unique_matching_author_is_enriched(monkeypatch) -> None:
    pub = Publication(
        id="P",
        type="journalArticle",
        year=2025,
        title="Paper",
        doi="10.1234/work",
        authors=[
            Author(firstName="Jane", lastName="Doe"),
            Author(firstName="John", lastName="Doe"),
            Author(firstName="A", lastName="Smith", orcid="0000-0002-1825-0097"),
        ],
    )
    metadata = [
        {"given": "Jane", "family": "Doe", "ORCID": "https://orcid.org/0000-0002-1694-233X"},
        {"given": "J", "family": "Doe", "ORCID": "https://orcid.org/0000-0002-1825-0097"},
        {"given": "A", "family": "Smith", "ORCID": "https://orcid.org/0000-0002-1694-233X"},
    ]
    monkeypatch.setattr("enrich_metadata.fetch_crossref_authors", lambda _: {"10.1234/work": metadata})
    enrich_author_orcids([pub])
    assert [a.orcid for a in pub.authors] == ["0000-0002-1694-233X", None, "0000-0002-1825-0097"]


def test_ambiguous_author_not_enriched() -> None:
    pub = Publication(
        id="P", type="journalArticle", year=2025, title="Paper", authors=[Author(firstName="Jane", lastName="Doe")]
    )
    entry = {"given": "Jane", "family": "Doe", "ORCID": "0000-0002-1825-0097"}
    apply_author_orcids(pub, [entry, entry])
    assert pub.authors[0].orcid is None


def test_resolve_short_dois_preserves_alias_and_falls_back(monkeypatch) -> None:
    pubs = [
        Publication(id="A", type="journalArticle", year=2025, title="A", doi="10/abc", short_doi="10/abc"),
        Publication(id="B", type="journalArticle", year=2025, title="B", doi="10/xyz", short_doi="10/xyz"),
    ]
    monkeypatch.setattr(
        "enrich_metadata.resolve_short_doi", lambda alias: "10.1234/full" if alias == "10/abc" else None
    )
    resolve_short_dois(pubs)
    assert [(p.doi, p.short_doi) for p in pubs] == [("10.1234/full", "10/abc"), ("10/xyz", "10/xyz")]
