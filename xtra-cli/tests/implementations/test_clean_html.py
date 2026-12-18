from __future__ import annotations

import pytest

from implementations.clean_html import Cleaner, CleaningError, replay
from implementations.discover_dom import parse
from implementations.extract_run import css_path

HTML = """<!doctype html><html><head><title>Catalog</title><script type="application/ld+json">{"@type":"Course"}</script></head><body><header><nav>Global navigation</nav></header><div class="sidebar">Left navigation</div><div id="layout"><main><header><h1>ENG 101 - Writing</h1></header><div class="breadcrumb">Breadcrumb</div><div class="courseblock"><p>Write clearly.</p><table><tr><th>Credits</th><td>3</td></tr></table></div><aside>Program-specific information</aside></main></div><footer>Footer navigation</footer></body></html>"""


def test_deterministic_deletes_chrome_preserves_course_markup_and_raw_css():
    result = Cleaner("site-chrome-removal").clean(HTML)
    for text in (
        "Global navigation",
        "Left navigation",
        "Breadcrumb",
        "Footer navigation",
    ):
        assert text not in result.html
    assert result.soup.select_one(".courseblock table td").text == "3"
    assert result.soup.select_one("main header h1").text == "ENG 101 - Writing"
    assert result.soup.aside.text == "Program-specific information"
    assert result.soup.head.script is not None
    raw = parse(HTML)
    for tag in result.soup.select("main, main h1, .courseblock, td"):
        assert (
            raw.select_one(css_path(tag)).get_text() == tag.get_text()
            or tag.name == "main"
        )
    assert replay(HTML, result.audit).html == result.html


def test_selector_preserves_wrappers_and_original_positions():
    html = '<body><div>Menu</div><div><div>Other</div><div id="course"><h1>ENG 101</h1></div></div></body>'
    result = Cleaner("site-chrome-removal", selector="#course").clean(html)
    assert "Menu" not in result.html and "Other" not in result.html
    assert parse(html).select_one(css_path(result.soup.h1)).text == "ENG 101"
    assert replay(html, result.audit).html == result.html


@pytest.mark.parametrize("selector", ["#missing", "div", "["])
def test_selector_fails_instead_of_silently_using_wrong_page(selector):
    with pytest.raises(CleaningError, match="selector"):
        Cleaner("site-chrome-removal", selector=selector).clean(
            "<div>one</div><div>two</div>"
        )


class Reader:
    model = "test-model"

    def __init__(self, invalid=False):
        self.invalid = invalid
        self.calls = 0

    def complete(self, task, data, schema):
        self.calls += 1
        assert all(
            "Write clearly" not in block["text"] for block in data["candidates"]
        )
        if self.invalid:
            return {"remove_ids": [9999]}
        return {
            "remove_ids": [
                block["id"]
                for block in data["candidates"]
                if block["text"] == "Institution-wide slogan"
            ]
        }


def test_openai_deletes_only_selected_known_blocks_and_replays():
    html = "<body><div>Institution-wide slogan</div><main><h1>ENG 101</h1><p>Write clearly.</p></main><div>Campus contact</div></body>"
    reader = Reader()
    result = Cleaner("openai", reader).clean(html)
    assert reader.calls == 1
    assert "Institution-wide slogan" not in result.html
    assert "Campus contact" in result.html and "Write clearly." in result.html
    assert result.audit["model"] == "test-model"
    assert replay(html, result.audit).html == result.html
    with pytest.raises(CleaningError, match="does not match"):
        replay(html + " ", result.audit)
    with pytest.raises(CleaningError, match="unknown candidate"):
        Cleaner("openai", Reader(invalid=True)).clean(html)


def test_replay_rejects_tampered_result():
    result = Cleaner("site-chrome-removal").clean(HTML)
    result.audit["cleaned_sha256"] = "bad"
    with pytest.raises(CleaningError, match="differs"):
        replay(HTML, result.audit)


def test_nonempty_page_cannot_be_erased():
    html = "<footer>Only text</footer>"
    result = Cleaner("site-chrome-removal").clean(html)
    assert result.audit["skipped"] == "would_remove_all_visible_content"
    assert result.audit["removed"] == []
    assert replay(html, result.audit).html == result.html


def test_removed_cleaner_strategies_are_not_aliases():
    for strategy in (
        "deterministic",
        "asset-removal",
        "landmark-removal",
        "control-removal",
        "empty-container-removal",
    ):
        with pytest.raises(CleaningError, match="Unknown cleaning strategy"):
            Cleaner(strategy).clean(HTML)


