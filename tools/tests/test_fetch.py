"""Unit tests for fetch.py: extract_related_keys and merges."""

from unittest.mock import MagicMock

import pytest

from fetch import (
    ZoteroFetcherConfig,
    extract_related_keys,
    fetch_from_zotero,
    fetch_full_items,
    fetch_publication_pages,
    merge_event_artifacts,
    merge_preprints,
    parse_item,
    parse_items,
)
from models import Artifact, Publication


class TestParseItemCreators:
    def test_software_folds_creators_into_authors_with_license(self) -> None:
        data = {
            "key": "SW1",
            "itemType": "computerProgram",
            "date": "2026",
            "title": "Sim8",
            "rights": "MIT",
            "creators": [
                {"creatorType": "programmer", "firstName": "C", "lastName": "Korikov"},
                {"creatorType": "contributor", "firstName": "A", "lastName": "Lovelace"},
            ],
        }
        pub = parse_item(data)
        assert [str(a) for a in pub.authors] == ["C Korikov", "A Lovelace"]
        assert pub.license == "MIT"

    def test_video_director_is_author(self) -> None:
        data = {
            "key": "V1",
            "itemType": "videoRecording",
            "date": "2024",
            "title": "Talk",
            "creators": [{"creatorType": "director", "firstName": "C", "lastName": "K"}],
        }
        pub = parse_item(data)
        assert [str(a) for a in pub.authors] == ["C K"]

    def test_non_software_creative_commons_license(self) -> None:
        data = {
            "key": "J1",
            "itemType": "journalArticle",
            "date": "2025",
            "title": "Paper",
            "rights": "CC-BY",
            "creators": [{"creatorType": "author", "firstName": "C", "lastName": "K"}],
        }
        pub = parse_item(data)
        assert type(pub) is Publication
        assert pub.license == "CC-BY"
        assert pub.open_access is True


def make_pub(key: str, pub_type: str, url: str | None = None) -> Publication:
    return Publication(id=key, type=pub_type, year=2024, title=f"Title {key}", url=url)


def arxiv_of(pub: Publication) -> str | None:
    return next((a.url for a in pub.artifacts if a.kind == "arxiv"), None)


class TestExtractRelatedKeys:
    def test_empty_relations(self) -> None:
        assert extract_related_keys({}) == []

    def test_single_relation(self) -> None:
        data = {"relations": {"dc:relation": "http://zotero.org/users/123/items/ABCD1234"}}
        assert extract_related_keys(data) == ["ABCD1234"]

    def test_multiple_relations(self) -> None:
        data = {
            "relations": {
                "dc:relation": [
                    "http://zotero.org/users/123/items/KEY00001",
                    "http://zotero.org/users/123/items/KEY00002",
                ]
            }
        }
        assert extract_related_keys(data) == ["KEY00001", "KEY00002"]

    def test_no_dc_relation(self) -> None:
        data = {"relations": {"owl:sameAs": "http://zotero.org/users/123/items/ABCD1234"}}
        assert extract_related_keys(data) == []

    def test_invalid_url_ignored(self) -> None:
        data = {"relations": {"dc:relation": "not-a-valid-url"}}
        assert extract_related_keys(data) == []


