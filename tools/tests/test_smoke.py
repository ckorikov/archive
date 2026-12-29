"""Smoke tests: pages load and key elements are present."""

import pytest
from conftest import BASE_URL, PAGES
from playwright.sync_api import Page, expect


@pytest.mark.parametrize("path,name", PAGES)
def test_page_loads(page: Page, path: str, name: str) -> None:
    response = page.goto(BASE_URL + path)
    assert response is not None and response.status == 200, f"{path} returned {response}"
    expect(page.locator("body")).not_to_contain_text("404")


def test_index_has_nav(page: Page) -> None:
    page.goto(BASE_URL + "/")
    expect(page.locator(".nav")).to_be_visible()


def test_index_has_groups(page: Page) -> None:
    page.goto(BASE_URL + "/")
    expect(page.locator(".group_type").first).to_be_visible()


def test_teaching_has_courses(page: Page) -> None:
    page.goto(BASE_URL + "/teaching/")
    expect(page.locator(".course").first).to_be_visible()


def test_course_has_syllabus(page: Page) -> None:
    page.goto(BASE_URL + "/teaching/2026-mipt-effective-ai-2026/")
    expect(page.locator(".syllabus")).to_be_visible()


def test_course_has_description(page: Page) -> None:
    page.goto(BASE_URL + "/teaching/2026-mipt-effective-ai-2026/")
    expect(page.locator(".course-header__description")).to_be_visible()


def test_casimir_has_publications(page: Page) -> None:
    page.goto(BASE_URL + "/casimir/")
    expect(page.locator(".item").first).to_be_visible()


@pytest.mark.parametrize("path,name", PAGES)
def test_page_has_own_og_card(page: Page, path: str, name: str) -> None:
    page.goto(BASE_URL + path)
    meta = page.locator('meta[property="og:image"]')
    image_url = meta.get_attribute("content")
    assert image_url and image_url.endswith(".jpg"), image_url
    assert page.locator('meta[property="og:image:width"]').get_attribute("content") == "1200"
    assert page.locator('meta[property="og:image:height"]').get_attribute("content") == "630"
    response = page.request.get(image_url)
    assert response.status == 200, f"{image_url} returned {response.status}"
    assert response.headers["content-type"] == "image/jpeg"


def test_tools_not_in_nav(page: Page) -> None:
    page.goto(BASE_URL + "/")
    expect(page.locator('.nav a[href^="/tools"]')).to_have_count(0)


def test_kbd_converts_both_ways(page: Page) -> None:
    page.goto(BASE_URL + "/tools/kbd/")
    page.fill("#kbd-en", "ghbdtn")
    expect(page.locator("#kbd-ru")).to_have_value("привет")
    page.fill("#kbd-ru", "руддщ")
    expect(page.locator("#kbd-en")).to_have_value("hello")


def test_kbd_rejects_other_layout(page: Page) -> None:
    page.goto(BASE_URL + "/tools/kbd/")
    page.fill("#kbd-en", "ghbdtn привет!")
    expect(page.locator("#kbd-en")).to_have_value("ghbdtn !")
    expect(page.locator("#kbd-ru")).to_have_value("привет !")
    page.fill("#kbd-ru", "руддщ hello!")
    expect(page.locator("#kbd-ru")).to_have_value("руддщ !")
    expect(page.locator("#kbd-en")).to_have_value("hello !")


def test_kbd_switches_layout_and_highlights_physical_keys(page: Page) -> None:
    page.clock.install()
    page.goto(BASE_URL + "/tools/kbd/")
    page.get_by_role("button", name="Windows").click()
    page.get_by_role("button", name="ANSI").click()
    expect(page.get_by_role("button", name="Windows")).to_have_attribute("aria-pressed", "true")
    expect(page.locator('.key[data-code="IntlBackslash"]')).to_have_count(0)
    page.locator("#kbd-en").fill("`")
    expect(page.locator("#kbd-ru")).to_have_value("ё")

    page.get_by_role("button", name="Mac").click()
    expect(page.locator("#kbd-ru")).to_have_value("]")
    page.get_by_role("button", name="ISO").click()
    expect(page.get_by_role("button", name="ISO")).to_have_attribute("aria-pressed", "true")
    expect(page.locator('.key[data-code="IntlBackslash"]')).to_have_count(1)

    key = page.locator('.key[data-code="IntlBackslash"]')
    page.locator("#kbd-en").dispatch_event("keydown", {"key": "`", "code": "Backquote"})
    expect(key).to_have_class("key is-pressed")
    page.clock.fast_forward(151)
    expect(key).to_have_class("key")


