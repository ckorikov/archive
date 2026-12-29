"""Generate clean Markdown representations and a concise llms.txt index."""

import re
from typing import Any
from urllib.parse import urljoin

from models import ArchiveConfig, Contacts, Course, Publication, catalog_stats
from resolve_urls import course_path, markdown_url, page_url, publication_url, schema_url

SHORTCODE = re.compile(r"\{\{<(.*?)>\}\}", re.DOTALL)


def strip_shortcodes(text: str) -> str:
    """Replace Hugo logo shortcodes with their human-readable label."""
    return SHORTCODE.sub(lambda m: shortcode_label(m.group(1)), text)


def shortcode_label(args: str) -> str:
    parts = args.split('"')
    return parts[-2] if len(parts) >= 3 else ""


def quote_block(text: str) -> str:
    return "\n".join(f"> {line}" if line else ">" for line in text.splitlines())


def markdown_text(value: str) -> str:
    """Escape inline Markdown punctuation and collapse embedded line breaks."""
    return re.sub(r"([\\\[\]*_`])", r"\\\1", " ".join(value.split()))


def markdown_link(label: str, url: str) -> str:
    """Produce a Markdown link even when source titles or URLs use brackets."""
    for literal, encoded in ((" ", "%20"), ("(", "%28"), (")", "%29"), ("<", "%3C"), (">", "%3E")):
        url = url.replace(literal, encoded)
    return f"[{markdown_text(label)}]({url})"


def contact_links(contacts: Contacts | None) -> list[str]:
    if not contacts:
        return []
    urls = {
        "github": ("GitHub", "https://github.com/{}"),
        "scholar": ("Google Scholar", "https://scholar.google.com/citations?user={}"),
        "orcid": ("ORCID", "https://orcid.org/{}"),
        "linkedin": ("LinkedIn", "https://linkedin.com/in/{}"),
        "twitter": ("X", "https://x.com/{}"),
    }
    return [
        f"- {markdown_link(label, template.format(value))}"
        for field, (label, template) in urls.items()
        if (value := getattr(contacts, field, None))
    ]


def section(heading: str, lines: list[str], level: int = 2) -> list[str]:
    return ["", f"{'#' * level} {markdown_text(heading)}", "", *lines]


def build_llms_txt(publications: list[Publication], courses: list[Course], config: ArchiveConfig, base_url: str) -> str:
    """Generate the concise index prescribed by the llms.txt v2.1 proposal."""
    base_url = base_url.rstrip("/")
    stats = catalog_stats(publications, len(courses))
    site = config.site
    topics = ", ".join(site.knows_about)
    summary = f"Scientific publications and teaching materials by {site.author}. "
    summary += (
        f"{stats['papers']} research papers, {stats['courses']} courses, {stats['year_start']}–{stats['year_end']}."
    )
    lines = [f"# {markdown_text(site.author)} — Archive", "", quote_block(summary), "", f"Base URL: {base_url}/", ""]
    if topics:
        lines.append(f"Research interests: {markdown_text(topics)}.")
        lines.append("")
    lines.extend(
        [
            "Markdown pages mirror the website hierarchy and provide citations and course materials.",
            "The catalog has abstracts, identifiers, access status and related resources. Unknown values are null.",
            "Use the DOI or original publication link when citing an individual research work.",
        ]
    )
    lines.extend(section("Pages", llms_page_links(config, base_url)))
    lines.extend(section("Courses", llms_course_links(courses, base_url)))
    lines.extend(section("Data", llms_data_links(base_url)))
    if contacts := contact_links(site.contacts):
        lines.extend(section("External profiles", contacts))
    lines.extend(
        section("Optional", [f"- {markdown_link('Tools', markdown_url(base_url, 'tools'))}: Online utilities."])
    )
    return "\n".join([*lines, ""])


def llms_page_links(config: ArchiveConfig, base_url: str) -> list[str]:
    pages = [f"- {markdown_link('About', markdown_url(base_url, 'about'))}: Profile, affiliations and contacts."]
    for entry in config.sections:
        if entry.path == "/":
            label, description = "Publications", "Complete archive grouped by topic and year."
        elif entry.filter and entry.filter.has_course:
            label, description = entry.label, "Courses grouped by institution, with lecture links."
        else:
            label, description = entry.label, f"Publications and materials in {entry.label}."
        pages.append(f"- {markdown_link(label, markdown_url(base_url, entry.path))}: {markdown_text(description)}")
    return pages


def course_details(school: str, year: int, lecture_count: int) -> str:
    """Shared summary used wherever a course is linked or described."""
    parts = [markdown_text(school), str(year), f"{lecture_count} lectures"]
    return ", ".join(part for part in parts if part)


def llms_course_links(courses: list[Course], base_url: str) -> list[str]:
    return [
        f"- {markdown_link(course.name, markdown_url(base_url, course_path(course.slug)))}: "
        f"{course_details(course.school, course.year, len(course.lectures))}."
        for course in courses
    ]


def llms_data_links(base_url: str) -> list[str]:
    return [
        f"- {markdown_link('Catalog', f'{base_url}/data/publications.json')}: Abstracts and identifiers.",
        f"- {markdown_link('JSON-LD', schema_url(base_url))}: Identities and relationships.",
        f"- {markdown_link('Sitemap', f'{base_url}/sitemap.xml')}: HTML page addresses.",
        f"- {markdown_link('RSS', f'{base_url}/index.xml')}: Publications and course updates.",
    ]