class TestMergePreprints:
    def test_no_relations(self) -> None:
        pubs = [
            make_pub("J1", "journalArticle"),
            make_pub("P1", "preprint", "https://arxiv.org/abs/2301.00001"),
        ]
        result = merge_preprints(pubs, {})
        assert len(result) == 2  # nothing merged

    def test_preprint_merged_into_journal(self) -> None:
        journal = make_pub("J1", "journalArticle")
        preprint = make_pub("P1", "preprint", "https://arxiv.org/abs/2301.00001")
        relations = {"P1": ["J1"]}

        result = merge_preprints([journal, preprint], relations)

        assert len(result) == 1
        assert result[0].id == "J1"
        assert arxiv_of(result[0]) == "https://arxiv.org/abs/2301.00001"

    def test_relation_from_journal_side(self) -> None:
        """Works even if only the journal has the relation (not the preprint)."""
        journal = make_pub("J1", "journalArticle")
        preprint = make_pub("P1", "preprint", "https://arxiv.org/abs/2301.00001")
        relations = {"J1": ["P1"]}

        result = merge_preprints([journal, preprint], relations)

        assert len(result) == 1
        assert arxiv_of(result[0]) == "https://arxiv.org/abs/2301.00001"

    def test_bidirectional_not_double_processed(self) -> None:
        """Zotero creates bidirectional relations; preprint must appear once."""
        journal = make_pub("J1", "journalArticle")
        preprint = make_pub("P1", "preprint", "https://arxiv.org/abs/2301.00001")
        relations = {"P1": ["J1"], "J1": ["P1"]}

        result = merge_preprints([journal, preprint], relations)

        assert len(result) == 1
        assert arxiv_of(result[0]) == "https://arxiv.org/abs/2301.00001"

    def test_preprint_without_url_skips_arxiv_url(self) -> None:
        journal = make_pub("J1", "journalArticle")
        preprint = make_pub("P1", "preprint", url=None)
        relations = {"P1": ["J1"]}

        result = merge_preprints([journal, preprint], relations)

        assert len(result) == 1
        assert arxiv_of(result[0]) is None

    def test_two_unrelated_preprints_kept(self) -> None:
        pubs = [
            make_pub("P1", "preprint", "https://arxiv.org/abs/1"),
            make_pub("P2", "preprint", "https://arxiv.org/abs/2"),
        ]
        result = merge_preprints(pubs, {"P1": ["P2"]})
        assert len(result) == 2  # preprint+preprint — no merge

    def test_conference_paper_merged(self) -> None:
        conf = make_pub("C1", "conferencePaper")
        preprint = make_pub("P1", "preprint", "https://arxiv.org/abs/2301.00001")
        relations = {"P1": ["C1"]}

        result = merge_preprints([conf, preprint], relations)

        assert len(result) == 1
        assert result[0].id == "C1"
        assert arxiv_of(result[0]) == "https://arxiv.org/abs/2301.00001"

    def test_existing_arxiv_url_not_overwritten(self) -> None:
        journal = make_pub("J1", "journalArticle")
        journal.artifacts = [Artifact(kind="arxiv", url="https://arxiv.org/abs/existing")]
        preprint = make_pub("P1", "preprint", "https://arxiv.org/abs/new")
        relations = {"P1": ["J1"]}

        result = merge_preprints([journal, preprint], relations)

        assert arxiv_of(result[0]) == "https://arxiv.org/abs/existing"