def test_kbd_fields_resize_together(page: Page) -> None:
    page.goto(BASE_URL + "/tools/kbd/")
    page.locator("#kbd-en").evaluate("el => el.style.height = '300px'")
    expect(page.locator("#kbd-ru")).to_have_js_property("offsetHeight", 300)
    page.locator("#kbd-ru").evaluate("el => el.style.height = '150px'")
    expect(page.locator("#kbd-en")).to_have_js_property("offsetHeight", 150)


def test_kbd_fields_keep_min_height(page: Page) -> None:
    page.goto(BASE_URL + "/tools/kbd/")
    page.locator("#kbd-en").evaluate("el => el.style.height = '0px'")
    expect(page.locator("#kbd-ru")).not_to_have_js_property("offsetHeight", 0)
    assert page.locator("#kbd-en").evaluate("el => el.offsetHeight") > 40


def test_life_weeks_and_date_parameters(page: Page) -> None:
    page.goto(BASE_URL + "/tools/life/?start=2000-01-01&current=2000-01-15")
    expect(page.locator(".life-week")).to_have_count(5218)
    expect(page.locator(".life-week.is-past")).to_have_count(2)
    expect(page.locator(".life-week.is-current")).to_have_count(1)
    expect(page.locator(".life-week").nth(2)).to_have_class("life-week is-current")
    expect(page.locator(".life-week").nth(3)).to_have_class("life-week")
    expect(page.locator("#life-status")).to_be_hidden()
    expect(page.locator("main input")).to_have_count(0)
    page.goto(BASE_URL + "/tools/life/?current=1990-03-25")
    expect(page.locator(".life-week").first).to_have_class("life-week is-current")
    expect(page.locator(".life-week.is-past")).to_have_count(0)
    page.goto(BASE_URL + "/tools/life/")
    elapsed = page.evaluate(
        """() => {
            const now = new Date();
            const today = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
            return Math.floor((today - Date.UTC(1990, 2, 25)) / (7 * 86400000));
        }"""
    )
    expect(page.locator(".life-week.is-past")).to_have_count(elapsed)
    expect(page.locator(".life-week").nth(elapsed)).to_have_class("life-week is-current")


@pytest.mark.parametrize(
    "current,completed,future",
    [
        ("2090-03-18", 5216, 1),
        ("2090-03-19", 5217, 0),
        ("2090-03-25", 5217, 0),
        ("2090-03-26", 5218, 0),
        ("2090-04-01", 5218, 0),
        ("2090-04-02", 5219, 0),
        ("2090-11-19", 5252, 0),
    ],
)
def test_life_extends_without_future_cells(
    page: Page, current: str, completed: int, future: int
) -> None:
    page.goto(BASE_URL + f"/tools/life/?current={current}")
    weeks = page.locator(".life-week")
    expect(weeks).to_have_count(completed + 1 + future)
    expect(page.locator(".life-week.is-past")).to_have_count(completed)
    expect(page.locator(".life-week:not(.is-past):not(.is-current)")).to_have_count(future)
    expect(page.locator(".life-week.is-current")).to_have_count(1)
    expect(weeks.nth(completed)).to_have_class("life-week is-current")
    expect(weeks.nth(completed)).to_have_css("animation-name", "life-blink")
    if future == 0:
        expect(weeks.last).to_have_class("life-week is-current")


@pytest.mark.parametrize(
    "year,month,day,completed,total_after",
    [(2026, 11, 26, 1917, 5218), (2090, 2, 25, 5217, 5219)],
)
def test_life_updates_at_local_midnight(
    page: Page, year: int, month: int, day: int, completed: int, total_after: int
) -> None:
    time = page.evaluate(
        "([year, month, day]) => new Date(year, month, day, 23, 59).getTime() / 1000",
        [year, month, day],
    )
    page.clock.install(time=time)
    page.goto(BASE_URL + "/tools/life/")
    expect(page.locator(".life-week.is-past")).to_have_count(completed)
    page.clock.fast_forward(61_000)
    expect(page.locator(".life-week.is-past")).to_have_count(completed + 1)
    expect(page.locator(".life-week").nth(completed + 1)).to_have_class("life-week is-current")
    expect(page.locator(".life-week")).to_have_count(total_after)


