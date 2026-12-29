"""RSS 2.0 is generated from the same identities and data as the archive."""

from email.utils import parsedate_to_datetime
from xml.etree import ElementTree as ET

from build_rss import ATOM, DC, RSSCatalog
from models import ArchiveConfig, Artifact, Author, Course, Publication, SiteConfig

BASE = "https://example.org"
CONFIG = ArchiveConfig(site=SiteConfig(author="Owner"))
NS = {"dc": DC, "atom": ATOM}


def feed(
    publications: list[Publication], courses: list[Course] | None = None, path: str = "/", include_courses: bool = False
) -> ET.Element:
    all_courses = courses or []
    catalog = RSSCatalog(BASE, CONFIG, publications, all_courses)
    return ET.fromstring(catalog.feed(path, "Archive", publications, all_courses if include_courses else ()))


def test_publication_feed_preserves_citation_and_escapes_content() -> None:
    pub = Publication(
        id="P",
        type="journalArticle",
        year=2026,
        month=2,
        day=4,
        title="A & B < C",
        doi="10.1234/paper",
        url="https://publisher.example/paper?a=1&b=2",
        abstract="<script> & result",
        journal="Journal",
        volume="2",
        issue="3",
        pages="4–8",
        authors=[Author(firstName="A", lastName="Doe"), Author(firstName="B", lastName="Doe")],
        tags=["ai", "casimir"],
        artifacts=[Artifact(kind="arxiv", url="https://arxiv.org/abs/2601.12345")],
    )
    root = feed([pub])
    assert root.attrib["version"] == "2.0"
    channel = root.find("channel")
    assert channel.find("atom:link", NS).attrib["href"] == f"{BASE}/index.xml"
    item = channel.find("item")
    assert item.findtext("title") == pub.title
    assert item.findtext("link") == pub.url
    assert item.findtext("dc:creator", namespaces=NS) == "A Doe, B Doe"
    assert item.findtext("dc:identifier", namespaces=NS) == "https://doi.org/10.1234/paper"
    assert item.findtext("dc:date", namespaces=NS) == "2026-02-04"
    assert parsedate_to_datetime(item.findtext("pubDate")).date() == pub.pub_date
    assert [tag.text for tag in item.findall("category")] == pub.tags
    description = item.findtext("description")
    assert "&lt;script&gt; &amp; result" in description
    assert "https://arxiv.org/abs/2601.12345" in description
    assert "Journal · Vol. 2 · No. 3 · pp. 4–8" in description
    assert item.find("guid").attrib["isPermaLink"] == "false"


def test_partial_dates_are_not_invented_and_entries_are_sorted() -> None:
    pubs = [
        Publication(id="A", type="journalArticle", year=2024, title="Old"),
        Publication(id="B", type="journalArticle", year=2026, month=7, title="New"),
        Publication(id="C", type="journalArticle", year=2026, month=8, day=5, title="Newest"),
    ]
    items = feed(pubs).findall("./channel/item")
    assert [item.findtext("title") for item in items] == ["Newest", "New", "Old"]
    assert items[1].find("pubDate") is None and items[2].find("pubDate") is None
    assert items[1].findtext("dc:date", namespaces=NS) == "2026-07"
    assert items[2].findtext("dc:date", namespaces=NS) == "2024"


def test_same_publication_guid_on_archive_and_course_feeds() -> None:
    lecture = Publication(
        id="L", type="presentation", title="Lecture", year=2026, series="AI", school="Uni", presentationType="Lecture"
    )
    course = Course.from_lectures("AI", "Uni", [lecture])
    archive = feed([lecture], [course], include_courses=True).findall("./channel/item")
    teaching = feed([lecture], [course], path="/teaching/", include_courses=True).findall("./channel/item")
    course_url = f"{BASE}/teaching/{course.slug}/"
    lesson = feed([lecture], [course], path=f"/teaching/{course.slug}/").find("./channel/item")
    assert len(archive) == 2 and len(teaching) == 2
    assert archive[0].findtext("guid") == teaching[0].findtext("guid") == lesson.findtext("guid")
    assert archive[1].findtext("guid") == course_url
    assert lesson.findtext("link") == f"{course_url}#publication-L"


def test_duplicate_ids_do_not_produce_duplicate_items() -> None:
    pub = Publication(id="P", type="journalArticle", year=2026, title="Paper")
    assert len(feed([pub, pub]).findall("./channel/item")) == 1


def test_feed_catalog_reuses_prepared_entries(monkeypatch) -> None:
    from build_rss import publication_item

    calls = []

    def count(publication, *args):
        calls.append(publication.id)
        return publication_item(publication, *args)

    monkeypatch.setattr("build_rss.publication_item", count)
    publication = Publication(id="P", type="journalArticle", year=2026, title="Paper")
    catalog = RSSCatalog(BASE, CONFIG, [publication], [])
    first = ET.fromstring(catalog.feed("/", "Archive", [publication]))
    second = ET.fromstring(catalog.feed("/ai/", "AI", [publication]))
    assert calls == ["P"]
    assert ET.tostring(first.find("./channel/item")) == ET.tostring(second.find("./channel/item"))


def test_distinct_duplicate_id_records_keep_selected_metadata() -> None:
    old = Publication(id="P", type="journalArticle", year=2024, title="Old")
    new = Publication(id="P", type="journalArticle", year=2026, title="New")
    catalog = RSSCatalog(BASE, CONFIG, [old, new], [])
    all_items = ET.fromstring(catalog.feed("/", "Archive", [old, new])).findall("./channel/item")
    assert [item.findtext("title") for item in all_items] == ["New"]
    selected = ET.fromstring(catalog.feed("/topic/", "Topic", [old])).find("./channel/item")
    assert selected.findtext("title") == "Old"