class TestMergeEventArtifacts:
    def test_slides_video_collapsed(self) -> None:
        slides = make_pub("S1", "presentation", "https://files/slides.pdf")
        video = make_pub("V1", "videoRecording", "https://youtu.be/abc")
        relations = {"V1": ["S1"]}

        result = merge_event_artifacts([slides, video], relations)

        assert len(result) == 1
        assert result[0].id == "S1"  # presentation is the surviving card
        assert [(a.kind, a.url) for a in result[0].artifacts] == [
            ("slides", "https://files/slides.pdf"),
            ("video", "https://youtu.be/abc"),  # video link preserved, not dropped
        ]

    def test_relation_from_presentation_side(self) -> None:
        slides = make_pub("S1", "presentation", "https://files/slides.pdf")
        video = make_pub("V1", "videoRecording", "https://youtu.be/abc")
        result = merge_event_artifacts([slides, video], {"S1": ["V1"]})
        assert len(result) == 1
        assert {a.kind for a in result[0].artifacts} == {"slides", "video"}

    def test_bidirectional_not_double_processed(self) -> None:
        slides = make_pub("S1", "presentation", "https://files/slides.pdf")
        video = make_pub("V1", "videoRecording", "https://youtu.be/abc")
        result = merge_event_artifacts([slides, video], {"S1": ["V1"], "V1": ["S1"]})
        assert len(result) == 1
        assert len(result[0].artifacts) == 2

    def test_single_presentation_untouched(self) -> None:
        slides = make_pub("S1", "presentation", "https://files/slides.pdf")
        result = merge_event_artifacts([slides], {})
        assert len(result) == 1
        assert result[0].artifacts == []

    def test_unrelated_presentation_and_video_kept(self) -> None:
        slides = make_pub("S1", "presentation", "https://files/slides.pdf")
        video = make_pub("V1", "videoRecording", "https://youtu.be/abc")
        result = merge_event_artifacts([slides, video], {})  # no relation
        assert len(result) == 2
        assert all(p.artifacts == [] for p in result)

    def test_two_linked_presentations_not_merged(self) -> None:
        """A slides-only cluster (e.g. a lecture run) needs both types — skip."""
        a = make_pub("A1", "presentation", "https://files/a.pdf")
        b = make_pub("B1", "presentation", "https://files/b.pdf")
        result = merge_event_artifacts([a, b], {"A1": ["B1"]})
        assert len(result) == 2
        assert all(p.artifacts == [] for p in result)

    def test_does_not_bridge_through_non_event(self) -> None:
        """presentation—paper—video must not collapse through the paper."""
        slides = make_pub("S1", "presentation", "https://files/slides.pdf")
        paper = make_pub("J1", "journalArticle")
        video = make_pub("V1", "videoRecording", "https://youtu.be/abc")
        relations = {"S1": ["J1"], "J1": ["S1", "V1"], "V1": ["J1"]}
        result = merge_event_artifacts([slides, paper, video], relations)
        assert len(result) == 3
        assert all(p.artifacts == [] for p in result)


def test_fetch_uses_full_paginated_data(monkeypatch: pytest.MonkeyPatch) -> None:
    client = MagicMock()
    first = {"data": {"key": "A", "title": "First"}}
    second = {"data": {"key": "B", "title": "Second"}}
    client.publications.return_value = [first]
    client.links = {"next": "page2"}

    def follow() -> list[dict]:
        client.links = {}
        return [second]

    client.follow.side_effect = follow
    client.items.return_value = [second, first]
    monkeypatch.setattr("fetch.zotero.Zotero", lambda *_: client)
    assert fetch_from_zotero(ZoteroFetcherConfig("key", 1)) == [first, second]
    client.item.assert_not_called()
    client.follow.assert_called_once()
    client.items.assert_called_once()


def test_invalid_page_is_rejected() -> None:
    client = MagicMock()
    client.publications.return_value = b""
    with pytest.raises(RuntimeError, match="Unexpected Zotero"):
        fetch_publication_pages(client)


def test_dropped_preprint_is_not_merged_twice() -> None:
    preprint = make_pub("P", "preprint", "https://arxiv.org/abs/1")
    first = make_pub("J1", "journalArticle")
    second = make_pub("J2", "journalArticle")
    assert merge_preprints([preprint, first, second], {"P": ["J1", "J2"]}) == [first, second]
    assert arxiv_of(first) == preprint.url
    assert arxiv_of(second) is None


def test_multiple_recordings_are_preserved() -> None:
    slides = make_pub("S", "presentation", "https://files/slides.pdf")
    videos = [make_pub(f"V{i}", "videoRecording", f"https://youtu.be/{i}") for i in range(2)]
    assert merge_event_artifacts([slides, *videos], {"S": [v.id for v in videos]}) == [slides]
    assert [a.url for a in slides.artifacts] == [slides.url, *(v.url for v in videos)]