def test_life_explicit_current_date_remains_fixed(page: Page) -> None:
    time = page.evaluate("new Date(2026, 11, 26, 23, 59).getTime() / 1000")
    page.clock.install(time=time)
    page.goto(BASE_URL + "/tools/life/?current=2026-12-26")
    expect(page.locator(".life-week.is-past")).to_have_count(1917)
    page.clock.fast_forward(61_000)
    page.evaluate("window.dispatchEvent(new Event('focus'))")
    expect(page.locator(".life-week.is-past")).to_have_count(1917)


def test_life_reduced_motion_and_invalid_date(page: Page) -> None:
    page.emulate_media(reduced_motion="reduce")
    page.goto(BASE_URL + "/tools/life/?start=2000-01-01&current=2000-01-15")
    expect(page.locator(".life-week.is-current")).to_have_css("animation-name", "none")
    page.goto(BASE_URL + "/tools/life/?start=2000-01-01&current=1999-12-31")
    expect(page.locator("#life-status")).to_contain_text("on or after")
    expect(page.locator(".life-week")).to_have_count(0)


def test_schema_graph_links_visible_entities(page: Page) -> None:
    import json

    page.goto(BASE_URL + "/")
    graph = json.loads(page.locator('script[type="application/ld+json"]').text_content())["@graph"]
    nodes = {node["@id"]: node for node in graph}
    assert len(nodes) == len(graph)
    listing = next(node for node in graph if node["@type"] == "ItemList")
    assert listing["numberOfItems"] == page.locator(".item").count()
    for entry in listing["itemListElement"]:
        node = nodes[entry["item"]["@id"]]
        if "#publication-" in node["@id"]:
            expect(page.locator(f"#{node['@id'].split('#')[1]}")).to_have_count(1)
    person = next(node for node in graph if node["@type"] == "Person")
    assert person["identifier"]["propertyID"] == "ORCID"
    dataset = next(node for node in graph if node["@type"] == "Dataset")
    assert dataset["distribution"]["encodingFormat"] == "application/json"
    expect(page.locator("#dataset")).to_have_attribute("href", "/data/publications.json")


def test_schema_profile_and_course(page: Page) -> None:
    import json

    page.goto(BASE_URL + "/about/")
    graph = json.loads(page.locator('script[type="application/ld+json"]').text_content())["@graph"]
    person = next(node for node in graph if node["@type"] == "Person")
    profile = next(node for node in graph if node["@type"] == "ProfilePage")
    assert profile["mainEntity"] == {"@id": person["@id"]}
    page.goto(BASE_URL + "/teaching/2026-mipt-effective-ai-2026/")
    graph = json.loads(page.locator('script[type="application/ld+json"]').text_content())["@graph"]
    course = next(node for node in graph if node["@type"] == "Course")
    lectures = [node for node in graph if "LearningResource" in node["@type"]]
    assert len(lectures) == page.locator(".syllabus .lecture").count()
    assert course["hasPart"] == [{"@id": node["@id"]} for node in lectures]
    for lecture in lectures:
        expect(page.locator(f"#{lecture['@id'].split('#')[1]}")).to_have_count(1)
        assert lecture["isPartOf"] == {"@id": course["@id"]}


def test_full_schema_is_discoverable_but_not_loaded_automatically(page: Page) -> None:
    import json
    from urllib.parse import urlsplit

    requests: list[str] = []
    page.on("request", lambda request: requests.append(urlsplit(request.url).path))
    page.goto(BASE_URL + "/", wait_until="networkidle")
    link = page.locator('link[rel="alternate"][type="application/ld+json"]')
    href = link.get_attribute("href")
    assert href == "/schema.jsonld"
    assert href not in requests
    inline = json.loads(page.locator('script[type="application/ld+json"]').text_content())["@graph"]
    response = page.request.get(BASE_URL + href)
    assert response.ok
    assert "application/ld+json" in response.headers["content-type"]
    full = response.json()["@graph"]
    assert {node["@id"] for node in inline} <= {node["@id"] for node in full}
    assert any(node.get("identifier") for node in full if node["@type"] == "ScholarlyArticle")
    assert all("identifier" not in node for node in inline if node["@type"] == "ScholarlyArticle")


