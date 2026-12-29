"""Tests for llms.txt v2.1 and page-aligned Markdown exports."""

import re

from build_markdown import build_course_markdown, build_index_markdown, build_llms_txt, markdown_link
from models import ArchiveConfig, Contacts, Course, Publication, Section, SiteConfig

BASE = "https://example.org"


def test_llms_is_a_curated_index_with_valid_file_lists() -> None:
    config = ArchiveConfig(
        site=SiteConfig(author="Jane Doe", knows_about=["Physics"], contacts=Contacts(orcid="0000-0002-1825-0097")),
        sections=[Section(path="/", label="All"), Section(path="/physics/", label="Physics")],
    )
    publication = Publication(id="P", type="journalArticle", year=2026, title="An individual paper")
    lecture = Publication(
        id="L", type="presentation", year=2026, title="Lecture", series="Course", presentationType="Lecture"
    )
    course = Course.from_lectures("Course", "University", [lecture])
    text = build_llms_txt([publication, lecture], [course], config, BASE)
    assert text.startswith("# Jane Doe — Archive\n\n> ")
    assert f"Base URL: {BASE}/" in text
    assert f"{BASE}/physics/index.md" in text
    assert f"{BASE}/teaching/{course.slug}/index.md" in text
    assert "https://orcid.org/0000-0002-1825-0097" in text
    assert "An individual paper" not in text
    assert "## Optional" in text
    for line in text.splitlines():
        if line.startswith("- "):
            assert re.fullmatch(r"- \[[^]]+\]\(https://[^)]+\)(?:: .+)?", line), line


def test_markdown_keeps_grouping_and_falls_back_to_publication_anchor() -> None:
    data = {
        "title": "Publications",
        "stats": {"papers": 1, "courses": 0, "year_start": 2024, "year_end": 2024},
        "groups": [
            {
                "name": "Research",
                "items": [
                    {
                        "year": 2024,
                        "items": [
                            {
                                "id": "P",
                                "title": "A [test]",
                                "url": "",
                                "authors": ["Jane Doe"],
                                "doi": "10.1234/example",
                            },
                        ],
                    }
                ],
            }
        ],
    }
    text = build_index_markdown(data, BASE)
    assert "## Research" in text and "### 2024" in text
    assert r"[A \[test\]](https://example.org/#publication-P)" in text
    assert "https://doi.org/10.1234/example" in text
    assert "Jane Doe" in text


def test_course_markdown_preserves_syllabus_order_and_sections() -> None:
    data = {
        "title": "AI",
        "slug": "ai",
        "school": "University",
        "year": 2026,
        "lectures_count": 2,
        "description": "Course description.",
        "lectures": [
            {"id": "A", "title": "First", "url": "https://example.org/first", "section": "Basics"},
            {"id": "B", "title": "Second", "url": "https://example.org/second", "section": "Advanced"},
        ],
    }
    text = build_course_markdown(data, BASE)
    assert "Course description." in text
    assert text.index("### Basics") < text.index("1. [First]") < text.index("### Advanced") < text.index("2. [Second]")


def test_markdown_links_escape_titles_and_parentheses() -> None:
    assert (
        markdown_link("A [B]", "https://example.org/file(1).pdf") == r"[A \[B\]](https://example.org/file%281%29.pdf)"
    )