def test_chrome_removal_removes_assets_and_keeps_structured_data():
    html = """<html><head><title>Course</title><!-- tracking -->
    <link rel="stylesheet" href="site.css"><link rel="canonical" href="/course">
    <script src="analytics.js"></script><script type="application/ld+json">{"name":"Writing"}</script>
    <style>p {color:red}</style></head><body><nav>Navigation</nav>
    <main><h1>Writing</h1><!-- note --><p>Don't change “this”.</p></main></body></html>"""
    result = Cleaner("site-chrome-removal").clean(html)
    assert "Navigation" not in result.html
    assert "Don't change “this”." in result.html
    assert result.soup.select_one('script[type="application/ld+json"]')
    assert result.soup.select_one('link[rel="canonical"]')
    assert not result.soup.select('style, link[rel="stylesheet"], script[src]')
    assert "<!--" not in result.html
    assert replay(html, result.audit).html == result.html


def test_landmark_filter_removes_global_but_not_local_headers_or_lists():
    html = """<body><header role="banner"><h1>Catalogs</h1></header>
    <main><header><h1>Course Title</h1></header><nav>Course topics</nav>
    <p>Learn the material.</p></main><footer role="contentinfo">Copyright</footer></body>"""
    result = Cleaner("site-chrome-removal").clean(html)
    assert "Catalogs" not in result.html and "Copyright" not in result.html
    assert "Course Title" in result.html and "Course topics" in result.html
    assert replay(html, result.audit).html == result.html


def test_control_filter_preserves_active_catalog_and_educational_links():
    html = """<body><form name="select_catalog"><label for="cat">Select a Catalog</label>
    <select id="cat" name="catalog"><option>Old catalog</option><option selected>Current catalog</option></select>
    <span>Current catalog</span><input type="submit" value="GO"></form>
    <a title="Back To Top" href="#">Top</a><main><h1>Course</h1>
    <p>Take <a href="/prerequisite">Writing</a> first.</p></main></body>"""
    result = Cleaner("site-chrome-removal").clean(html)
    assert "Old catalog" not in result.html and not result.soup.select_one(
        "select"
    )
    assert "Current catalog" in result.html and "Back To Top" not in result.html
    assert result.soup.select_one('a[href="/prerequisite"]').text == "Writing"
    assert replay(html, result.audit).html == result.html
    unique = Cleaner("site-chrome-removal").clean(
        html.replace("<span>Current catalog</span>", "")
    )
    assert unique.soup.select_one("option[selected]").text == "Current catalog"
    assert "Old catalog" not in unique.html


def test_empty_filter_keeps_meaningful_cells_and_media():
    html = """<body><main><div><span></span></div><table><tr><td></td></tr></table>
    <table id="credits"><tr><td>Credits</td><td></td><td>3</td></tr></table>
    <div><img alt="Course diagram" src="diagram.png"></div></main></body>"""
    result = Cleaner("site-chrome-removal").clean(html)
    assert len(result.soup.find_all("table")) == 1
    assert len(result.soup.select("#credits td")) == 3
    assert result.soup.img and not result.soup.span
    assert replay(html, result.audit).html == result.html


def test_ualr_sample_preserves_course_content_and_catalog_context():
    from pathlib import Path

    from bs4 import NavigableString

    from implementations.page_stage import html_to_markdown

    original = (
        Path(__file__).parents[1] / "fixtures" / "cleaning" / "ualr-course.html"
    ).read_text(encoding="utf-8")
    raw = parse(original)
    heading = raw.select_one("#course_preview_title")
    description = next(
        str(node).strip()
        for node in heading.next_siblings
        if isinstance(node, NavigableString) and "Draws on various" in node
    )
    cleaned = Cleaner("site-chrome-removal").clean(original)
    md = html_to_markdown(cleaned.html)
    assert (
        heading.get_text()
        == cleaned.soup.select_one("#course_preview_title").get_text()
    )
    assert heading.get_text() in md
    assert description in md
    assert "Three credit hours." in md
    assert "2026-2027 Graduate Catalog [OFFICIAL CATALOG]" in md
    assert "2018-2019 Undergraduate Catalog" not in md
    assert "Catalog Navigation" not in md and "My Bookmarks" not in md
    assert not cleaned.soup.select("script[src], link[rel=stylesheet]")
    assert len(md.encode("utf-8")) < len(original.encode("utf-8")) / 20
    assert replay(original, cleaned.audit).html == cleaned.html
