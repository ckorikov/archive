"""Build page-specific Schema.org graphs from the public archive catalog."""

import json
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urljoin, urlsplit

from models import ArchiveConfig, Author, Course, Publication
from resolve_urls import course_path, page_url, publication_url

# Zotero item types and the archive's website-type overrides.
WORK_TYPES = {
    "journalArticle": "ScholarlyArticle",
    "conferencePaper": "ScholarlyArticle",
    "preprint": "ScholarlyArticle",
    "thesis": "Thesis",
    "report": "Report",
    "book": "Book",
    "bookSection": "Chapter",
    "presentation": "PresentationDigitalDocument",
    "videoRecording": "VideoObject",
    "computerProgram": "SoftwareApplication",
    "github": "SoftwareSourceCode",
    "blogPost": "BlogPosting",
    "magazineArticle": "Article",
    "webpage": "WebPage",
    "standard": "CreativeWork",
}


def reference(identifier: str) -> dict[str, str]:
    """Refer to an entity by its stable JSON-LD identifier."""
    return {"@id": identifier}


def compact(node: dict[str, Any]) -> dict[str, Any]:
    """Omit absent values while retaining meaningful false and zero values."""
    return {key: value for key, value in node.items() if value is not None and value != "" and value != []}


def identifier(name: str, value: str) -> dict[str, str]:
    """A named identifier rather than an ambiguous bare string."""
    return {"@type": "PropertyValue", "propertyID": name, "value": value}


def date_text(publication: Publication) -> str:
    """Preserve Zotero date precision without inventing a month or day."""
    parts = [f"{publication.year:04d}"]
    if publication.month:
        parts.append(f"{publication.month:02d}")
        if publication.day:
            parts.append(f"{publication.day:02d}")
    return "-".join(parts)


def organization(name: str) -> dict[str, str]:
    return {"@type": "Organization", "name": name}


def license_node(value: str | None) -> str | dict[str, str] | None:
    """Use URLs directly and represent named licenses as creative works."""
    if not value:
        return None
    if urlsplit(value).scheme in {"http", "https"}:
        return value
    return {"@type": "CreativeWork", "name": value}


def publication_container(publication: Publication) -> dict[str, Any] | None:
    """Describe the actual journal or conference proceedings, including its issue."""
    if publication.journal:
        periodical = compact({"@type": "Periodical", "name": publication.journal, "issn": publication.issn})
        if publication.volume:
            periodical = {"@type": "PublicationVolume", "volumeNumber": publication.volume, "isPartOf": periodical}
        if publication.issue:
            periodical = {"@type": "PublicationIssue", "issueNumber": publication.issue, "isPartOf": periodical}
        return periodical
    if publication.proceedings:
        return compact({"@type": "Book", "name": publication.proceedings, "isbn": publication.isbn})
    return None


