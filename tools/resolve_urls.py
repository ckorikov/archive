"""Canonical URLs shared by HTML, Markdown, and structured data generators."""


def page_url(base_url: str, path: str = "/") -> str:
    """Return the absolute directory URL for a page."""
    base = base_url.rstrip("/")
    path = path.strip("/")
    return f"{base}/{path}/" if path else f"{base}/"


def course_path(slug: str) -> str:
    """Relative path of a course under the teaching section."""
    return f"teaching/{slug}"


def markdown_url(base_url: str, path: str = "/") -> str:
    """Optional Markdown representation of the page."""
    return f"{page_url(base_url, path)}index.md"


def schema_url(base_url: str, path: str = "/") -> str:
    """Optional full JSON-LD representation of the page."""
    return f"{page_url(base_url, path)}schema.jsonld"


def publication_url(base_url: str, path: str, publication_id: str) -> str:
    """Stable anchor for a displayed publication or lecture."""
    return f"{page_url(base_url, path)}#publication-{publication_id}"


def rss_url(base_url: str, path: str = "/") -> str:
    """RSS feed for a published page."""
    return f"{page_url(base_url, path)}index.xml"


def doi_url(doi: str) -> str:
    """Canonical DOI resolver URL."""
    return f"https://doi.org/{doi}"