def test_empty_website_type_and_organization_creator() -> None:
    pub = parse_item(
        {
            "key": "W",
            "itemType": "webpage",
            "websiteType": "",
            "date": "2024",
            "creators": [{"creatorType": "author", "name": "Institute"}],
        }
    )
    assert pub is not None
    assert pub.type == "webpage"
    assert str(pub.authors[0]) == "Institute"


def test_fetch_details_batches_keys_and_preserves_order() -> None:
    client = MagicMock()
    publications = [{"data": {"key": str(i)}} for i in range(51)]
    client.items.side_effect = [list(reversed(publications[:50])), publications[50:]]
    assert fetch_full_items(client, publications) == publications
    assert client.items.call_count == 2


def test_fetch_details_rejects_missing_keys() -> None:
    client = MagicMock()
    client.items.return_value = []
    with pytest.raises(RuntimeError, match="omitted"):
        fetch_full_items(client, [{"data": {"key": "A"}}])


def test_scientific_metadata_from_zotero() -> None:
    pub = parse_item(
        {
            "key": "J1",
            "itemType": "journalArticle",
            "date": "2025-01-02",
            "title": "Paper",
            "DOI": "https://doi.org/10.1234/example",
            "abstractNote": "A study.",
            "publicationTitle": "Journal",
            "volume": "5",
            "issue": "2",
            "pages": "12–20",
            "ISSN": "1234-5678",
            "rights": "All rights reserved",
            "extra": "arXiv: 2501.00001v2 [physics]\nArticle-Number: 123\nPrivate note",
            "creators": [
                {
                    "creatorType": "author",
                    "firstName": "Jane",
                    "lastName": "Doe",
                    "ORCID": "https://orcid.org/0000-0002-1825-0097",
                }
            ],
        }
    )
    assert pub is not None
    assert (pub.doi, pub.arxiv_id, pub.abstract) == ("10.1234/example", "2501.00001v2", "A study.")
    assert (pub.journal, pub.volume, pub.issue, pub.pages, pub.issn) == ("Journal", "5", "2", "12–20", "1234-5678")
    assert pub.article_number == "123"
    assert pub.rights == "All rights reserved"
    assert pub.license is None and pub.open_access is None
    assert pub.authors[0].orcid == "0000-0002-1825-0097"


def test_arxiv_preprint_and_relation_survive_merge() -> None:
    primary = {"key": "J", "itemType": "journalArticle", "date": "2025", "DOI": "10.1234/published"}
    preprint = {
        "key": "P",
        "itemType": "preprint",
        "date": "2024",
        "DOI": "10.48550/arXiv.2401.12345",
        "url": "https://arxiv.org/pdf/2401.12345v2.pdf",
        "relations": {
            "dc:relation": ["https://zotero.org/users/1/items/J", "https://zotero.org/users/1/items/PRIVATE"]
        },
    }
    [pub] = parse_items([primary, preprint])
    assert pub.doi == "10.1234/published"
    assert pub.arxiv_id == "2401.12345v2"
    assert pub.open_access is None
    assert pub.related_ids == ["P"]
    assert pub.artifacts[0].source_id == "P"
    assert pub.artifacts[0].doi == "10.48550/arXiv.2401.12345"


def test_unknown_orcid_and_missing_metadata_remain_null() -> None:
    pub = parse_item(
        {
            "key": "P",
            "itemType": "preprint",
            "date": "2025",
            "url": "https://arxiv.org/abs/hep-th/9901001v1",
            "creators": [{"creatorType": "author", "ORCID": "0000-0002-1825-0098"}],
        }
    )
    assert pub is not None
    assert pub.arxiv_id == "hep-th/9901001v1"
    assert pub.open_access is True
    assert pub.authors[0].orcid is None
    assert pub.doi is None and pub.abstract is None


def test_short_doi_is_retained() -> None:
    pub = parse_item({"key": "P", "itemType": "journalArticle", "date": "2025", "DOI": "10/abc123"})
    assert pub is not None
    assert pub.doi == pub.short_doi == "10/abc123"
