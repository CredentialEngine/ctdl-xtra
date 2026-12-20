"""The copied block-text conversion breaks lines where training did."""

from __future__ import annotations

from bs4 import BeautifulSoup

from implementations.requires_model.block_text import text_of


def test_breaks_lines_at_block_elements_only_and_drops_chrome() -> None:
    html = (
        '<div class="courseblock"><p><strong>COUN 616</strong> Domestic Violence</p>'
        "<p>Pre-req: <a href='#'>COUN 603</a> with a minimum grade of C.</p>"
        "<p>Share this Page</p></div>"
    )

    block = BeautifulSoup(html, "html.parser").div

    assert text_of(block) == (
        "COUN 616 Domestic Violence\nPre-req: COUN 603 with a minimum grade of C."
    )
