"""A course block's text the way the requisite model's training data was cut from these crawls.

Copied from the project's golden/source_blocks.py (`text_of`, `norm`, `BLOCK_TAGS`, `BOILERPLATE_RE`): line breaks
only at block-level elements, inline tags joined directly, catalog chrome lines dropped. The model was trained on text
produced this way, so the strategy reads course blocks with it rather than with xtra's own text helpers.
"""

import re

from bs4 import Comment, NavigableString, Tag

BLOCK_TAGS = {
    "p",
    "div",
    "br",
    "li",
    "ul",
    "ol",
    "tr",
    "td",
    "th",
    "table",
    "dt",
    "dd",
    "dl",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "section",
    "article",
    "header",
    "footer",
}
# Per-catalog UI chrome that sits inside course containers.
BOILERPLATE_RE = re.compile(
    r"\(opens a new window\)$|^Share this Page$|^View details$"
    r"|\[OFFICIAL CATALOG\]$|^Return to:"
)


def norm(s):
    s = s.replace("​", "").replace("’", "'").replace("‘", "'")
    return re.sub(r"[\s ]+", " ", s).strip()


def text_of(el):
    """Text with line breaks only at block-level elements (inline tags join directly)."""
    parts = []
    for node in el.descendants:
        if isinstance(node, Comment):
            continue
        if isinstance(node, NavigableString):
            parts.append(str(node))
        elif isinstance(node, Tag) and node.name in BLOCK_TAGS:
            parts.append("\n")
    lines = (norm(line) for line in "".join(parts).split("\n"))
    return "\n".join(
        line for line in lines if line and not BOILERPLATE_RE.search(line)
    )
