"""Render a filament's Markdown body to HTML for the detail pane.

Safe by construction: raw HTML is off (shown as text), and only http, https, mailto and
relative URLs become links. Images are never loaded: they become links to the image, so
opening a note never makes the browser contact a third party. Notes come from dictation
through Claude, so the body is never trusted as markup.
"""

from urllib.parse import urlsplit

from django.utils.html import escape
from django.utils.safestring import SafeString, mark_safe
from markdown_it import MarkdownIt

ALLOWED_SCHEMES = {"http", "https", "mailto"}
_NEW_TAB = ' target="_blank" rel="noopener noreferrer"'


def _allowed_url(url: str) -> bool:
    try:
        scheme = urlsplit(url.strip()).scheme.lower()
    except ValueError:
        return False
    return scheme == "" or scheme in ALLOWED_SCHEMES


def _is_external(url: str) -> bool:
    """Absolute http(s) URLs open in a new tab; relative and #fragment links don't."""
    parts = urlsplit(url)
    return parts.scheme in {"http", "https"} or (not parts.scheme and bool(parts.netloc))


def _link_open(self, tokens, idx, options, env):
    token = tokens[idx]
    if _is_external(token.attrGet("href") or ""):
        token.attrSet("target", "_blank")
        token.attrSet("rel", "noopener noreferrer")
    return self.renderToken(tokens, idx, options, env)


def _image(self, tokens, idx, options, env):
    token = tokens[idx]
    src = token.attrGet("src") or ""
    label = self.renderInlineAsText(token.children or [], options, env) or src
    new_tab = _NEW_TAB if _is_external(src) else ""
    return f'<a href="{escape(src)}"{new_tab}>{escape(label)}</a>'


# "js-default": CommonMark plus tables and strikethrough, html=False, no linkify.
_md = MarkdownIt("js-default")
_md.validateLink = _allowed_url  # a refused URL is left as plain text
_md.add_render_rule("link_open", _link_open)
_md.add_render_rule("image", _image)


def render(body: str) -> SafeString:
    return mark_safe(_md.render(body))  # noqa: S308 - HTML is escaped by the renderer