def page_header(title: str, base_url: str, path: str) -> list[str]:
    url = page_url(base_url, path)
    return [
        f"# {markdown_text(title)}",
        "",
        f"HTML: {markdown_link('Original page', url)} · {markdown_link('Structured data', schema_url(base_url, path))}",
    ]


def course_link(item: dict[str, Any], base_url: str) -> str:
    title = markdown_link(item["title"], markdown_url(base_url, course_path(item["slug"])))
    return f"{title} — {course_details(item.get('school', ''), item['year'], item['lectures_count'])}"


def publication_line(item: dict[str, Any], base_url: str, path: str) -> str:
    if item.get("is_course"):
        return course_link(item, base_url)
    url = item.get("url") or publication_url(base_url, path, item["id"])
    parts = [markdown_link(item["title"], urljoin(page_url(base_url, path), url))]
    if authors := item.get("authors"):
        parts.append(markdown_text(", ".join(authors)))
    if doi := item.get("doi"):
        parts.append(markdown_link(f"DOI: {doi}", f"https://doi.org/{doi}"))
    if pdf := item.get("pdf"):
        parts.append(markdown_link("PDF", urljoin(page_url(base_url, path), pdf)))
    for artifact in item.get("artifacts", []):
        parts.append(markdown_link(artifact["kind"], urljoin(page_url(base_url, path), artifact["url"])))
    if tags := item.get("tags"):
        parts.append("Tags: " + markdown_text(", ".join(tags)))
    if license_ := item.get("license"):
        parts.append("License: " + markdown_text(license_))
    return " — ".join(parts)


def year_sections(groups: list[dict], base_url: str, path: str, level: int) -> list[str]:
    lines: list[str] = []
    for group in groups:
        lines.extend(
            section(
                str(group["year"]), [f"- {publication_line(item, base_url, path)}" for item in group["items"]], level
            )
        )
    return lines


def build_index_markdown(data: dict, base_url: str) -> str:
    lines = page_header(data["title"], base_url, "/")
    stats = data["stats"]
    lines.extend(
        ["", f"{stats['papers']} papers, {stats['courses']} courses, {stats['year_start']}–{stats['year_end']}."]
    )
    for group in data["groups"]:
        lines.extend(section(group["name"], []))
        lines.extend(year_sections(group["items"], base_url, "/", 3))
    return "\n".join([*lines, ""])


def build_section_markdown(data: dict, base_url: str, path: str) -> str:
    lines = page_header(data["title"], base_url, path)
    lines.extend(year_sections(data["items"], base_url, path, 2))
    return "\n".join([*lines, ""])


def build_teaching_markdown(data: dict, base_url: str) -> str:
    lines = page_header(data["title"], base_url, "/teaching/")
    for school in data["schools"]:
        lines.extend(section(school["name"] or "Other courses", []))
        for course in school["courses"]:
            path = course_path(course["slug"])
            title = markdown_link(course["title"], markdown_url(base_url, path))
            lines.extend(["", f"### {title}", "", f"{course['year']}, {course['lectures_count']} lectures.", ""])
            lines.extend(f"- {publication_line(lecture, base_url, path)}" for lecture in course["lectures"])
    return "\n".join([*lines, ""])


def build_course_markdown(data: dict, base_url: str) -> str:
    path = course_path(data["slug"])
    lines = page_header(data["title"], base_url, path)
    lines.extend(["", f"{course_details(data['school'], data['year'], data['lectures_count'])}."])
    if description := data.get("description"):
        lines.extend(["", description])
    lines.extend(section("Syllabus", []))
    current = ""
    for index, lecture in enumerate(data["lectures"], 1):
        if lecture.get("section") and lecture["section"] != current:
            current = lecture["section"]
            lines.extend(section(current, [], 3))
        lines.append(f"{index}. {publication_line(lecture, base_url, path)}")
    return "\n".join([*lines, ""])


def build_about_markdown(config: ArchiveConfig, base_url: str) -> str:
    site = config.site
    lines = page_header(site.author, base_url, "about")
    if site.job_title:
        lines.extend(["", markdown_text(site.job_title)])
    if site.bio:
        lines.extend(["", strip_shortcodes(site.bio)])
    if site.alternate_names:
        lines.extend(["", "Name variants: " + markdown_text(", ".join(site.alternate_names))])
    for title, organizations in (("Employment", site.works_for), ("Affiliations", site.affiliations)):
        if organizations:
            lines.extend(
                section(
                    title,
                    [
                        f"- {markdown_link(org.name, org.url) if org.url else markdown_text(org.name)}"
                        for org in organizations
                    ],
                )
            )
    if site.knows_about:
        lines.extend(section("Research interests", [f"- {markdown_text(topic)}" for topic in site.knows_about]))
    contacts = contact_links(site.contacts)
    if site.contacts and site.contacts.email:
        contacts.append(f"- Email: {markdown_link(site.contacts.email, f'mailto:{site.contacts.email}')}")
    if contacts:
        lines.extend(section("Contacts", contacts))
    return "\n".join([*lines, ""])