@dataclass
class SchemaCatalog:
    """Resolve identities and generate graphs for the existing visible pages."""

    base_url: str
    config: ArchiveConfig
    publications: list[Publication]
    courses: list[Course]
    by_id: dict[str, Publication] = field(init=False)
    by_slug: dict[str, Course] = field(init=False)
    lecture_courses: dict[str, Course] = field(init=False)

    def __post_init__(self) -> None:
        self.base_url = self.base_url.rstrip("/")
        self.by_id = {publication.id: publication for publication in self.publications}
        self.by_slug = {course.slug: course for course in self.courses}
        self.lecture_courses = {lecture.id: course for course in self.courses for lecture in course.lectures}

    @property
    def person_id(self) -> str:
        return f"{self.base_url}/about/#person"

    def page_url(self, path: str) -> str:
        return page_url(self.base_url, path)

    def course_url(self, course: Course) -> str:
        return self.page_url(course_path(course.slug))

    def publication_id(self, publication: Publication) -> str:
        course = self.lecture_courses.get(publication.id)
        path = course_path(course.slug) if course else "/"
        return publication_url(self.base_url, path, publication.id)

    def author_node(self, author: Author) -> dict[str, Any]:
        """Use the owner identity only for configured aliases or matching ORCID."""
        owner = self.config.site
        owner_orcid = owner.contacts.orcid if owner.contacts else None
        names = {name.casefold() for name in [owner.author, *owner.alternate_names]}
        matches_orcid = bool(owner_orcid and author.orcid == owner_orcid)
        matches_alias = not author.orcid and str(author).casefold() in names
        if matches_orcid or matches_alias:
            return reference(self.person_id)
        node = {"@type": "Person", "name": str(author)}
        if author.orcid:
            url = f"https://orcid.org/{author.orcid}"
            node.update({"@id": url, "sameAs": url, "identifier": identifier("ORCID", author.orcid)})
        return node

    def publication_summary(self, publication: Publication) -> dict[str, Any]:
        """Common identity and source links for a publication entity."""
        work_type = WORK_TYPES.get(publication.type, "CreativeWork")
        if (
            publication.type == "computerProgram"
            and publication.reference_url
            and urlsplit(publication.reference_url).hostname == "github.com"
        ):
            work_type = "SoftwareSourceCode"
        if publication.is_lecture:
            work_type = [work_type, "LearningResource"]
        course = self.lecture_courses.get(publication.id)
        node = compact(
            {
                "@type": work_type,
                "@id": self.publication_id(publication),
                "name": publication.title,
                "url": urljoin(f"{self.base_url}/", publication.reference_url) if publication.reference_url else None,
            }
        )
        if course:
            node["isPartOf"] = reference(f"{self.course_url(course)}#course")
        return node

    def publication_node(self, publication: Publication) -> dict[str, Any]:
        """Full bibliographic graph for publications and individual course pages."""
        node = self.publication_summary(publication)
        ids = [identifier("Zotero", publication.id)]
        if publication.doi:
            ids.append(identifier("DOI", publication.doi))
        if publication.arxiv_id and not any(a.kind == "arxiv" for a in publication.artifacts):
            ids.append(identifier("arXiv", publication.arxiv_id))
        node.update(
            compact(
                {
                    "identifier": ids,
                    "author": [self.author_node(author) for author in publication.authors if str(author)],
                    "datePublished": date_text(publication),
                    "inLanguage": {"russian": "ru", "english": "en"}.get(publication.language, publication.language),
                    "publisher": organization(publication.publisher) if publication.publisher else None,
                    "isAccessibleForFree": publication.open_access,
                    "license": license_node(publication.license),
                }
            )
        )
        if (
            not publication.is_lecture
            and publication.pub_type
            and publication.pub_type.value
            in {
                "journalArticle",
                "conferencePaper",
                "preprint",
                "report",
            }
        ):
            node.update(
                compact(
                    {
                        "headline": publication.title,
                        "pagination": publication.pages,
                        "isPartOf": publication_container(publication),
                    }
                )
            )
        if publication.is_lecture:
            node["learningResourceType"] = "Lecture"
        if publication.pdf:
            node["encoding"] = {
                "@type": "MediaObject",
                "contentUrl": urljoin(f"{self.base_url}/", publication.pdf),
                "encodingFormat": "application/pdf",
            }
        if (
            publication.type in {"computerProgram", "github"}
            and publication.reference_url
            and urlsplit(publication.reference_url).hostname == "github.com"
        ):
            node["codeRepository"] = publication.reference_url
        self.add_artifacts(node, publication)
        return node

    def add_artifacts(self, node: dict[str, Any], publication: Publication) -> None:
        """Represent preprint versions and linked media as separate entities."""
        versions = []
        media = []
        for artifact in publication.artifacts:
            url = urljoin(f"{self.base_url}/", artifact.url)
            if artifact.kind in {"arxiv", "preprint"}:
                ids = []
                if artifact.doi:
                    ids.append(identifier("DOI", artifact.doi))
                if artifact.arxiv_id:
                    ids.append(identifier("arXiv", artifact.arxiv_id))
                versions.append(compact({"@type": "ScholarlyArticle", "@id": url, "url": url, "identifier": ids}))
            elif artifact.kind in {"slides", "video"}:
                media.append({"@type": "VideoObject" if artifact.kind == "video" else "MediaObject", "url": url})
        if versions:
            node["workExample"] = versions
        if media:
            node["associatedMedia"] = media

    def course_node(self, course: Course, *, include_lectures: bool = False) -> dict[str, Any]:
        url = self.course_url(course)
        school = course.school if course.school.casefold() != "online" else ""
        provider = organization(school) if school else None
        for org in [*self.config.site.affiliations, *self.config.site.works_for]:
            if school and self.config.normalize(org.name) == self.config.normalize(school):
                provider = compact({"@type": "Organization", "name": org.name, "@id": org.url, "url": org.url})
                break
        node = compact(
            {
                "@type": "Course",
                "@id": f"{url}#course",
                "url": url,
                "name": self.config.normalize(course.name),
                "temporalCoverage": str(course.year),
                "provider": provider,
            }
        )
        if include_lectures:
            node.update(
                compact(
                    {
                        "hasPart": [reference(self.publication_id(lecture)) for lecture in course.lectures],
                    }
                )
            )
        return node

    def node_for_item(self, item: dict) -> dict[str, Any]:
        """Select the node for a card actually rendered on a listing page."""
        if item.get("is_course"):
            return self.course_node(self.by_slug[item["slug"]])
        node = self.publication_node(self.by_id[item["id"]])
        if tags := item.get("tags"):
            node["keywords"] = tags
        return node

    def listing(
        self,
        path: str,
        title: str,
        nodes: list[dict[str, Any]],
        *,
        include_catalog: bool = False,
        extra_nodes: list[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        url = self.page_url(path)
        list_id = f"{url}#items"
        page = {
            "@type": "CollectionPage",
            "@id": f"{url}#webpage",
            "url": url,
            "name": title,
            "isPartOf": reference(f"{self.base_url}/#website"),
            "mainEntity": reference(list_id),
        }
        items = {
            "@type": "ItemList",
            "@id": list_id,
            "numberOfItems": len(nodes),
            "itemListElement": [
                {"@type": "ListItem", "position": index, "item": reference(node["@id"])}
                for index, node in enumerate(nodes, 1)
            ],
        }
        graph = [page, items, *nodes, *(extra_nodes or [])]
        if include_catalog:
            dataset = self.dataset_node()
            page["hasPart"] = reference(dataset["@id"])
            graph.append(dataset)
        return graph

    def dataset_node(self) -> dict[str, Any]:
        url = f"{self.base_url}/data/publications.json"
        return {
            "@type": "Dataset",
            "@id": f"{self.base_url}/#dataset",
            "name": "Archive publication catalog",
            "description": "Scientific publications, teaching materials and other works in the archive.",
            "url": url,
            "creator": reference(self.person_id),
            "isAccessibleForFree": True,
            "distribution": {"@type": "DataDownload", "contentUrl": url, "encodingFormat": "application/json"},
        }

    def course_page(self, course: Course) -> list[dict[str, Any]]:
        url = self.course_url(course)
        node = self.course_node(course, include_lectures=True)
        if description := self.config.course_description(course.slug):
            node["description"] = description
        page = {
            "@type": "WebPage",
            "@id": f"{url}#webpage",
            "url": url,
            "name": node["name"],
            "isPartOf": reference(f"{self.base_url}/#website"),
            "mainEntity": reference(node["@id"]),
        }
        return [page, node, *(self.publication_node(lecture) for lecture in course.lectures)]


def summarize_graph(graph: list[dict[str, Any]], *, teaching_index: bool = False) -> list[dict[str, Any]]:
    """Project the detailed graph into the smaller inline HTML representation."""
    summary = []
    for node in graph:
        is_publication = "#publication-" in node["@id"]
        if teaching_index and is_publication:
            continue
        if is_publication:
            fields = {"@id", "@type", "name", "url", "learningResourceType"}
            if "learningResourceType" in node:
                fields.add("isPartOf")
        elif teaching_index and node["@type"] == "Course":
            fields = {"@id", "@type", "name", "url", "provider", "temporalCoverage"}
        else:
            summary.append(node)
            continue
        summary.append({key: value for key, value in node.items() if key in fields})
    return summary


def schema_fields(graph: list[dict[str, Any]], *, teaching_index: bool = False) -> dict[str, str]:
    """Serialize full and compact graphs from the same source of truth."""
    return {
        "schema_json": json.dumps(graph, ensure_ascii=False, separators=(",", ":")),
        "schema_summary_json": json.dumps(
            summarize_graph(graph, teaching_index=teaching_index), ensure_ascii=False, separators=(",", ":")
        ),
    }