def test_teaching_index_links_to_optional_lecture_graph(page: Page) -> None:
    import json

    page.goto(BASE_URL + "/teaching/")
    inline = json.loads(page.locator('script[type="application/ld+json"]').text_content())["@graph"]
    assert len([node for node in inline if node["@type"] == "Course"]) == page.locator(".course").count()
    assert not any("LearningResource" in node["@type"] for node in inline)
    href = page.locator('link[rel="alternate"][type="application/ld+json"]').get_attribute("href")
    response = page.request.get(BASE_URL + href)
    assert response.ok
    assert "application/ld+json" in response.headers["content-type"]
    full = response.json()["@graph"]
    lectures = [node for node in full if "LearningResource" in node["@type"]]
    assert len(lectures) == page.locator(".lecture").count()
    assert all("datePublished" in lecture and "identifier" in lecture for lecture in lectures)


def test_markdown_variants_and_llms_index_are_optional(page: Page) -> None:
    import re
    from urllib.parse import urlsplit

    requests: list[str] = []
    page.on("request", lambda request: requests.append(urlsplit(request.url).path))
    page.goto(BASE_URL + "/teaching/2026-mipt-effective-ai-2026/", wait_until="networkidle")
    href = page.locator('link[rel="alternate"][type="text/markdown"]').get_attribute("href")
    assert href == "/teaching/2026-mipt-effective-ai-2026/index.md"
    llms = page.locator('link[rel="describedby"]').get_attribute("href")
    assert llms == "/llms.txt"
    assert href not in requests and llms not in requests
    response = page.request.get(BASE_URL + href)
    assert response.ok
    assert "text/markdown" in response.headers["content-type"]
    markdown = response.text()
    assert markdown.startswith("# Effective AI 2026")
    assert "## Syllabus" in markdown
    assert len(re.findall(r"^\d+\. \[", markdown, re.M)) == int(page.locator(".syllabus .lecture").count())
    response = page.request.get(BASE_URL + llms)
    assert response.ok
    index = response.text()
    assert index.startswith("# Constantine Korikov — Archive\n\n> ")
    assert "Base URL: https://korikov.cc/" in index
    assert "https://korikov.cc/teaching/2026-mipt-effective-ai-2026/index.md" in index


def test_rss_catalog_and_topic_feeds(page: Page) -> None:
    import json
    from xml.etree import ElementTree as ET

    page.goto(BASE_URL + "/")
    href = page.locator('link[rel="alternate"][type="application/rss+xml"]').get_attribute("href")
    response = page.request.get(href)
    assert response.ok
    items = ET.fromstring(response.text()).findall("./channel/item")
    catalog = page.request.get(BASE_URL + "/data/publications.json")
    publications = json.loads(catalog.text())["publications"]
    pub_ids = {f"https://korikov.cc/#publication-{pub['id']}" for pub in publications}
    assert pub_ids <= {item.findtext("guid") for item in items}
    assert len(items) == len({item.findtext("guid") for item in items})
    for path in ("/casimir/", "/ai/"):
        page.goto(BASE_URL + path)
        response = page.request.get(BASE_URL + path + "index.xml")
        assert response.ok
        items = ET.fromstring(response.text()).findall("./channel/item")
        assert len(items) == page.locator(".item").count() > 0


def test_rss_course_feed_and_undated_tool(page: Page) -> None:
    from xml.etree import ElementTree as ET

    path = "/teaching/2026-mipt-effective-ai-2026/"
    page.goto(BASE_URL + path)
    href = page.locator('link[rel="alternate"][type="application/rss+xml"]').get_attribute("href")
    response = page.request.get(href)
    assert response.ok
    items = ET.fromstring(response.text()).findall("./channel/item")
    assert len(items) == page.locator(".syllabus .lecture").count()
    page.goto(BASE_URL + "/about/")
    expect(page.locator('link[type="application/rss+xml"]')).to_have_count(0)
    response = page.request.get(BASE_URL + "/tools/index.xml")
    assert response.ok
    items = ET.fromstring(response.text()).findall("./channel/item")
    assert {item.findtext("title") for item in items} == {"kbd", "life"}
    assert all(item.findtext("pubDate") is None for item in items)
