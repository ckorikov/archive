"""Schema.org graphs use public catalog identities and page content."""

from build_schema import SchemaCatalog, summarize_graph
from models import ArchiveConfig, Artifact, Author, Contacts, Course, Organization, Publication, SiteConfig

BASE = "https://example.org"


def catalog(publications: list[Publication], courses: list[Course] | None = None) -> SchemaCatalog:
    config = ArchiveConfig(
        site=SiteConfig(
            author="Jane Doe",
            alternate_names=["J. Doe"],
            contacts=Contacts(orcid="0000-0002-1825-0097"),
            affiliations=[Organization(name="University", url="https://university.example/")],
        ),
        aliases={"Uni": ["University"]},
    )
    return SchemaCatalog(BASE, config, publications, courses or [])


def test_scholarly_article_preserves_identity_and_partial_date() -> None:
    pub = Publication(
        id="P1",
        type="journalArticle",
        title="Study",
        year=2026,
        month=2,
        doi="10.1234/published",
        arxiv_id="2601.12345",
        journal="Journal",
        volume="3",
        issue="4",
        pages="1–10",
        open_access=False,
        authors=[
            Author(firstName="J.", lastName="Doe"),
            Author(firstName="John", lastName="Smith", orcid="0000-0002-1694-233X"),
        ],
        artifacts=[Artifact(kind="arxiv", url="https://arxiv.org/abs/2601.12345", arxiv_id="2601.12345")],
    )
    graph = catalog([pub])
    node = graph.publication_node(pub)
    assert node["@type"] == "ScholarlyArticle"
    assert node["@id"] == f"{BASE}/#publication-P1"
    assert node["datePublished"] == "2026-02"
    assert node["author"][0] == {"@id": f"{BASE}/about/#person"}
    assert node["author"][1]["@id"] == "https://orcid.org/0000-0002-1694-233X"
    assert node["isAccessibleForFree"] is False
    assert node["isPartOf"]["@type"] == "PublicationIssue"
    assert node["isPartOf"]["isPartOf"]["isPartOf"]["name"] == "Journal"
    assert [item["propertyID"] for item in node["identifier"]] == ["Zotero", "DOI"]
    assert node["workExample"][0]["identifier"][0]["value"] == "2601.12345"
    assert "license" not in node


def test_course_and_lecture_share_stable_ids() -> None:
    lecture = Publication(
        id="L1", type="presentation", year=2025, title="Lecture", series="AI", school="Uni", presentationType="Lecture"
    )
    course = Course.from_lectures("AI", "Uni", [lecture])
    schema = catalog([lecture], [course])
    page, node, resource = schema.course_page(course)
    assert node["@type"] == "Course"
    assert node["provider"]["@id"] == "https://university.example/"
    assert page["mainEntity"] == {"@id": node["@id"]}
    assert node["hasPart"] == [{"@id": resource["@id"]}]
    assert resource["isPartOf"] == {"@id": node["@id"]}
    assert resource["@id"] == f"{schema.course_url(course)}#publication-L1"
    assert "LearningResource" in resource["@type"]
    assert "url" not in resource


def test_listing_contains_only_visible_items_and_catalog_download() -> None:
    first = Publication(id="P1", type="journalArticle", year=2026, title="Shown")
    hidden = Publication(id="P2", type="journalArticle", year=2026, title="Hidden")
    schema = catalog([first, hidden])
    page, items, article, dataset = schema.listing(
        "/", "Publications", [schema.publication_node(first)], include_catalog=True
    )
    assert page["mainEntity"] == {"@id": items["@id"]}
    assert items["numberOfItems"] == 1
    assert items["itemListElement"] == [{"@type": "ListItem", "position": 1, "item": {"@id": article["@id"]}}]
    assert dataset["distribution"]["contentUrl"] == f"{BASE}/data/publications.json"
    assert page["hasPart"] == {"@id": dataset["@id"]}
    assert dataset["@type"] == "Dataset"


def test_conflicting_orcid_does_not_merge_with_owner() -> None:
    author = Author(firstName="Jane", lastName="Doe", orcid="0000-0002-1694-233X")
    assert catalog([]).author_node(author)["@id"] != f"{BASE}/about/#person"


def test_software_types_distinguish_repository_and_application() -> None:
    repo = Publication(id="R", type="github", year=2026, title="Code", url="https://github.com/example/repo")
    app = Publication(
        id="A", type="computerProgram", year=2026, title="App", url="https://example.org/app", license="MIT"
    )
    schema = catalog([repo, app])
    assert schema.publication_node(repo)["codeRepository"] == repo.url
    assert schema.publication_node(repo)["@type"] == "SoftwareSourceCode"
    assert schema.publication_node(app)["@type"] == "SoftwareApplication"
    assert schema.publication_node(app)["license"] == {"@type": "CreativeWork", "name": "MIT"}


def test_teaching_summary_keeps_identity_without_repeating_full_metadata() -> None:
    lecture = Publication(
        id="L1",
        type="presentation",
        year=2025,
        title="Lecture",
        series="AI",
        school="Uni",
        presentationType="Lecture",
        url="https://example.org/slides",
        authors=[Author(firstName="Jane", lastName="Doe")],
    )
    course = Course.from_lectures("AI", "Uni", [lecture])
    schema = catalog([lecture], [course])
    summary = schema.publication_summary(lecture)
    detailed = schema.publication_node(lecture)
    assert all(detailed[key] == value for key, value in summary.items())
    assert {"@id", "@type", "name", "url", "isPartOf"} == set(summary)
    assert "author" in detailed and "datePublished" in detailed


def test_inline_projection_preserves_relationships_and_full_graph() -> None:
    lecture = Publication(
        id="L", type="presentation", year=2026, title="Lecture", series="AI", presentationType="Lecture"
    )
    course = Course.from_lectures("AI", "University", [lecture])
    schema = catalog([lecture], [course])
    full = schema.course_page(course)
    detailed_lecture = full[-1]
    compact_lecture = summarize_graph(full)[-1]
    assert compact_lecture["@id"] == detailed_lecture["@id"]
    assert compact_lecture["isPartOf"] == detailed_lecture["isPartOf"]
    assert "identifier" in detailed_lecture and "identifier" not in compact_lecture
    overview = summarize_graph(full, teaching_index=True)
    assert all(node["@type"] != detailed_lecture["@type"] for node in overview)
    assert "hasPart" not in overview[-1]
