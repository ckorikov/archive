"""Generate RSS 2.0 from the archive catalog rather than Hugo page dates."""

from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from email.utils import format_datetime
from html import escape
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree as ET

from models import ArchiveConfig, Course, Publication, format_partial_date
from resolve_urls import course_path, page_url, publication_url

ATOM = "http://www.w3.org/2005/Atom"
DC = "http://purl.org/dc/elements/1.1/"
ET.register_namespace("atom", ATOM)
ET.register_namespace("dc", DC)


@dataclass(frozen=True)
class FeedItem:
    title: str
    link: str
    guid: str
    sort_date: tuple[int, int, int]
    description: str
    creators: list[str] = field(default_factory=list)
    categories: list[str] = field(default_factory=list)
    doi: str | None = None
    language: str | None = None
    is_permalink: bool = False


def rss_date(parts: tuple[int, int, int]) -> str | None:
    """RSS dates need a full day; do not invent one for incomplete Zotero dates."""
    if not all(parts):
        return None
    try:
        value = date(*parts)
    except ValueError:
        return None
    return format_datetime(datetime(value.year, value.month, value.day, tzinfo=UTC), usegmt=True)


def web_url(base_url: str, value: str | None) -> str | None:
    """Resolve archive-relative addresses and reject non-web links."""
    if not value:
        return None
    try:
        url = urljoin(page_url(base_url), value)
        parsed = urlsplit(url)
    except ValueError:
        return None
    return url if parsed.scheme in {"http", "https"} and parsed.netloc else None


def html_link(url: str, label: str) -> str:
    return f'<a href="{escape(url, quote=True)}">{escape(label)}</a>'


def paragraph(text: str) -> str:
    return f"<p>{escape(text)}</p>"


def publication_description(publication: Publication, base_url: str, archive_url: str) -> str:
    """Provide citation metadata and plain-text abstract as safe HTML."""
    details = [format_partial_date(publication.date_sort_key)]
    details.extend(value for value in (publication.journal, publication.proceedings, publication.conference) if value)
    if publication.volume:
        details.append(f"Vol. {publication.volume}")
    if publication.issue:
        details.append(f"No. {publication.issue}")
    if publication.pages:
        details.append(f"pp. {publication.pages}")
    if publication.article_number:
        details.append(f"Article {publication.article_number}")
    lines = [paragraph(" · ".join(details))]
    if publication.abstract:
        lines.extend(paragraph(text) for text in publication.abstract.splitlines() if text.strip())
    links = [html_link(archive_url, "Archive entry")]
    if publication.doi:
        links.append(html_link(f"https://doi.org/{publication.doi}", f"DOI: {publication.doi}"))
    if pdf := web_url(base_url, publication.pdf):
        links.append(html_link(pdf, "PDF"))
    artifact_urls = [(artifact.kind, web_url(base_url, artifact.url)) for artifact in publication.artifacts]
    links.extend(html_link(url, kind) for kind, url in artifact_urls if url)
    lines.append(f"<p>{' · '.join(links)}</p>")
    return "\n".join(lines)


def publication_item(publication: Publication, config: ArchiveConfig, base_url: str, course: Course | None) -> FeedItem:
    """Keep a publication GUID independent of its title, URL and course slug."""
    archive_path = course_path(course.slug) if course else "/"
    archive_url = publication_url(base_url, archive_path, publication.id)
    return FeedItem(
        title=publication.title,
        link=web_url(base_url, publication.reference_url) or archive_url,
        guid=f"{page_url(base_url)}#publication-{publication.id}",
        sort_date=publication.date_sort_key,
        description=publication_description(publication, base_url, archive_url),
        creators=[str(author) for author in publication.authors if str(author)],
        categories=config.normalize_list(publication.tags),
        doi=publication.doi,
        language={"russian": "ru", "english": "en"}.get(publication.language),
    )


def course_item(course: Course, config: ArchiveConfig, base_url: str) -> FeedItem:
    """Preserve the GUIDs of courses already present in the former RSS feed."""
    url = page_url(base_url, course_path(course.slug))
    description = [paragraph(f"{course.school}, {course.year}, {len(course.lectures)} lectures.")]
    if course_description := config.course_description(course.slug):
        description.append(paragraph(course_description))
    return FeedItem(
        title=config.normalize(course.name),
        link=url,
        guid=url,
        sort_date=course.latest_date,
        description="\n".join(description),
        categories=config.normalize_list(sorted(course.tags)),
        is_permalink=True,
    )


def add_item(channel: ET.Element, entry: FeedItem) -> None:
    item = ET.SubElement(channel, "item")
    ET.SubElement(item, "title").text = entry.title
    ET.SubElement(item, "link").text = entry.link
    ET.SubElement(item, "guid", {"isPermaLink": str(entry.is_permalink).lower()}).text = entry.guid
    ET.SubElement(item, "description").text = entry.description
    if published := rss_date(entry.sort_date):
        ET.SubElement(item, "pubDate").text = published
    if entry.sort_date[0]:
        ET.SubElement(item, f"{{{DC}}}date").text = format_partial_date(entry.sort_date)
    if entry.creators:
        ET.SubElement(item, f"{{{DC}}}creator").text = ", ".join(entry.creators)
    if entry.doi:
        ET.SubElement(item, f"{{{DC}}}identifier").text = f"https://doi.org/{entry.doi}"
    if entry.language:
        ET.SubElement(item, f"{{{DC}}}language").text = entry.language
    for category in entry.categories:
        ET.SubElement(item, "category").text = category


def render_feed(title: str, description: str, url: str, entries: list[FeedItem]) -> str:
    rss = ET.Element("rss", {"version": "2.0"})
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = title
    ET.SubElement(channel, "link").text = url
    ET.SubElement(channel, "description").text = description
    ET.SubElement(channel, "generator").text = "archive-tools"
    ET.SubElement(
        channel,
        f"{{{ATOM}}}link",
        {
            "href": f"{url}index.xml",
            "rel": "self",
            "type": "application/rss+xml",
        },
    )
    seen: set[str] = set()
    for entry in sorted(entries, key=lambda item: item.sort_date, reverse=True):
        if entry.guid not in seen:
            add_item(channel, entry)
            seen.add(entry.guid)
    return ET.tostring(rss, encoding="unicode", xml_declaration=True)


def build_catalog_feed(
    publications: list[Publication],
    courses: list[Course],
    config: ArchiveConfig,
    base_url: str,
    path: str,
    title: str,
    *,
    include_courses: bool = False,
) -> str:
    """Render the feed for the selected page using the same catalog and course identities."""
    lecture_courses = {lecture.id: course for course in courses for lecture in course.lectures}
    entries = [
        publication_item(publication, config, base_url, lecture_courses.get(publication.id))
        for publication in publications
    ]
    if include_courses:
        entries.extend(course_item(course, config, base_url) for course in courses)
    return render_feed(
        f"{title} — {config.site.author}",
        f"{title} from the archive of {config.site.author}.",
        page_url(base_url, path),
        entries,
    )
